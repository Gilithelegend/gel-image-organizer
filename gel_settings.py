import json
from pathlib import Path


FIELD_TYPES = {"text", "textarea", "number", "select", "checkboxes"}


# Check that a settings file contains the structures used by the pages.
def validate_settings(settings: object) -> dict:
    if not isinstance(settings, dict):
        raise ValueError("Settings must contain a JSON object.")
    for key in ("experiment_types", "gel_fields", "lane_fields"):
        if not isinstance(settings.get(key), list):
            raise ValueError(f"Settings must include a {key} list.")
    if not isinstance(settings.get("lane_fields_by_experiment"), dict):
        raise ValueError("Settings must include lane fields by experiment.")
    if not isinstance(settings.get("defaults"), dict):
        raise ValueError("Settings must include defaults.")
    if not isinstance(settings.get("linked_scan_types"), list):
        raise ValueError("Settings must include linked-scan relationship choices.")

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
