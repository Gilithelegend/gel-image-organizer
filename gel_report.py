import base64
from datetime import date
import html
from io import BytesIO
from pathlib import Path
import unicodedata

from PIL import Image

from filename_parser import parse_filename
from gel_annotations import annotation_search_text
from gel_image import create_annotated_image


GEL_DETAIL_FIELDS = [
    ("experiment_type", "Experiment type"),
    ("gel_type", "Gel type"),
    ("acrylamide_percent", "Acrylamide %"),
    ("running_buffer", "Running buffer"),
    ("pre_run", "Pre-run"),
    ("power", "Power"),
    ("run_time", "Run time"),
    ("stain", "Stain"),
    ("loading_dye", "Loading dye"),
    ("ladder", "Ladder"),
    ("quality_flags", "Quality flags"),
]


# Escape one value before placing it in the standalone report.
def escape_report_value(value: object) -> str:
    if isinstance(value, list):
        value = ", ".join(str(item) for item in value)
    return html.escape(str(value), quote=True)


# Return whether a JSON annotation value has anything useful to show.
def has_report_value(value: object) -> bool:
    return value not in ("", None, [])


# Filter and sort gels using the current list-page filter values.
def select_report_gels(
    gels: list[dict], selected_ids: list[str], filters: dict[str, str]
) -> list[dict]:
    visible_gels = [gel for gel in gels if not gel["hidden"]]
    all_ids = {gel["id"] for gel in gels}
    unknown_ids = set(selected_ids) - all_ids
    if unknown_ids:
        raise ValueError("One or more selected gels were not found.")
    if selected_ids:
        selected = set(selected_ids)
        filtered = [gel for gel in visible_gels if gel["id"] in selected]
    else:
        filtered = visible_gels
        for key in ("project", "date", "experiment_type"):
            value = filters.get(key, "")
            if value:
                field = "experiment_type" if key == "experiment_type" else key
                filtered = [gel for gel in filtered if gel[field] == value]
        minicircle = filters.get("minicircle", "")
        if minicircle:
            filtered = [
                gel for gel in filtered
                if any(
                    lane.get("minicircle") == minicircle
                    for lane in gel["annotation"]["lanes"]
                )
            ]
        label = filters.get("label", "")
        if label:
            filtered = [
                gel for gel in filtered
                if any(
                    (lane.get("minicircle_label") or "unlabeled") == label
                    for lane in gel["annotation"]["lanes"]
                )
            ]
        tag = filters.get("tag", "").casefold()
        if tag:
            filtered = [
                gel for gel in filtered
                if tag in gel["annotation"].get("tags", [])
            ]
        search = filters.get("search", "").strip()
        if search:
            filtered = [
                gel for gel in filtered
                if search.casefold() in annotation_search_text(
                    gel["display_name"], gel["annotation"]
                )
            ]

    if filters.get("sort") == "project":
        filtered.sort(
            key=lambda gel: (
                gel["project"].casefold(), gel["date"], gel["time"]
            )
        )
    else:
        filtered.sort(
            key=lambda gel: (gel["date"], gel["time"], gel["project"]),
            reverse=True,
        )
    return filtered


# Find the preview or first regular TIFF without creating a preview cache.
def report_source_image(gel: dict) -> Path | None:
    preview_path = gel.get("preview_path")
    if preview_path is not None:
        return preview_path

    project_path = gel["project_path"]
    for path in sorted(project_path.iterdir()):
        if path.is_symlink() or not path.is_file():
            continue
        filename = unicodedata.normalize("NFC", path.name)
        if filename not in gel["files"]:
            continue
        parts = parse_filename(filename)
        if parts and parts["ending"].lower() == ".tif":
            return path
    return None


# Create a fresh app-owned annotated copy when notes or the source changed.
def ensure_annotated_image(gel: dict) -> Path | None:
    if not gel["annotated"]:
        return None

    output_path = gel["notes_path"].with_name(
        f"{gel['notes_path'].stem}.annotated.png"
    )
    if output_path.is_symlink():
        raise ValueError("Refusing to read or overwrite a symlinked annotated image.")
    source_path = report_source_image(gel)
    timestamps = [
        path.stat().st_mtime_ns
        for path in (gel["notes_path"], source_path)
        if path is not None and path.is_file()
    ]
    needs_refresh = (
        not output_path.is_file()
        or output_path.stat().st_mtime_ns < max(timestamps, default=0)
    )
    if needs_refresh:
        if source_path is None:
            raise ValueError(
                f"No source picture is available for {gel['display_name']}."
            )
        create_annotated_image(
            source_path,
            output_path,
            gel["annotation"],
            gel["display_name"],
            gel["original_filename"],
        )
    return output_path


# Embed a scaled annotated PNG as a self-contained data URI.
def embed_annotated_image(gel: dict) -> str:
    annotated_path = ensure_annotated_image(gel)
    if annotated_path is None:
        return ""
    with Image.open(annotated_path) as source:
        source.load()
        image = source.convert("RGB")
    image.thumbnail((1600, image.height), Image.Resampling.LANCZOS)
    image_data = BytesIO()
    image.save(image_data, format="PNG", optimize=True)
    encoded = base64.b64encode(image_data.getvalue()).decode("ascii")
    return f"data:image/png;base64,{encoded}"


# Build an HTML table from escaped report cells.
def report_table(headers: list[str], rows: list[list[object]]) -> str:
    head = "".join(f"<th>{escape_report_value(item)}</th>" for item in headers)
    body = "".join(
        "<tr>" + "".join(
            f"<td>{escape_report_value(value)}</td>" for value in row
        ) + "</tr>"
        for row in rows
    )
    return f"<table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table>"


# Render one section with the gel's image, saved details, lanes, and bands.
def report_gel_section(gel: dict, settings: dict | None, image_uri: str) -> str:
    annotation = gel["annotation"]
    gel_values = annotation["gel"]
    gel_labels = {
        field["name"]: field["label"]
        for field in (settings["gel_fields"] if settings else [])
    }
    detail_rows = [
        (gel_labels.get(name, label), gel_values.get(name))
        for name, label in GEL_DETAIL_FIELDS
        if has_report_value(gel_values.get(name))
    ]
    if gel["channel"]:
        detail_rows.append(("Imaging channel", gel["channel"]))

    field_definitions = (
        [
            (field["name"], field["label"])
            for field in settings["lane_fields"]
        ]
        if settings
        else []
    )
    known_fields = {name for name, _ in field_definitions}
    for lane in annotation["lanes"]:
        for name, value in lane.items():
            if name not in known_fields and has_report_value(value):
                field_definitions.append((name, name.replace("_", " ").title()))
                known_fields.add(name)
    visible_lane_fields = [
        (name, label)
        for name, label in field_definitions
        if any(
            has_report_value(lane.get(name))
            for lane in annotation["lanes"]
        )
    ]
    lane_headers = ["Lane"] + [label for _, label in visible_lane_fields]
    lane_rows = [
        [index]
        + [lane.get(name, "") for name, _ in visible_lane_fields]
        for index, lane in enumerate(annotation["lanes"], start=1)
    ]
    detail_html = report_table(["Gel field", "Value"], detail_rows)
    lane_html = report_table(lane_headers, lane_rows)
    bands = annotation.get("bands", [])
    band_html = ""
    if bands:
        band_rows = [
            [band["name"], ", ".join(str(lane) for lane in band["lanes"])]
            for band in bands
        ]
        band_html = (
            "<h3>Bands</h3>"
            + report_table(["Band", "Lanes"], band_rows)
        )

    notebook_fields = [
        ("notebook_page", "Notebook page"),
        ("conclusion", "Conclusion"),
        ("next_step", "Next step"),
    ]
    notebook_html = "".join(
        f"<p><strong>{label}:</strong> {escape_report_value(gel_values[name])}</p>"
        for name, label in notebook_fields
        if has_report_value(gel_values.get(name))
    )
    image_html = (
        f'<img class="large-image" src="{image_uri}" '
        f'alt="Annotated gel: {escape_report_value(gel["display_name"])}">'
        if image_uri
        else "<p>No annotated image is available.</p>"
    )
    return (
        f'<article class="gel-section" id="gel-{gel["report_index"]}">'
        f"<h2>{escape_report_value(gel['display_name'])}</h2>"
        f"<p>{escape_report_value(gel['original_filename'])} · "
        f"{escape_report_value(gel['date'])}</p>"
        f"{image_html}<h3>Gel details</h3>{detail_html}"
        f"<h3>Lanes</h3>{lane_html}{band_html}{notebook_html}</article>"
    )


# Make one printable HTML report containing annotated gels only.
def build_report_html(
    gels: list[dict], settings_by_project: dict[str, dict | None]
) -> str:
    annotated_gels = [gel for gel in gels if gel["annotated"]]
    not_annotated = [gel for gel in gels if not gel["annotated"]]
    for index, gel in enumerate(annotated_gels, start=1):
        gel["report_index"] = index

    image_uris = {
        gel["id"]: embed_annotated_image(gel) for gel in annotated_gels
    }
    project_names = ", ".join(
        sorted({gel["project"] for gel in gels}, key=str.casefold)
    )
    summary_rows = []
    for gel in annotated_gels:
        minicircles = list(
            dict.fromkeys(
                lane.get("minicircle", "")
                for lane in gel["annotation"]["lanes"]
                if lane.get("minicircle")
            )
        )
        tags = gel["annotation"].get("tags", [])
        conclusion = gel["annotation"]["gel"].get("conclusion", "")
        image_cell = (
            f'<img class="summary-image" src="{image_uris[gel["id"]]}" '
            'alt="Annotated gel">'
            if image_uris[gel["id"]]
            else "—"
        )
        summary_rows.append(
            "<tr>"
            f"<td>{image_cell}</td>"
            f'<td><a href="#gel-{gel["report_index"]}">'
            f"{escape_report_value(gel['display_name'])}</a></td>"
            f"<td>{escape_report_value(gel['date'])}</td>"
            f"<td>{escape_report_value(gel['experiment_type'] or '—')}</td>"
            f"<td>{escape_report_value(minicircles)}</td>"
            f"<td>{escape_report_value([f'#{tag}' for tag in tags])}</td>"
            f"<td>{escape_report_value(conclusion)}</td>"
            "</tr>"
        )
    summary_table = (
        "<table><thead><tr><th>Picture</th><th>Name</th><th>Date</th>"
        "<th>Experiment type</th><th>Minicircle(s)</th><th>Tags</th>"
        f"<th>Conclusion</th></tr></thead><tbody>{''.join(summary_rows)}</tbody></table>"
    )
    sections = "".join(
        report_gel_section(
            gel,
            settings_by_project.get(gel["project"]),
            image_uris[gel["id"]],
        )
        for gel in annotated_gels
    )
    not_annotated_rows = "".join(
        "<tr>"
        f"<td>{escape_report_value(gel['display_name'])}</td>"
        f"<td>{escape_report_value(gel['original_filename'])}</td>"
        f"<td>{escape_report_value(gel['date'])}</td>"
        "</tr>"
        for gel in not_annotated
    )
    not_annotated_html = (
        "<section class=\"not-annotated\"><h2>Not annotated yet</h2>"
        "<table><thead><tr><th>Name</th><th>Original file</th><th>Date</th>"
        f"</tr></thead><tbody>{not_annotated_rows}</tbody></table></section>"
    )
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Gel Image Organizer report</title>
<style>
@page {{ size: A4; margin: 14mm; }}
body {{ font: 10pt/1.4 Arial, sans-serif; color: #111; }}
h1, h2, h3 {{ line-height: 1.2; }}
table {{ width: 100%; border-collapse: collapse; margin: 0.6rem 0 1rem; }}
th, td {{ border: 1px solid #999; padding: 0.35rem; text-align: left;
          vertical-align: top; overflow-wrap: anywhere; }}
thead {{ display: table-header-group; }}
tr, img {{ break-inside: avoid; page-break-inside: avoid; }}
.summary-image {{ display: block; width: auto; max-width: 150px;
                  max-height: 90px; }}
.large-image {{ display: block; width: auto; max-width: 100%;
                max-height: 245mm; object-fit: contain; margin: 1rem auto; }}
.gel-section {{ break-before: page; page-break-before: always; }}
.not-annotated {{ break-before: page; page-break-before: always; }}
@media screen {{ body {{ max-width: 1100px; margin: 2rem auto; }} }}
</style>
</head>
<body>
<header>
<h1>Gel Image Organizer report</h1>
<p>Project(s): {escape_report_value(project_names or "—")}</p>
<p>Made: {date.today().isoformat()} · Gels: {len(gels)}</p>
</header>
<main>
<h2>Summary</h2>
{summary_table}
{sections}
{not_annotated_html if not_annotated else ""}
</main>
</body>
</html>"""
