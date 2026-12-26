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
                    {"project": project_folder.name, "filename": file_path.name}
                )
                continue
            if not file_path.is_file() or file_path.suffix.lower() == ".json":
                continue

            parts = parse_filename(file_path.name)
            if parts is None:
                unrecognized_files.append(
                    {"project": project_folder.name, "filename": file_path.name}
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
                    "annotated_preview": None,
                    "notes_path": project_folder / f"{gel_name}.json",
                    "project_path": project_folder,
                    "has_notes": False,
                }

            gel = gels[key]
            gel["files"].append(file_path.name)
            if parts["channel"]:
                channels = set(gel["channel"].split(", ")) if gel["channel"] else set()
                channels.add(parts["channel"])
                gel["channel"] = ", ".join(sorted(channels))
            if parts["ending"].lower() == ".jpg":
                gel["preview"] = file_path.name
            elif parts["ending"].lower() == ".annotated.png":
                gel["annotated_preview"] = file_path.name

    gel_list = list(gels.values())
    for gel in gel_list:
        gel["files"].sort()
        scanner_files = [
            filename
            for filename in gel["files"]
            if parse_filename(filename)["ending"].lower() != ".annotated.png"
        ]
        original_files = scanner_files or gel["files"]
        jpeg_files = [
            filename
            for filename in original_files
            if parse_filename(filename)["ending"].lower() == ".jpg"
        ]
        gel["original_filename"] = (
            jpeg_files[0] if jpeg_files else original_files[0]
        )
        if generate_previews and gel["preview"] is None:
            tiff_files = [
                filename
                for filename in original_files
                if parse_filename(filename)["ending"].lower() == ".tif"
            ]
            if tiff_files:
                gel["preview"] = make_tiff_preview(
                    gel["project_path"] / tiff_files[0]
                )
        gel["has_notes"] = (
            gel["notes_path"].is_file() and not gel["notes_path"].is_symlink()
        )

    return gel_list, unrecognized_files
