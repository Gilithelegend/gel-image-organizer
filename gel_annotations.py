import json
import re
from pathlib import Path


# Split, lowercase, and validate one or more tags from a text box.
def parse_tags(value: str) -> list[str]:
    tags = []
    for item in value.replace(",", " ").split():
        tag = item.lstrip("#").casefold()
        if not tag or not re.fullmatch(r"[a-z0-9][a-z0-9_-]*", tag):
            raise ValueError(
                "Tags must be words with letters, numbers, hyphens, or underscores."
            )
        if tag not in tags:
            tags.append(tag)
    return tags


# Normalize older saved tag text and the current list format.
def normalize_saved_tags(value: object) -> list[str]:
    if isinstance(value, str):
        return parse_tags(value)
    if not isinstance(value, list) or not all(
        isinstance(tag, str) for tag in value
    ):
        raise ValueError("Saved tags must be a list of words.")
    return parse_tags(" ".join(value))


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
        values.update(settings.get("field_defaults", {}).get("gel", {}))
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

    if "gel" not in annotation and isinstance(annotation.get("lanes"), str):
        annotation["legacy_lanes"] = annotation["lanes"]
        annotation["lanes"] = []
    gel_values = annotation.get("gel", {})
    lanes = annotation.get("lanes", [])
    if (
        not isinstance(gel_values, dict)
        or not isinstance(lanes, list)
        or not all(isinstance(lane, dict) for lane in lanes)
    ):
        raise ValueError("Gel annotations and lanes must have valid JSON shapes.")
    if "hidden" in annotation and not isinstance(annotation["hidden"], bool):
        raise ValueError("The hidden mark must be true or false.")
    annotation.pop("linked_scans", None)
    annotation["tags"] = normalize_saved_tags(annotation.get("tags", []))
    saved_title = annotation.get("title", "")
    if not isinstance(saved_title, str):
        raise ValueError("The saved title must be text.")

    merged_gel_values = empty_gel_values(settings)
    merged_gel_values.update(gel_values)
    if saved_title and not gel_values.get("details"):
        merged_gel_values["details"] = saved_title

    try:
        lane_count = int(merged_gel_values["lane_count"])
    except (TypeError, ValueError):
        lane_count = int(
            settings["defaults"].get("lane_count", 10) if settings else 10
        )
    if settings:
        lane_count_field = next(
            field
            for field in settings["gel_fields"]
            if field["name"] == "lane_count"
        )
        allowed_counts = {int(option) for option in lane_count_field["options"]}
        if lane_count not in allowed_counts:
            raise ValueError("The saved number of lanes is not supported.")
    lane_defaults = settings.get("field_defaults", {}).get("lane", {}) if settings else {}
    resized_lanes = resize_lanes(lanes, lane_count)
    if not gel_values and not lanes:
        resized_lanes = [dict(lane_defaults) for _ in resized_lanes]
    annotation["title"] = saved_title
    annotation["gel"] = merged_gel_values
    annotation["lanes"] = resized_lanes
    return annotation


# Add one tag to a notes JSON file without changing its other saved values.
def add_tag_to_notes(notes_path: Path, tag: str) -> None:
    if notes_path.suffix.lower() != ".json":
        raise ValueError("Tags must be stored in a JSON notes file.")
    if notes_path.is_symlink():
        raise ValueError("Refusing to write through a symlink.")
    if notes_path.exists():
        with notes_path.open(encoding="utf-8") as notes_file:
            annotation = json.load(notes_file)
        if not isinstance(annotation, dict):
            raise ValueError("The annotations file must contain a JSON object.")
    else:
        annotation = {}
    tags = normalize_saved_tags(annotation.get("tags", []))
    if tag not in tags:
        tags.append(tag)
    annotation["tags"] = tags
    save_annotation(notes_path, annotation)


# Change only the hidden mark in the gel's notes JSON file.
def set_gel_hidden(notes_path: Path, hidden: bool) -> None:
    if notes_path.suffix.lower() != ".json":
        raise ValueError("Hidden marks must be stored in a JSON notes file.")
    if notes_path.is_symlink():
        raise ValueError("Refusing to write through a symlink.")
    if notes_path.exists():
        with notes_path.open(encoding="utf-8") as notes_file:
            annotation = json.load(notes_file)
        if not isinstance(annotation, dict):
            raise ValueError("The annotations file must contain a JSON object.")
    else:
        annotation = {}

    if hidden and annotation.get("hidden") is True:
        return
    if not hidden and "hidden" not in annotation:
        return
    if hidden:
        annotation["hidden"] = True
    else:
        annotation.pop("hidden", None)
    save_annotation(notes_path, annotation)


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
def make_display_name(
    gel: dict, annotation: dict, settings: dict | None = None
) -> tuple[str, bool]:
    values = annotation["gel"]
    details = values.get("details") or annotation.get("title", "")
    experiment_type = values.get("experiment_type", "")
    defaults = {}
    if settings:
        defaults.update(settings["defaults"])
        defaults.update(
            {
                field["name"]: field["default"]
                for field in settings["gel_fields"]
                if "default" in field
            }
        )
        defaults.update(settings.get("field_defaults", {}).get("gel", {}))
    lane_defaults = (
        settings.get("field_defaults", {}).get("lane", {})
        if settings
        else {}
    )
    details_saved = bool(details) and (
        bool(annotation.get("title"))
        or "details" not in defaults
        or not values_match(details, defaults["details"])
    )
    experiment_saved = bool(experiment_type) and (
        "experiment_type" not in defaults
        or not values_match(experiment_type, defaults["experiment_type"])
    )
    saved_gel_values = any(
        value not in ("", None, [])
        and not values_match(value, defaults[name])
        for name, value in values.items()
        if name not in {"details", "experiment_type"} and name in defaults
    ) or any(
        value not in ("", None, [])
        for name, value in values.items()
        if name not in {
            "details", "experiment_type", "lane_count", "thickness_mm",
            "first_lane_position", "last_lane_position",
        } and name not in defaults
    )
    legacy_notes = any(
        value not in ("", None, [])
        for key, value in annotation.items()
        if key not in {"title", "gel", "lanes", "hidden"}
    )
    annotated = bool(
        details_saved
        or experiment_saved
        or saved_gel_values
        or legacy_notes
        or any(
            value not in ("", None, [])
            and (
                name not in lane_defaults
                or not values_match(value, lane_defaults[name])
            )
            for lane in annotation["lanes"]
            for name, value in lane.items()
        )
    )
    if not annotated:
        return gel["time"], False

    parts = [gel["date"]]
    if experiment_type:
        parts.append(re.sub(r"[\s_]+", "-", experiment_type.strip()))
    if details:
        parts.append(re.sub(r"\s+", "-", details.strip()))
    parts.append(gel["time"][:2] + gel["time"][3:5])
    return "_".join(parts), True


# Return searchable text from the display name and saved annotation content.
def annotation_search_text(display_name: str, annotation: dict) -> str:
    return f"{display_name} {json.dumps(annotation, ensure_ascii=False)}".casefold()


# Compare saved form values with defaults, including numeric text from dropdowns.
def values_match(first, second) -> bool:
    try:
        return float(first) == float(second)
    except (TypeError, ValueError):
        return first == second


# Return one export row per lane, using project settings to choose lane columns.
def make_export_rows(
    gels: list[dict], settings_by_project: dict[str, dict | None] | None = None
) -> tuple[list[str], list[dict]]:
    gel_field_names = set()
    lane_field_names = set()
    legacy_field_names = set()
    for gel in gels:
        annotation = gel["annotation"]
        gel_field_names.update(annotation["gel"])
        settings = (
            settings_by_project.get(gel["project"])
            if settings_by_project is not None
            else None
        )
        configured_lane_fields = (
            {field["name"] for field in settings["lane_fields"]}
            if settings is not None
            else None
        )
        visible_lane_fields = (
            settings["lane_fields_by_experiment"].get(
                annotation["gel"].get("experiment_type", ""),
                settings["default_lane_fields"],
            )
            if settings is not None
            else []
        )
        lane_field_names.update(visible_lane_fields)
        if annotation["lanes"]:
            for lane in annotation["lanes"]:
                lane_field_names.update(
                    name
                    for name in lane
                    if configured_lane_fields is None
                    or name in configured_lane_fields
                )
        legacy_field_names.update(
            key
            for key in annotation
            if key not in {"gel", "lanes", "tags", "hidden"}
        )

    fixed_fields = [
        "display_name", "project", "date", "time", "channel", "experiment_type",
        "original_files", "tags", "lane_number",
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
        settings = (
            settings_by_project.get(gel["project"])
            if settings_by_project is not None
            else None
        )
        configured_lane_fields = (
            {field["name"] for field in settings["lane_fields"]}
            if settings is not None
            else None
        )
        visible_lane_fields = (
            settings["lane_fields_by_experiment"].get(
                annotation["gel"].get("experiment_type", ""),
                settings["default_lane_fields"],
            )
            if settings is not None
            else []
        )
        lanes = annotation["lanes"] or [{}]
        for lane_number, lane in enumerate(lanes, start=1):
            row = {
                "display_name": gel["display_name"],
                "project": gel["project"],
                "date": gel["date"],
                "time": gel["time"],
                "channel": gel["channel"],
                "experiment_type": annotation["gel"].get("experiment_type", ""),
                "original_files": "; ".join(
                    filename
                    for filename in gel["files"]
                    if filename != gel.get("annotated_preview")
                ),
                "tags": "; ".join(
                    f"#{tag}" for tag in annotation.get("tags", [])
                ),
                "lane_number": lane_number,
            }
            row.update(
                {f"gel_{name}": value for name, value in annotation["gel"].items()}
            )
            row.update(
                {
                    f"legacy_{name}": value
                    for name, value in annotation.items()
                    if name not in {"gel", "lanes", "tags"}
                }
            )
            row.update(
                {
                    f"lane_{name}": value
                    for name, value in lane.items()
                    if configured_lane_fields is None
                    or name in configured_lane_fields
                }
            )
            row.update(
                {
                    f"lane_{name}": lane.get(name, "")
                    for name in visible_lane_fields
                }
            )
            rows.append(row)
    return headers, rows
