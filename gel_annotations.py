import json
import re
from pathlib import Path


# Build empty gel-level values from the project's field definitions.
def empty_gel_values(settings: dict | None) -> dict:
    values = {}
    if settings:
        for field in settings["gel_fields"]:
            values[field["name"]] = field.get("default", [])
            if field["type"] != "checkboxes" and isinstance(
                values[field["name"]], list
            ):
                values[field["name"]] = ""
        for name, value in settings["defaults"].items():
            if values.get(name) in ("", None):
                values[name] = value
    else:
        values["lane_count"] = 10
    return values


# Expand saved lane data to the selected number of lanes.
def resize_lanes(lanes: list, lane_count: int) -> list[dict]:
    resized = []
    for index in range(lane_count):
        lane = lanes[index] if index < len(lanes) else {}
        resized.append(dict(lane) if isinstance(lane, dict) else {})
    return resized


# Load structured annotations while keeping previous notes JSON fields intact.
def load_annotation(notes_path: Path, settings: dict | None = None) -> dict:
    if notes_path.suffix.lower() != ".json":
        raise ValueError("Annotations must be stored in a JSON file.")
    if notes_path.is_symlink():
        raise ValueError("Refusing to read a symlink as an annotations file.")
    if notes_path.exists():
        with notes_path.open(encoding="utf-8") as notes_file:
            annotation = json.load(notes_file)
        if not isinstance(annotation, dict):
            raise ValueError("The annotations file must contain a JSON object.")
    else:
        annotation = {}

    gel_values = annotation.get("gel", {})
    lanes = annotation.get("lanes", [])
    if not isinstance(gel_values, dict) or not isinstance(lanes, list):
        raise ValueError("Gel annotations and lanes must have valid JSON shapes.")
    saved_title = annotation.get("title", "")
    if not isinstance(saved_title, str):
        raise ValueError("The saved title must be text.")

    merged_gel_values = empty_gel_values(settings)
    merged_gel_values.update(gel_values)
    if not merged_gel_values.get("details") and saved_title:
        merged_gel_values["details"] = saved_title

    try:
        lane_count = int(merged_gel_values["lane_count"])
    except (TypeError, ValueError):
        lane_count = int(
            settings["defaults"].get("lane_count", 10) if settings else 10
        )
    annotation["title"] = saved_title
    annotation["gel"] = merged_gel_values
    annotation["lanes"] = resize_lanes(lanes, lane_count)
    annotation.setdefault("linked_scans", [])
    return annotation


# Save structured annotations only to the gel's own JSON notes file.
def save_annotation(notes_path: Path, annotation: dict) -> None:
    if notes_path.suffix.lower() != ".json":
        raise ValueError("Annotations must be stored in a JSON file.")
    if notes_path.is_symlink():
        raise ValueError("Refusing to write through a symlink.")
    with notes_path.open("w", encoding="utf-8") as notes_file:
        json.dump(annotation, notes_file, indent=2, ensure_ascii=False)
        notes_file.write("\n")


# Make the requested date, experiment, details, and time display name.
def make_display_name(gel: dict, annotation: dict) -> tuple[str, bool]:
    values = annotation["gel"]
    details = values.get("details") or annotation.get("title", "")
    experiment_type = values.get("experiment_type", "")
    annotated = bool(
        details
        or experiment_type
        or any(any(str(value) for value in lane.values()) for lane in annotation["lanes"])
    )
    if not annotated:
        return gel["time"], False

    parts = [gel["date"]]
    if experiment_type:
        parts.append(re.sub(r"[\s_]+", "-", experiment_type.strip()))
    if details:
        parts.append(re.sub(r"[\s_]+", "-", details.strip()))
    parts.append(gel["time"][:2] + gel["time"][3:5])
    return "_".join(parts), True


# Return searchable text from the display name and saved annotation content.
def annotation_search_text(display_name: str, annotation: dict) -> str:
    return f"{display_name} {json.dumps(annotation, ensure_ascii=False)}".casefold()


# Return one export row for each lane with its gel-level context repeated.
def make_export_rows(gels: list[dict]) -> tuple[list[str], list[dict]]:
    gel_field_names = set()
    lane_field_names = set()
    legacy_field_names = set()
    for gel in gels:
        annotation = gel["annotation"]
        gel_field_names.update(annotation["gel"])
        if annotation["lanes"]:
            for lane in annotation["lanes"]:
                lane_field_names.update(lane)
        legacy_field_names.update(
            key for key in annotation if key not in {"gel", "lanes", "linked_scans"}
        )

    fixed_fields = [
        "display_name", "project", "date", "time", "channel", "experiment_type",
        "original_files", "linked_scans", "lane_number",
    ]
    headers = (
        fixed_fields
        + [f"gel_{name}" for name in sorted(gel_field_names)]
        + [f"legacy_{name}" for name in sorted(legacy_field_names)]
        + [f"lane_{name}" for name in sorted(lane_field_names)]
    )
    rows = []
    for gel in gels:
        annotation = gel["annotation"]
        lanes = annotation["lanes"] or [{}]
        for lane_number, lane in enumerate(lanes, start=1):
            row = {
                "display_name": gel["display_name"],
                "project": gel["project"],
                "date": gel["date"],
                "time": gel["time"],
                "channel": gel["channel"],
                "experiment_type": annotation["gel"].get("experiment_type", ""),
                "original_files": "; ".join(gel["files"]),
                "linked_scans": annotation.get("linked_scans", []),
                "lane_number": lane_number,
            }
            row.update(
                {f"gel_{name}": value for name, value in annotation["gel"].items()}
            )
            row.update(
                {
                    f"legacy_{name}": value
                    for name, value in annotation.items()
                    if name not in {"gel", "lanes", "linked_scans"}
                }
            )
            row.update({f"lane_{name}": value for name, value in lane.items()})
            rows.append(row)
    return headers, rows
