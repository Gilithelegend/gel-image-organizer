import json
from pathlib import Path


FIELD_TYPES = {"text", "textarea", "number", "select", "checkboxes"}


# Check that a settings file contains the structures used by the pages.
def validate_settings(settings: object) -> dict:
    if not isinstance(settings, dict):
        raise ValueError("Settings must contain a JSON object.")
    # Ignore the removed field when loading older project settings.
    settings.pop("linked_scan_types", None)
    for key in ("experiment_types", "gel_fields", "lane_fields"):
        if not isinstance(settings.get(key), list):
            raise ValueError(f"Settings must include a {key} list.")
    if not isinstance(settings.get("lane_fields_by_experiment"), dict):
        raise ValueError("Settings must include lane fields by experiment.")
    if not isinstance(settings.get("defaults"), dict):
        raise ValueError("Settings must include defaults.")
    field_defaults = settings.get("field_defaults", {})
    if not isinstance(field_defaults, dict):
        raise ValueError("Field defaults must be an object.")
    if not isinstance(settings.get("band_names"), dict):
        raise ValueError("Settings must include band-name lists.")
    band_names_by_experiment = settings.get("band_names_by_experiment", {})
    if not isinstance(band_names_by_experiment, dict):
        raise ValueError("Band-name templates must be an object.")
    gel_type_presets = settings.get("gel_type_presets", {})
    if not isinstance(gel_type_presets, dict):
        raise ValueError("Gel-type presets must be an object.")
    if not all(isinstance(item, str) for item in settings["experiment_types"]):
        raise ValueError("Experiment types must be text choices.")
    if any(
        experiment not in settings["experiment_types"]
        or not isinstance(category, str)
        or category not in settings["band_names"]
        for experiment, category in band_names_by_experiment.items()
    ):
        raise ValueError("Band-name templates must use configured experiments and lists.")
    if not all(
        isinstance(options, list)
        and all(isinstance(item, str) for item in options)
        for options in settings["lane_fields_by_experiment"].values()
    ):
        raise ValueError("Lane templates must contain lists of field names.")
    if not all(
        isinstance(names, list) and all(isinstance(name, str) for name in names)
        for names in settings["band_names"].values()
    ):
        raise ValueError("Band-name entries must be lists of text.")
    band_name_aliases = settings.get("band_name_aliases", {})
    if not isinstance(band_name_aliases, dict) or any(
        not isinstance(old_name, str)
        or not isinstance(new_name, str)
        or not any(new_name in names for names in settings["band_names"].values())
        for old_name, new_name in band_name_aliases.items()
    ):
        raise ValueError("Band-name aliases must point to configured band names.")

    for field_list in (settings["gel_fields"], settings["lane_fields"]):
        for field in field_list:
            if (
                not isinstance(field, dict)
                or not isinstance(field.get("name"), str)
                or not isinstance(field.get("label"), str)
                or field.get("type") not in FIELD_TYPES
            ):
                raise ValueError("A settings field has an invalid definition.")
            if field["type"] in {"select", "checkboxes"} and not isinstance(
                field.get("options"), list
            ):
                raise ValueError(f"The {field['name']} field needs an options list.")
            if field["type"] in {"select", "checkboxes"} and not all(
                isinstance(option, str) for option in field["options"]
            ):
                raise ValueError(f"The {field['name']} options must be text.")

    gel_field_names = {field["name"] for field in settings["gel_fields"]}
    lane_field_names = {field["name"] for field in settings["lane_fields"]}
    gel_type_field = next(
        (field for field in settings["gel_fields"] if field["name"] == "gel_type"),
        None,
    )
    gel_types = set(gel_type_field.get("options", [])) if gel_type_field else set()
    for gel_type, preset in gel_type_presets.items():
        if (
            gel_type not in gel_types
            or not isinstance(preset, dict)
            or "gel_type" in preset
            or not set(preset).issubset(gel_field_names)
        ):
            raise ValueError("A gel-type preset names invalid fields or gel types.")
    for level, field_names in (
        ("gel", gel_field_names),
        ("lane", lane_field_names),
    ):
        defaults = field_defaults.get(level, {})
        if not isinstance(defaults, dict) or not set(defaults).issubset(field_names):
            raise ValueError(f"{level.title()} defaults name invalid fields.")
    required_gel_fields = {
        "details", "experiment_type", "lane_count",
        "first_lane_position", "last_lane_position",
    }
    if not required_gel_fields.issubset(gel_field_names):
        raise ValueError("Settings are missing required gel fields.")
    if not isinstance(settings.get("default_lane_fields"), list):
        raise ValueError("Settings must include default lane field names.")
    lane_templates = [
        *settings["lane_fields_by_experiment"].values(),
        settings["default_lane_fields"],
    ]
    if any(
        name not in lane_field_names
        for field_names in lane_templates
        for name in field_names
    ):
        raise ValueError("A lane template names a field that is not configured.")
    settings["gel_type_presets"] = gel_type_presets
    settings["band_names_by_experiment"] = band_names_by_experiment
    settings["band_name_aliases"] = band_name_aliases
    return settings


# Load a project's JSON settings file and validate its field definitions.
def load_settings(settings_path: Path) -> dict:
    if settings_path.is_symlink():
        raise ValueError("Refusing to read a symlink as a settings file.")
    if not settings_path.is_file():
        raise FileNotFoundError(f"Settings file not found: {settings_path}")
    with settings_path.open(encoding="utf-8") as settings_file:
        return validate_settings(json.load(settings_file))


# Return the available JSON templates without following symbolic links.
def list_settings_templates(template_folder: Path) -> list[Path]:
    if not template_folder.is_dir():
        raise FileNotFoundError(f"Settings templates not found: {template_folder}")
    return sorted(
        path
        for path in template_folder.iterdir()
        if path.is_file() and not path.is_symlink() and path.suffix.lower() == ".json"
    )


# Copy a checked template into a project as its own settings file.
def copy_settings_template(template_path: Path, settings_path: Path) -> None:
    settings = load_settings(template_path)
    if settings_path.is_symlink():
        raise ValueError("Refusing to write through a symlink as a settings file.")
    with settings_path.open("w", encoding="utf-8") as settings_file:
        json.dump(settings, settings_file, indent=2, ensure_ascii=False)
        settings_file.write("\n")


# Save project settings after checking the field schema.
def save_settings(settings_path: Path, settings: dict) -> None:
    validate_settings(settings)
    if settings_path.is_symlink():
        raise ValueError("Refusing to write through a symlink as a settings file.")
    with settings_path.open("w", encoding="utf-8") as settings_file:
        json.dump(settings, settings_file, indent=2, ensure_ascii=False)
        settings_file.write("\n")


# Add a new choice to a configured dropdown or one of the band-name lists.
def add_dropdown_option(settings: dict, field_name: str, option: str) -> None:
    if not isinstance(field_name, str) or not isinstance(option, str) or not option.strip():
        raise ValueError("Enter a non-empty option.")
    if field_name.startswith("band_names:"):
        category = field_name.split(":", 1)[1]
        options = settings["band_names"].get(category)
        if not isinstance(options, list):
            raise ValueError("Band-name list not found.")
        if option.strip() not in options:
            options.append(option.strip())
        return

    for field_list in (settings["gel_fields"], settings["lane_fields"]):
        for field in field_list:
            if field["name"] == field_name and field["type"] == "select":
                if option.strip() not in field["options"]:
                    field["options"].append(option.strip())
                if field_name == "experiment_type" and option.strip() not in settings[
                    "experiment_types"
                ]:
                    settings["experiment_types"].append(option.strip())
                return
    raise ValueError(f"Dropdown field not found: {field_name}")
