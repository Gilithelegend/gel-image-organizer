import unicodedata
from pathlib import Path

from filename_parser import parse_filename
from gel_image import make_tiff_preview


# Group scanner files and optionally create cached TIFF previews.
def scan_gel_folder(
    main_folder: Path, generate_previews: bool = True
) -> tuple[list[dict], list[dict[str, str]]]:
    if not main_folder.exists():
        raise FileNotFoundError(f"Folder does not exist: {main_folder}")
    if not main_folder.is_dir():
        raise NotADirectoryError(f"Not a folder: {main_folder}")

    gels = {}
    unrecognized_files = []

    for project_folder in sorted(main_folder.iterdir()):
        if project_folder.is_symlink() or not project_folder.is_dir():
            continue

        for file_path in sorted(project_folder.iterdir()):
            if file_path.is_symlink():
                unrecognized_files.append(
                    {
                        "project": project_folder.name,
                        "filename": unicodedata.normalize("NFC", file_path.name),
                    }
                )
                continue
            if not file_path.is_file() or file_path.suffix.lower() == ".json":
                continue

            filename = unicodedata.normalize("NFC", file_path.name)
            parts = parse_filename(filename)
            if parts is None:
                unrecognized_files.append(
                    {
                        "project": project_folder.name,
                        "filename": filename,
                    }
                )
                continue

            key = (
                project_folder.name,
                parts["account"],
                parts["date"],
                parts["time"],
            )
            if key not in gels:
                gel_name = (
                    f"{parts['account']} {parts['date']} {parts['time']}"
                )
                gels[key] = {
                    "id": f"{project_folder.name}/{gel_name}",
                    "project": project_folder.name,
                    "account": parts["account"],
                    "date": parts["date"],
                    "time": parts["time"],
                    "channel": "",
                    "files": [],
                    "preview": None,
                    "preview_path": None,
                    "annotated_preview": None,
                    "annotated_preview_path": None,
                    "source_file_paths": [],
                    "notes_path": project_folder / f"{gel_name}.json",
                    "project_path": project_folder,
                    "has_notes": False,
                }

            gel = gels[key]
            gel["files"].append(filename)
            gel["source_file_paths"].append(file_path)
            if parts["channel"]:
                channels = (
                    set(gel["channel"].split(", ")) if gel["channel"] else set()
                )
                channels.add(parts["channel"])
                gel["channel"] = ", ".join(sorted(channels))
            ending = parts["ending"].lower()
            if ending in {".jpg", ".png"} and (
                gel["preview"] is None or ending == ".jpg"
            ):
                gel["preview"] = filename
                gel["preview_path"] = file_path
            elif ending == ".annotated.png":
                gel["annotated_preview"] = filename
                gel["annotated_preview_path"] = file_path

    gel_list = list(gels.values())
    for gel in gel_list:
        file_records = sorted(
            zip(gel["files"], gel["source_file_paths"]),
            key=lambda record: record[0],
        )
        gel["files"] = [filename for filename, _ in file_records]
        scanner_files = [
            (filename, file_path)
            for filename, file_path in file_records
            if parse_filename(filename)["ending"].lower() != ".annotated.png"
        ]
        original_files = scanner_files or file_records
        jpeg_files = [
            record
            for record in original_files
            if parse_filename(record[0])["ending"].lower() == ".jpg"
        ]
        original_record = (
            jpeg_files[0] if jpeg_files else original_files[0]
        )
        gel["original_filename"] = original_record[0]
        if generate_previews and gel["preview"] is None:
            tiff_files = [
                (filename, file_path)
                for filename, file_path in original_files
                if parse_filename(filename)["ending"].lower() == ".tif"
            ]
            if tiff_files:
                preview_filename = make_tiff_preview(tiff_files[0][1])
                gel["preview"] = unicodedata.normalize("NFC", preview_filename)
                gel["preview_path"] = gel["project_path"] / preview_filename
        del gel["source_file_paths"]
        gel["has_notes"] = (
            gel["notes_path"].is_file() and not gel["notes_path"].is_symlink()
        )

    return gel_list, unrecognized_files
