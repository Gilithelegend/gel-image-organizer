import copy
import csv
import io
import json
import math

from gel_annotations import parse_tags, resize_lanes


IDENTITY_COLUMNS = {"project", "original_files", "lane_number"}
IGNORED_LEGACY_FIELDS = {
    "bands", "gel", "hidden", "lanes", "linked_scans", "tags", "title",
}


# Read import rows and check the columns needed to identify each lane.
def read_import_csv(content: str) -> list[dict]:
    try:
        reader = csv.DictReader(io.StringIO(content), strict=True)
        if not reader.fieldnames:
            raise ValueError("The CSV file needs a header row.")
        headers = [header.strip() for header in reader.fieldnames]
        if len(headers) != len(set(headers)):
            raise ValueError("The CSV file has duplicate column names.")
        missing = IDENTITY_COLUMNS - set(headers)
        if missing:
            raise ValueError(
                "The CSV needs these columns: " + ", ".join(sorted(missing))
            )

        rows = []
        for row_number, row in enumerate(reader, start=2):
            if None in row:
                raise ValueError(f"CSV row {row_number} has too many columns.")
            values = {
                key.strip(): (value or "")
                for key, value in row.items()
                if key is not None
            }
            values["_row_number"] = row_number
            rows.append(values)
    except csv.Error as error:
        raise ValueError(f"The CSV file could not be read: {error}") from error
    if not rows:
        raise ValueError("The CSV file has no annotation rows.")
    return rows


# Split the exported semicolon-separated original filenames.
def original_names(value: str) -> frozenset[str]:
    return frozenset(name.strip() for name in value.split(";") if name.strip())


# Return scanner filenames for matching while omitting the annotated copy.
def gel_original_names(gel: dict) -> frozenset[str]:
    return frozenset(
        filename
        for filename in gel["files"]
        if filename != gel.get("annotated_preview")
    )


# Parse a CSV cell according to its configured field type.
def parse_field_value(field: dict, raw_value: str, row_number: int):
    if not raw_value.strip():
        return None
    if field["type"] == "checkboxes":
        try:
            value = json.loads(raw_value)
        except json.JSONDecodeError:
            value = [item.strip() for item in raw_value.split(";") if item.strip()]
        if not isinstance(value, list) or not all(
            isinstance(item, str) for item in value
        ):
            raise ValueError(
                f"CSV row {row_number}: {field['label']} must be a list of choices."
            )
        unique_values = list(dict.fromkeys(value))
        options = field.get("options", [])
        return [item for item in options if item in unique_values] + [
            item for item in unique_values if item not in options
        ]
    if field["type"] == "number":
        try:
            number = float(raw_value)
        except ValueError as error:
            raise ValueError(
                f"CSV row {row_number}: {field['label']} must be a number."
            ) from error
        if not math.isfinite(number):
            raise ValueError(
                f"CSV row {row_number}: {field['label']} must be finite."
            )
        return int(number) if number.is_integer() else number
    return raw_value


# Read old note values that appear in the export's legacy columns.
def parse_legacy_value(raw_value: str):
    if not raw_value.strip():
        return None
    if raw_value.startswith(("[", "{")):
        try:
            return json.loads(raw_value)
        except json.JSONDecodeError:
            return raw_value
    return raw_value


# Resolve the editable experiment type duplicated in export columns.
def row_experiment_type(
    row: dict, field: dict, current_value: str, gel_name: str,
    conflicts: list[dict],
):
    structured = parse_field_value(
        field, row.get("gel_experiment_type", ""), row["_row_number"]
    )
    fixed = parse_field_value(
        field, row.get("experiment_type", ""), row["_row_number"]
    )
    if structured is None:
        return fixed
    if fixed is None or fixed == structured:
        return structured
    if structured == current_value:
        return fixed
    if fixed == current_value:
        return structured
    conflicts.append(
        {
            "gel": gel_name,
            "field": field["label"],
            "values": [str(structured), str(fixed)],
        }
    )
    return None


# Find the distinct non-empty values entered for a gel-level column.
def resolve_gel_value(
    values: list[tuple[int, object]],
    label: str,
    gel_name: str,
    conflicts: list[dict],
):
    distinct = []
    for _, value in values:
        if value not in distinct:
            distinct.append(value)
    if len(distinct) > 1:
        conflicts.append(
            {
                "gel": gel_name,
                "field": label,
                "values": [str(value) for value in distinct],
            }
        )
        return None
    return distinct[0] if distinct else None


# Report imported values that are not choices while keeping their raw values.
def find_unlisted_values(
    project: str, gel_name: str, field: dict, value, invalid_values: list[dict]
) -> None:
    options = field.get("options")
    if not isinstance(options, list):
        return
    values = value if field["type"] == "checkboxes" else [value]
    for item in values:
        if item not in options:
            invalid = {
                "project": project,
                "gel": gel_name,
                "field": field["label"],
                "value": str(item),
            }
            if field["name"] == "lane_count":
                invalid["note"] = "Not imported; choose a configured lane count."
            invalid_values.append(invalid)


# Match CSV rows and collect their requested gel and lane field updates.
def make_import_plan(
    rows: list[dict], gels: list[dict], settings_by_project: dict
) -> dict:
    gel_by_key = {}
    for gel in gels:
        names = gel_original_names(gel)
        key = (gel["project"], names)
        gel_by_key.setdefault(key, []).append(gel)

    matched_rows = {}
    unmatched = []
    for row in rows:
        key = (row["project"].strip(), original_names(row["original_files"]))
        candidates = gel_by_key.get(key, [])
        if len(candidates) != 1:
            unmatched.append(
                {
                    "row": row["_row_number"],
                    "project": row["project"],
                    "original_files": row["original_files"],
                    "reason": "No matching gel" if not candidates else "Ambiguous gel match",
                }
            )
            continue
        gel = candidates[0]
        matched_rows.setdefault(gel["id"], {"gel": gel, "rows": []})[
            "rows"
        ].append(row)

    groups = []
    conflicts = []
    invalid_values = []
    for match in matched_rows.values():
        gel = match["gel"]
        rows_for_gel = match["rows"]
        settings = settings_by_project.get(gel["project"])
        if settings is None:
            groups.append(
                {
                    "gel_id": gel["id"],
                    "project": gel["project"],
                    "original_files": sorted(gel_original_names(gel)),
                    "display_name": gel["display_name"],
                    "gel_values": {},
                    "legacy_values": {},
                    "lane_values": {},
                    "tags": None,
                    "note": "No project settings are installed; no fields can be imported.",
                }
            )
            continue

        gel_fields = {field["name"]: field for field in settings["gel_fields"]}
        lane_fields = {field["name"]: field for field in settings["lane_fields"]}
        gel_inputs = {name: [] for name in gel_fields}
        legacy_inputs = {}
        tag_inputs = []
        lane_inputs = {}
        seen_lanes = set()

        for row in rows_for_gel:
            row_number = row["_row_number"]
            for name, field in gel_fields.items():
                if name == "experiment_type":
                    continue
                column = f"gel_{name}"
                if column in row:
                    value = parse_field_value(
                        field, row[column], row_number
                    )
                    if value is not None:
                        gel_inputs[name].append((row_number, value))
            experiment_field = gel_fields.get("experiment_type")
            if experiment_field is not None:
                experiment_type = row_experiment_type(
                    row,
                    experiment_field,
                    gel["annotation"]["gel"].get("experiment_type", ""),
                    gel["display_name"],
                    conflicts,
                )
                if experiment_type is not None:
                    gel_inputs["experiment_type"].append(
                        (row_number, experiment_type)
                    )
            if row.get("tags", "").strip():
                try:
                    tag_inputs.append(
                        (
                            row_number,
                            parse_tags(row["tags"].replace(";", " ")),
                        )
                    )
                except ValueError as error:
                    raise ValueError(
                        f"CSV row {row_number}: {error}"
                    ) from error

            for column, raw_value in row.items():
                if not column.startswith("legacy_"):
                    continue
                name = column.removeprefix("legacy_")
                if name in IGNORED_LEGACY_FIELDS:
                    continue
                value = parse_legacy_value(raw_value)
                if value is not None:
                    legacy_inputs.setdefault(name, []).append(
                        (row_number, value)
                    )

            try:
                lane_number = int(row["lane_number"])
            except ValueError as error:
                raise ValueError(
                    f"CSV row {row_number}: lane number must be a whole number."
                ) from error
            if lane_number < 1:
                raise ValueError(
                    f"CSV row {row_number}: lane number must be at least 1."
                )
            if lane_number in seen_lanes:
                raise ValueError(
                    f"CSV row {row_number}: duplicate lane {lane_number} "
                    f"for {gel['original_filename']}."
                )
            seen_lanes.add(lane_number)
            lane_inputs[lane_number] = {}
            for name, field in lane_fields.items():
                column = f"lane_{name}"
                if column not in row:
                    continue
                value = parse_field_value(
                    field, row[column], row_number
                )
                if value is not None:
                    lane_inputs[lane_number][name] = value

        gel_values = {}
        for name, values in gel_inputs.items():
            resolved = resolve_gel_value(
                values, gel_fields[name]["label"], gel["display_name"], conflicts
            )
            if resolved is not None:
                find_unlisted_values(
                    gel["project"], gel["display_name"],
                    gel_fields[name], resolved, invalid_values
                )
                if (
                    name == "lane_count"
                    and resolved not in gel_fields[name].get("options", [])
                ):
                    continue
                gel_values[name] = resolved

        legacy_values = {}
        for name, values in legacy_inputs.items():
            resolved = resolve_gel_value(
                values, name.replace("_", " "), gel["display_name"], conflicts
            )
            if resolved is not None:
                legacy_values[name] = resolved

        imported_tags = resolve_gel_value(
            tag_inputs, "Tags", gel["display_name"], conflicts
        )
        lane_field_names = settings["lane_fields_by_experiment"].get(
            gel_values.get(
                "experiment_type", gel["annotation"]["gel"].get("experiment_type", "")
            ),
            settings.get("default_lane_fields", []),
        )
        lane_values = {}
        for lane_number, values in lane_inputs.items():
            lane_values[lane_number] = {
                name: value
                for name, value in values.items()
                if name in lane_field_names
            }
            for name, value in lane_values[lane_number].items():
                find_unlisted_values(
                    gel["project"], gel["display_name"],
                    lane_fields[name], value, invalid_values
                )

        groups.append(
            {
                "gel_id": gel["id"],
                "project": gel["project"],
                "original_files": sorted(gel_original_names(gel)),
                "display_name": gel["display_name"],
                "gel_values": gel_values,
                "legacy_values": legacy_values,
                "lane_values": lane_values,
                "tags": imported_tags,
            }
        )

    unique_invalid = []
    seen_invalid = set()
    for item in invalid_values:
        key = (item["project"], item["gel"], item["field"], item["value"])
        if key not in seen_invalid:
            unique_invalid.append(item)
            seen_invalid.add(key)
    return {
        "groups": groups,
        "unmatched": unmatched,
        "conflicts": conflicts,
        "invalid_values": unique_invalid,
    }


# Apply one import group in memory and return its number of changed fields.
def apply_import_group(
    annotation: dict, group: dict, settings: dict, overwrite: bool
) -> tuple[dict, int]:
    imported = copy.deepcopy(annotation)
    changes = 0

    for name, value in group["gel_values"].items():
        current = imported["gel"].get(name, "")
        if not overwrite and current not in ("", None, []):
            continue
        if current != value:
            imported["gel"][name] = value
            changes += 1
    if "details" in group["gel_values"] and (
        overwrite or not annotation["gel"].get("details")
    ):
        imported["title"] = imported["gel"].get("details", "")

    lane_count = int(imported["gel"].get("lane_count", 10))
    if any(int(number) > lane_count for number in group["lane_values"]):
        raise ValueError(
            f"The imported lane rows for {group['display_name']} exceed "
            f"its selected number of lanes ({lane_count})."
        )
    imported["lanes"] = resize_lanes(imported["lanes"], lane_count)
    lane_field_names = settings["lane_fields_by_experiment"].get(
        imported["gel"].get("experiment_type", ""),
        settings.get("default_lane_fields", []),
    )
    for lane_number, values in group["lane_values"].items():
        lane = imported["lanes"][int(lane_number) - 1]
        for name, value in values.items():
            if name not in lane_field_names:
                continue
            current = lane.get(name, "")
            if not overwrite and current not in ("", None, []):
                continue
            if current != value:
                lane[name] = value
                changes += 1

    for name, value in group["legacy_values"].items():
        current = imported.get(name, "")
        if not overwrite and current not in ("", None, []):
            continue
        if current != value:
            imported[name] = value
            changes += 1

    if group["tags"] is not None:
        current_tags = imported.get("tags", [])
        if overwrite or not current_tags:
            if current_tags != group["tags"]:
                imported["tags"] = group["tags"]
                changes += 1

    if changes:
        tags = imported.get("tags", [])
        if "needs-review" not in tags:
            tags.append("needs-review")
        imported["tags"] = tags
    return imported, changes


# List each project's configured field choices for the template download.
def make_allowed_values_text(settings_by_project: dict) -> str:
    lines = []
    for project, settings in sorted(settings_by_project.items()):
        lines.append(f"Project: {project}")
        if settings is None:
            lines.append("  No settings file is installed.")
            lines.append("")
            continue
        lines.append("  Experiment types: " + ", ".join(settings["experiment_types"]))
        for section_name, key in (
            ("Gel fields", "gel_fields"),
            ("Lane fields", "lane_fields"),
        ):
            lines.append(f"  {section_name}:")
            for field in settings[key]:
                options = field.get("options")
                allowed = (
                    ", ".join(options) if options
                    else {
                        "number": "any finite number",
                        "text": "free text",
                        "textarea": "free text",
                    }[field["type"]]
                )
                lines.append(
                    f"    {field['label']} ({field['name']}): {allowed}"
                )
        lines.append("  Band names (not imported):")
        for category, names in settings["band_names"].items():
            lines.append(f"    {category}: " + ", ".join(names))
        lines.append("")
    return "\n".join(lines)
