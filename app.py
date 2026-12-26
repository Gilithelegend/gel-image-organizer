import argparse
import csv
import io
import json
import math
import re
import secrets
import zipfile
from pathlib import Path

from flask import (
    Flask,
    abort,
    jsonify,
    redirect,
    render_template,
    request,
    send_file,
    send_from_directory,
    url_for,
)

from gel_annotations import (
    add_tag_to_notes,
    annotation_search_text,
    load_annotation,
    make_display_name,
    make_export_rows,
    parse_bands,
    parse_tags,
    resize_lanes,
    save_annotation,
    set_gel_hidden,
)
from gel_image import create_annotated_image, save_uploaded_annotated_image
from gel_import import (
    apply_import_group,
    make_allowed_values_text,
    make_import_plan,
    gel_original_names,
    read_import_csv,
)
from gel_report import build_report_html, select_report_gels
from gel_scanner import scan_gel_folder
from gel_settings import (
    add_dropdown_option,
    copy_settings_template,
    list_settings_templates,
    load_settings,
    save_settings,
)


SETTINGS_FILENAME = "gel_settings.json"


# Identify likely Finder or browser copies with a numbered suffix.
def is_duplicate_copy(filename: str) -> bool:
    return re.search(r" \([0-9]+\)(?=\.[^/]+$|$)", filename) is not None


# Turn export rows into the shared UTF-8 CSV format.
def export_csv_bytes(gels: list[dict], settings_by_project: dict) -> bytes:
    headers, rows = make_export_rows(gels, settings_by_project)
    output = io.StringIO(newline="")
    writer = csv.DictWriter(output, fieldnames=headers)
    writer.writeheader()
    for row in rows:
        writer.writerow(
            {
                key: json.dumps(value, ensure_ascii=False)
                if isinstance(value, (list, dict))
                else value
                for key, value in row.items()
            }
        )
    return output.getvalue().encode("utf-8-sig")


# Find one gel in the current scan by its generated ID.
def find_gel(main_folder: Path, gel_id: str) -> dict | None:
    gels, _ = scan_gel_folder(main_folder)
    return next((gel for gel in gels if gel["id"] == gel_id), None)


# Find a real project folder without following symlinks.
def find_project_folder(main_folder: Path, project: str) -> Path | None:
    for folder in main_folder.iterdir():
        if folder.name == project and not folder.is_symlink() and folder.is_dir():
            return folder
    return None


# Change the hidden mark for selected gels without touching other notes.
def set_selected_gels_hidden(
    main_folder: Path, gel_ids: list[str], hidden: bool
) -> None:
    if not gel_ids:
        raise ValueError("Select at least one gel.")
    gels, _ = scan_gel_folder(main_folder)
    gels_by_id = {gel["id"]: gel for gel in gels}
    if set(gel_ids) - set(gels_by_id):
        raise ValueError("One or more selected gels were not found.")
    for gel_id in gel_ids:
        set_gel_hidden(gels_by_id[gel_id]["notes_path"], hidden)


# Load an annotated source gel from the target gel's project.
def load_copy_annotation(
    main_folder: Path, target: dict, source_id: str, settings: dict
) -> dict:
    source = find_gel(main_folder, source_id)
    if (
        source is None
        or source["project"] != target["project"]
        or source["id"] == target["id"]
    ):
        raise ValueError("Choose another annotated gel from this project.")
    annotation = load_annotation(source["notes_path"], settings)
    _, annotated = make_display_name(source, annotation, settings)
    if not annotated:
        raise ValueError("The chosen source gel has no annotation to copy.")
    return annotation


# Load a gel's settings and annotation and prepare its display information.
def add_gel_annotation(gel: dict, settings: dict | None) -> dict:
    annotation = load_annotation(gel["notes_path"], settings)
    display_name, annotated = make_display_name(gel, annotation, settings)
    gel["annotation"] = annotation
    gel["display_name"] = display_name
    gel["annotated"] = annotated
    gel["hidden"] = annotation.get("hidden") is True
    gel["experiment_type"] = annotation["gel"].get("experiment_type", "")
    return gel


# Read gels, optionally creating previews, and cache project settings.
def load_gels(
    main_folder: Path, generate_previews: bool = True
) -> tuple[list[dict], list[dict], dict[str, dict | None]]:
    gels, unrecognized = scan_gel_folder(
        main_folder, generate_previews=generate_previews
    )
    settings_by_project = {}
    for gel in gels:
        project = gel["project"]
        if project not in settings_by_project:
            settings_path = gel["project_path"] / SETTINGS_FILENAME
            settings_by_project[project] = (
                load_settings(settings_path) if settings_path.exists() else None
            )
        add_gel_annotation(gel, settings_by_project[project])
    return gels, unrecognized, settings_by_project


# Prepare the available settings fields and values for a gel page.
def gel_page_values(gel: dict, settings: dict) -> dict:
    annotation = gel["annotation"]
    experiment_type = annotation["gel"].get("experiment_type", "")
    lane_field_names = settings["lane_fields_by_experiment"].get(
        experiment_type, settings.get("default_lane_fields", [])
    )
    fields_by_name = {
        field["name"]: field for field in settings["lane_fields"]
    }
    lane_fields = [
        fields_by_name[name]
        for name in lane_field_names
        if name in fields_by_name
    ]
    band_category = settings.get("band_names_by_experiment", {}).get(
        experiment_type, ""
    )
    project_gels = [
        item
        for item in scan_gel_folder(gel["project_path"].parent)[0]
        if item["project"] == gel["project"]
    ]
    other_gels = []
    project_tags = set(annotation.get("tags", []))
    for item in project_gels:
        other_annotation = load_annotation(item["notes_path"], settings)
        name, annotated = make_display_name(item, other_annotation, settings)
        item.update(display_name=name, annotated=annotated)
        project_tags.update(other_annotation["tags"])
        if item["id"] != gel["id"] and annotated:
            other_gels.append(item)
    return {
        "gel_fields": settings["gel_fields"],
        "lane_fields": lane_fields,
        "lanes": annotation["lanes"],
        "other_gels": other_gels,
        "project_tags": sorted(project_tags),
        "gel_type_presets": settings.get("gel_type_presets", {}),
        "band_category": band_category,
        "band_names": settings.get("band_names", {}).get(band_category, []),
        "band_names_by_experiment": settings.get(
            "band_names_by_experiment", {}
        ),
        "settings": settings,
    }


# Read a submitted value and validate it against its configured field.
def read_field_value(field: dict, form, field_name: str):
    if field["type"] == "checkboxes":
        selected = form.getlist(field_name)
        invalid = set(selected) - set(field["options"])
        if invalid:
            raise ValueError(f"Choose valid values for {field['label']}.")
        other_values = form.get(f"other_{field_name}", "")
        selected.extend(
            value.strip()
            for value in other_values.split(";")
            if value.strip() and value.strip() not in selected
        )
        return selected

    value = form.get(field_name, "").strip()
    if value == "__other__":
        value = form.get(f"other_{field_name}", "").strip()
    if field["type"] == "select":
        allowed_values = set(field["options"]) | {"", "__other__"}
        if value not in allowed_values and value != form.get(
            f"other_{field_name}", ""
        ).strip():
            raise ValueError(f"Choose a valid value for {field['label']}.")
        if form.get(field_name) == "__other__":
            value = form.get(f"other_{field_name}", "").strip()
    elif field["type"] == "number" and value:
        try:
            number = float(value)
        except ValueError as error:
            raise ValueError(f"{field['label']} must be a number.") from error
        if not math.isfinite(number):
            raise ValueError(f"{field['label']} must be a finite number.")
        if field_name.endswith("position") and not 0 <= number <= 100:
            raise ValueError(f"{field['label']} must be between 0 and 100.")
        return number
    return value


# Save the gel-level and visible lane fields submitted from the annotation form.
def read_annotation_form(
    form, annotation: dict, settings: dict
) -> dict:
    gel_values = dict(annotation["gel"])
    for field in settings["gel_fields"]:
        field_name = f"gel_{field['name']}"
        gel_values[field["name"]] = read_field_value(field, form, field_name)

    lane_count_field = next(
        field for field in settings["gel_fields"] if field["name"] == "lane_count"
    )
    allowed_lane_counts = {int(option) for option in lane_count_field["options"]}
    lane_count = int(gel_values["lane_count"])
    if lane_count not in allowed_lane_counts:
        raise ValueError("Choose a supported number of lanes.")
    if (
        float(gel_values["first_lane_position"]) >=
        float(gel_values["last_lane_position"])
    ):
        raise ValueError("The first lane position must be before the last.")

    experiment_type = gel_values.get("experiment_type", "")
    band_category = settings.get("band_names_by_experiment", {}).get(
        experiment_type
    )
    experiment_band_names = settings["band_names"].get(band_category, [])
    allowed_band_names = experiment_band_names or list(
        dict.fromkeys(
            name
            for names in settings["band_names"].values()
            for name in names
        )
    )
    annotation["bands"] = parse_bands(
        form.get(
            "bands",
            json.dumps(annotation.get("bands", []), ensure_ascii=False),
        ),
        lane_count,
        allowed_band_names,
    )
    visible_names = settings["lane_fields_by_experiment"].get(
        experiment_type, settings.get("default_lane_fields", [])
    )
    fields_by_name = {
        field["name"]: field for field in settings["lane_fields"]
    }
    lanes = resize_lanes(annotation["lanes"], lane_count)
    for index, lane in enumerate(lanes):
        for name in visible_names:
            field = fields_by_name.get(name)
            if field is not None:
                lane[name] = read_field_value(
                    field, form, f"lane_{index}_{name}"
                )

    annotation["gel"] = gel_values
    annotation["lanes"] = lanes
    annotation["tags"] = parse_tags(form.get("tags", ""))
    annotation["title"] = gel_values.get("details", annotation.get("title", ""))
    return annotation


# Read the submitted structured fields from the gel form.
def update_annotation_from_form(form, annotation: dict, settings: dict) -> dict:
    return read_annotation_form(form, annotation, settings)


# Build the fixed output path for the app-owned annotated PNG.
def annotated_image_path(gel: dict) -> Path:
    return gel["notes_path"].with_name(
        f"{gel['notes_path'].stem}.annotated.png"
    )


# Create the Flask app and connect the pages to the supplied gel folder.
def create_app(main_folder: Path) -> Flask:
    scan_gel_folder(main_folder)
    app = Flask(__name__)
    app.config["MAIN_FOLDER"] = main_folder
    app.config["SETTINGS_TEMPLATES"] = Path(__file__).parent / "settings_templates"
    app.config["MAX_CONTENT_LENGTH"] = 16 * 1024 * 1024
    pending_imports = {}

    # Show gels with search, filters, and project or date sorting.
    @app.get("/")
    def gel_list():
        try:
            all_gels, _, _ = load_gels(
                app.config["MAIN_FOLDER"]
            )
        except ValueError as error_message:
            abort(500, description=str(error_message))

        show_hidden = request.args.get("show_hidden") == "yes"
        gels = [
            gel for gel in all_gels if show_hidden or not gel["hidden"]
        ]
        visible_gels = list(gels)
        projects = sorted({gel["project"] for gel in gels})
        selected_project = request.args.get("project", "")
        selected_date = request.args.get("date", "")
        selected_experiment = request.args.get("experiment_type", "")
        selected_minicircle = request.args.get("minicircle", "")
        selected_label = request.args.get("label", "")
        selected_tag = request.args.get("tag", "").casefold()
        search = request.args.get("search", "").strip()
        tags = sorted(
            {
                tag
                for gel in gels
                for tag in gel["annotation"].get("tags", [])
            }
        )
        if selected_project:
            gels = [gel for gel in gels if gel["project"] == selected_project]
        if selected_date:
            gels = [gel for gel in gels if gel["date"] == selected_date]
        if selected_experiment:
            gels = [
                gel for gel in gels
                if gel["experiment_type"] == selected_experiment
            ]
        if selected_minicircle:
            gels = [
                gel for gel in gels
                if any(
                    lane.get("minicircle") == selected_minicircle
                    for lane in gel["annotation"]["lanes"]
                )
            ]
        if selected_label:
            gels = [
                gel for gel in gels
                if any(
                    (lane.get("minicircle_label") or "unlabeled")
                    == selected_label
                    for lane in gel["annotation"]["lanes"]
                )
            ]
        if selected_tag:
            gels = [
                gel for gel in gels
                if selected_tag in gel["annotation"].get("tags", [])
            ]
        if search:
            gels = [
                gel for gel in gels
                if search.casefold() in annotation_search_text(
                    gel["display_name"], gel["annotation"]
                )
            ]

        sort_order = request.args.get("sort", "date")
        if sort_order == "project":
            gels.sort(key=lambda gel: (gel["project"].casefold(), gel["date"], gel["time"]))
        else:
            sort_order = "date"
            gels.sort(
                key=lambda gel: (gel["date"], gel["time"], gel["project"]),
                reverse=True,
            )

        experiment_types = sorted(
            {
                gel["experiment_type"]
                for gel in visible_gels
                if isinstance(gel["experiment_type"], str)
                and gel["experiment_type"]
            }
        )
        minicircles = sorted(
            {
                lane["minicircle"]
                for gel in visible_gels
                for lane in gel["annotation"]["lanes"]
                if isinstance(lane.get("minicircle"), str)
                and lane["minicircle"]
            }
        )
        labels = {"unlabeled"}
        labels.update(
            lane["minicircle_label"]
            for gel in visible_gels
            for lane in gel["annotation"]["lanes"]
            if isinstance(lane.get("minicircle_label"), str)
            and lane["minicircle_label"]
        )
        return render_template(
            "index.html",
            gels=gels,
            projects=projects,
            selected_project=selected_project,
            selected_date=selected_date,
            selected_experiment=selected_experiment,
            selected_minicircle=selected_minicircle,
            selected_label=selected_label,
            selected_tag=selected_tag,
            search=search,
            experiment_types=experiment_types,
            minicircles=minicircles,
            labels=sorted(labels),
            tags=tags,
            sort_order=sort_order,
            show_hidden=show_hidden,
            report_filters={
                "project": selected_project,
                "date": selected_date,
                "experiment_type": selected_experiment,
                "minicircle": selected_minicircle,
                "label": selected_label,
                "tag": selected_tag,
                "search": search,
                "sort": sort_order,
            },
        )

    # Set up a project's settings file from one of the checked templates.
    @app.route("/project/<path:project>/settings", methods=["GET", "POST"])
    def project_settings(project: str):
        project_folder = find_project_folder(app.config["MAIN_FOLDER"], project)
        if project_folder is None:
            abort(404)
        settings_path = project_folder / SETTINGS_FILENAME
        try:
            templates = list_settings_templates(app.config["SETTINGS_TEMPLATES"])
            current_settings = (
                load_settings(settings_path) if settings_path.exists() else None
            )
        except ValueError as error_message:
            abort(500, description=str(error_message))

        if request.method == "POST":
            if current_settings is not None:
                abort(409, description="This project already has settings.")
            template = next(
                (item for item in templates if item.name == request.form.get("template")),
                None,
            )
            if template is None:
                abort(400, description="Choose one of the available templates.")
            try:
                copy_settings_template(template, settings_path)
            except ValueError as error_message:
                abort(400, description=str(error_message))
            return redirect(url_for("project_settings", project=project))

        return render_template(
            "project.html",
            project=project,
            templates=templates,
            current_settings=current_settings,
        )

    # Add a new dropdown or band-name choice to project settings.
    @app.post("/project/<path:project>/options")
    def add_project_option(project: str):
        project_folder = find_project_folder(app.config["MAIN_FOLDER"], project)
        if project_folder is None:
            abort(404)
        try:
            settings_path = project_folder / SETTINGS_FILENAME
            settings = load_settings(settings_path)
            payload = request.get_json()
            if not isinstance(payload, dict):
                raise ValueError("Send a field and option as JSON.")
            field_name = payload.get("field", "")
            option = payload.get("option", "")
            source_experiment_type = payload.get(
                "source_experiment_type", ""
            )
            add_dropdown_option(
                settings,
                field_name,
                option,
                source_experiment_type,
            )
            save_settings(settings_path, settings)
        except (ValueError, FileNotFoundError) as error_message:
            abort(400, description=str(error_message))
        return jsonify(
            {
                "ok": True,
                "option": option.strip(),
                "band_category": settings["band_names_by_experiment"].get(
                    option.strip()
                ),
                "band_names": settings["band_names"],
            }
        )

    # Copy an annotated gel into the current form without saving its notes.
    @app.post("/gel/<path:gel_id>/copy")
    def copy_annotation(gel_id: str):
        gel = find_gel(app.config["MAIN_FOLDER"], gel_id)
        if gel is None:
            abort(404)
        source_id = request.form.get("source_gel_id", "")
        try:
            settings = load_settings(gel["project_path"] / SETTINGS_FILENAME)
            load_copy_annotation(
                app.config["MAIN_FOLDER"], gel, source_id, settings
            )
        except (FileNotFoundError, ValueError) as error_message:
            abort(400, description=str(error_message))
        return redirect(
            url_for("gel_detail", gel_id=gel_id, copy_from=source_id)
        )

    # Save the current gel and first-lane values as project defaults.
    @app.post("/gel/<path:gel_id>/defaults")
    def save_project_defaults(gel_id: str):
        gel = find_gel(app.config["MAIN_FOLDER"], gel_id)
        if gel is None:
            abort(404)
        try:
            settings = load_settings(gel["project_path"] / SETTINGS_FILENAME)
            annotation = load_annotation(gel["notes_path"], settings)
            source_id = request.form.get("copy_from", "")
            if source_id:
                annotation = load_copy_annotation(
                    app.config["MAIN_FOLDER"], gel, source_id, settings
                )
            annotation = read_annotation_form(
                request.form, annotation, settings
            )
            field_defaults = settings.get(
                "field_defaults", {"gel": {}, "lane": {}}
            )
            lane_defaults = dict(field_defaults.get("lane", {}))
            visible_names = settings["lane_fields_by_experiment"].get(
                annotation["gel"].get("experiment_type", ""),
                settings.get("default_lane_fields", []),
            )
            if annotation["lanes"]:
                for name in visible_names:
                    lane_defaults[name] = annotation["lanes"][0].get(name, "")
            settings["field_defaults"] = {
                "gel": dict(annotation["gel"]),
                "lane": lane_defaults,
            }
            save_settings(gel["project_path"] / SETTINGS_FILENAME, settings)
        except (OSError, ValueError) as error_message:
            abort(400, description=str(error_message))
        return redirect(
            url_for("gel_detail", gel_id=gel_id, defaults_saved="yes")
        )

    # Save the current non-empty gel fields as a preset for the selected type.
    @app.post("/gel/<path:gel_id>/gel-type-preset")
    def save_gel_type_preset(gel_id: str):
        gel = find_gel(app.config["MAIN_FOLDER"], gel_id)
        if gel is None:
            abort(404)
        settings_path = gel["project_path"] / SETTINGS_FILENAME
        try:
            settings = load_settings(settings_path)
            gel_type = request.form.get("gel_gel_type", "").strip()
            preset = {
                field["name"]: read_field_value(
                    field, request.form, f"gel_{field['name']}"
                )
                for field in settings["gel_fields"]
                if field["name"] != "gel_type"
            }
            preset = {
                name: value
                for name, value in preset.items()
                if value not in ("", None, [])
            }
            gel_type_field = next(
                field
                for field in settings["gel_fields"]
                if field["name"] == "gel_type"
            )
            if gel_type not in gel_type_field["options"]:
                raise ValueError("Choose a valid gel type before saving a preset.")
            settings.setdefault("gel_type_presets", {})[gel_type] = preset
            save_settings(settings_path, settings)
        except (OSError, ValueError) as error_message:
            abort(400, description=str(error_message))
        return redirect(
            url_for("gel_detail", gel_id=gel_id, preset_saved="yes")
        )

    # Add one tag to selected gel notes without replacing their other data.
    @app.post("/tags/bulk")
    def add_tag_to_selected():
        gel_ids = list(dict.fromkeys(request.form.getlist("gel_ids")))
        if not gel_ids:
            abort(400, description="Select at least one gel.")
        try:
            tags = parse_tags(request.form.get("tag", ""))
            if len(tags) != 1:
                raise ValueError("Enter exactly one tag.")
            gels, _ = scan_gel_folder(app.config["MAIN_FOLDER"])
            gels_by_id = {gel["id"]: gel for gel in gels}
            unknown_ids = set(gel_ids) - set(gels_by_id)
            if unknown_ids:
                abort(400, description="One or more selected gels were not found.")
            for gel_id in gel_ids:
                add_tag_to_notes(gels_by_id[gel_id]["notes_path"], tags[0])
        except (OSError, ValueError) as error_message:
            abort(400, description=str(error_message))
        return redirect(
            url_for(
                "gel_list",
                tag=tags[0],
                show_hidden=(
                    "yes" if request.form.get("show_hidden") == "yes" else None
                ),
            )
        )

    # Hide the selected gels while preserving all their other notes.
    @app.post("/gels/hide")
    def hide_selected_gels():
        return change_selected_visibility(True)

    # Remove the hidden mark from the selected gels.
    @app.post("/gels/unhide")
    def unhide_selected_gels():
        return change_selected_visibility(False)

    # Save the current hidden setting for the selected gel rows.
    def change_selected_visibility(hidden: bool):
        gel_ids = list(dict.fromkeys(request.form.getlist("gel_ids")))
        try:
            set_selected_gels_hidden(
                app.config["MAIN_FOLDER"], gel_ids, hidden
            )
        except (OSError, ValueError) as error_message:
            abort(400, description=str(error_message))
        return redirect(
            url_for(
                "gel_list",
                show_hidden=(
                    "yes" if request.form.get("show_hidden") == "yes" else None
                ),
            )
        )

    # List one row per lane and download all annotation data as CSV.
    @app.get("/export.csv")
    def export_annotations():
        try:
            gels, _, settings_by_project = load_gels(
                app.config["MAIN_FOLDER"], generate_previews=False
            )
        except ValueError as error_message:
            abort(500, description=str(error_message))
        visible_gels = [gel for gel in gels if not gel["hidden"]]
        return send_file(
            io.BytesIO(export_csv_bytes(visible_gels, settings_by_project)),
            mimetype="text/csv",
            as_attachment=True,
            download_name="gel_annotations.csv",
        )

    # Download a printable report for selected or currently filtered gels.
    @app.post("/export-report")
    def export_report():
        try:
            gels, _, settings_by_project = load_gels(
                app.config["MAIN_FOLDER"], generate_previews=False
            )
            filters = {
                name: request.form.get(f"filter_{name}", "")
                for name in (
                    "project", "date", "experiment_type", "minicircle",
                    "label", "tag", "search", "sort",
                )
            }
            report_gels = select_report_gels(
                gels, request.form.getlist("gel_ids"), filters
            )
            report_html = build_report_html(
                report_gels, settings_by_project
            )
        except (OSError, ValueError) as error_message:
            abort(400, description=str(error_message))
        return send_file(
            io.BytesIO(report_html.encode("utf-8")),
            mimetype="text/html",
            as_attachment=True,
            download_name="gel_report.html",
        )

    # Download the current export-shaped CSV and every project's choices.
    @app.get("/import-template.zip")
    def download_import_template():
        try:
            gels, _, settings_by_project = load_gels(
                app.config["MAIN_FOLDER"], generate_previews=False
            )
        except ValueError as error_message:
            abort(500, description=str(error_message))
        visible_gels = [gel for gel in gels if not gel["hidden"]]
        bundle = io.BytesIO()
        with zipfile.ZipFile(bundle, "w", zipfile.ZIP_DEFLATED) as archive:
            archive.writestr(
                "gel_annotations.csv",
                export_csv_bytes(visible_gels, settings_by_project),
            )
            archive.writestr(
                "allowed_values.txt",
                make_allowed_values_text(settings_by_project),
            )
        return send_file(
            io.BytesIO(bundle.getvalue()),
            mimetype="application/zip",
            as_attachment=True,
            download_name="gel_annotation_import_template.zip",
        )

    # Preview a CSV import without saving any annotation files.
    @app.post("/import/annotations")
    def preview_import_annotations():
        upload = request.files.get("annotations")
        if upload is None or not upload.filename:
            abort(400, description="Choose a CSV file to import.")
        if Path(upload.filename).suffix.lower() != ".csv":
            abort(400, description="The import file must have a .csv extension.")
        try:
            content = upload.read().decode("utf-8-sig")
            rows = read_import_csv(content)
            gels, _, settings_by_project = load_gels(
                app.config["MAIN_FOLDER"], generate_previews=False
            )
            plan = make_import_plan(rows, gels, settings_by_project)
            overwrite = request.form.get("overwrite_existing") == "yes"
            gels_by_id = {gel["id"]: gel for gel in gels}
            for group in plan["groups"]:
                settings = settings_by_project.get(group["project"])
                if settings is None:
                    group["field_count"] = 0
                    continue
                _, group["field_count"] = apply_import_group(
                    gels_by_id[group["gel_id"]]["annotation"],
                    group,
                    settings,
                    overwrite,
                )
            token = secrets.token_urlsafe(24)
            pending_imports[token] = {
                "plan": plan,
                "overwrite": overwrite,
            }
        except (UnicodeDecodeError, ValueError) as error_message:
            abort(400, description=str(error_message))
        return render_template(
            "import_preview.html",
            plan=plan,
            token=token,
            overwrite=overwrite,
        )

    # Apply a previously previewed import to notes JSON files only.
    @app.post("/import/apply")
    def apply_import_annotations():
        token = request.form.get("token", "")
        pending = pending_imports.get(token)
        if pending is None:
            abort(400, description="This import preview has expired.")
        try:
            gels, _, settings_by_project = load_gels(
                app.config["MAIN_FOLDER"], generate_previews=False
            )
            gels_by_id = {gel["id"]: gel for gel in gels}
            updates = []
            for group in pending["plan"]["groups"]:
                gel = gels_by_id.get(group["gel_id"])
                if (
                    gel is None
                    or gel["project"] != group["project"]
                    or sorted(gel_original_names(gel))
                    != group["original_files"]
                ):
                    raise ValueError(
                        f"The gel for {group['display_name']} changed after preview."
                    )
                settings = settings_by_project.get(group["project"])
                if settings is None:
                    continue
                annotation = load_annotation(gel["notes_path"], settings)
                updated, field_count = apply_import_group(
                    annotation, group, settings, pending["overwrite"]
                )
                if field_count:
                    updates.append((gel["notes_path"], updated))
            for notes_path, annotation in updates:
                save_annotation(notes_path, annotation)
        except (OSError, ValueError) as error_message:
            abort(400, description=str(error_message))
        pending_imports.pop(token, None)
        return redirect(url_for("gel_list"))

    # List filenames that do not match the scanner export formats.
    @app.get("/unrecognized")
    def unrecognized_files():
        _, files = scan_gel_folder(app.config["MAIN_FOLDER"])
        for file in files:
            file["duplicate_copy"] = is_duplicate_copy(file["filename"])
        return render_template("unrecognized.html", files=files)

    # Serve a registered gel preview without changing the source file.
    @app.get("/image/<path:gel_id>")
    def gel_image(gel_id: str):
        gel = find_gel(app.config["MAIN_FOLDER"], gel_id)
        if gel is None or gel["preview_path"] is None:
            abort(404)
        return send_from_directory(
            gel["preview_path"].parent, gel["preview_path"].name
        )

    # Serve an annotated PNG only when the scanner associates it with a gel.
    @app.get("/annotated/<path:gel_id>")
    def gel_annotated_image(gel_id: str):
        gel = find_gel(app.config["MAIN_FOLDER"], gel_id)
        if gel is None or gel["annotated_preview_path"] is None:
            abort(404)
        return send_from_directory(
            gel["annotated_preview_path"].parent,
            gel["annotated_preview_path"].name,
        )

    # Generate a labeled copy from the original JPEG and saved lane values.
    @app.post("/gel/<path:gel_id>/annotated")
    def make_annotated_image(gel_id: str):
        gel = find_gel(app.config["MAIN_FOLDER"], gel_id)
        if gel is None or gel["preview_path"] is None:
            abort(404)
        settings_path = gel["project_path"] / SETTINGS_FILENAME
        try:
            settings = load_settings(settings_path)
            source_id = request.form.get("copy_from", "")
            annotation = (
                load_copy_annotation(
                    app.config["MAIN_FOLDER"], gel, source_id, settings
                )
                if source_id
                else load_annotation(gel["notes_path"], settings)
            )
            annotation = update_annotation_from_form(
                request.form, annotation, settings
            )
            save_annotation(gel["notes_path"], annotation)
            display_name = make_display_name(gel, annotation, settings)[0]
            create_annotated_image(
                gel["preview_path"],
                annotated_image_path(gel),
                annotation,
                display_name,
                gel["original_filename"],
            )
        except (OSError, ValueError) as error_message:
            abort(400, description=str(error_message))
        return redirect(url_for("gel_detail", gel_id=gel_id, saved="yes"))

    # Save an uploaded PNG or JPG as the gel's own annotated PNG copy.
    @app.post("/gel/<path:gel_id>/annotated-upload")
    def upload_annotated_image(gel_id: str):
        gel = find_gel(app.config["MAIN_FOLDER"], gel_id)
        if gel is None:
            abort(404)
        upload = request.files.get("annotated_image")
        if upload is None:
            abort(400, description="Choose a PNG or JPG annotated image.")
        try:
            save_uploaded_annotated_image(upload, annotated_image_path(gel))
        except (OSError, ValueError) as error_message:
            abort(400, description=str(error_message))
        return redirect(url_for("gel_detail", gel_id=gel_id, saved="yes"))

    # Toggle one gel's hidden mark without changing its other notes.
    @app.post("/gel/<path:gel_id>/visibility")
    def toggle_gel_visibility(gel_id: str):
        gel = find_gel(app.config["MAIN_FOLDER"], gel_id)
        if gel is None:
            abort(404)
        try:
            annotation = load_annotation(gel["notes_path"])
            hidden = annotation.get("hidden") is True
            set_gel_hidden(gel["notes_path"], not hidden)
        except (OSError, ValueError) as error_message:
            abort(400, description=str(error_message))
        return redirect(url_for("gel_detail", gel_id=gel_id))

    # Show or save one gel's structured annotations.
    @app.route("/gel/<path:gel_id>", methods=["GET", "POST"])
    def gel_detail(gel_id: str):
        gel = find_gel(app.config["MAIN_FOLDER"], gel_id)
        if gel is None:
            abort(404)
        project_folder = gel["project_path"]
        settings_path = project_folder / SETTINGS_FILENAME
        if not settings_path.exists():
            return redirect(
                url_for("project_settings", project=gel["project"])
            )
        try:
            settings = load_settings(settings_path)
            copied_from = request.args.get("copy_from") or request.form.get(
                "copy_from", ""
            )
            annotation = (
                load_copy_annotation(
                    app.config["MAIN_FOLDER"], gel, copied_from, settings
                )
                if copied_from
                else load_annotation(gel["notes_path"], settings)
            )
            display_name, annotated = make_display_name(
                gel, annotation, settings
            )
            gel.update(
                annotation=annotation,
                display_name=display_name,
                annotated=annotated,
                hidden=annotation.get("hidden") is True,
                experiment_type=annotation["gel"].get("experiment_type", ""),
            )
        except ValueError as error_message:
            abort(
                400 if copied_from else 500,
                description=str(error_message),
            )

        if request.method == "POST":
            try:
                annotation = update_annotation_from_form(
                    request.form, annotation, settings
                )
                save_annotation(gel["notes_path"], annotation)
            except ValueError as error_message:
                abort(400, description=str(error_message))
            return redirect(url_for("gel_detail", gel_id=gel_id, saved="yes"))

        page_values = gel_page_values(gel, settings)
        return render_template(
            "gel.html",
            gel=gel,
            annotation=annotation,
            saved=request.args.get("saved") == "yes",
            defaults_saved=request.args.get("defaults_saved") == "yes",
            preset_saved=request.args.get("preset_saved") == "yes",
            copied_from=request.args.get("copy_from", ""),
            **page_values,
        )

    return app


# Start the local web server using the main folder from the command line.
def main() -> None:
    parser = argparse.ArgumentParser(
        description="Browse and annotate Bio-Rad gel exports."
    )
    parser.add_argument("main_folder", type=Path)
    arguments = parser.parse_args()
    app = create_app(arguments.main_folder)
    app.run(debug=False)


if __name__ == "__main__":
    main()
