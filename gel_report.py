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


# Turn one saved value into plain text; lists become "a, b".
def plain_report_value(value: object) -> str:
    if isinstance(value, list):
        return ", ".join(str(item) for item in value)
    return str(value)


# Escape one value before placing it in the standalone report.
def escape_report_value(value: object) -> str:
    return html.escape(plain_report_value(value), quote=True)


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
def embed_annotated_image(gel: dict, max_width: int = 1600) -> str:
    annotated_path = ensure_annotated_image(gel)
    if annotated_path is None:
        return ""
    with Image.open(annotated_path) as source:
        source.load()
        image = source.convert("RGB")
    image.thumbnail((max_width, image.height), Image.Resampling.LANCZOS)
    image_data = BytesIO()
    image.save(image_data, format="PNG")
    encoded = base64.b64encode(image_data.getvalue()).decode("ascii")
    return f"data:image/png;base64,{encoded}"


# Write lane numbers as short ranges, for example "2–5, 7".
def lane_ranges(lanes: list[int]) -> str:
    groups: list[list[int]] = []
    for lane in sorted(set(lanes)):
        if groups and lane == groups[-1][1] + 1:
            groups[-1][1] = lane
        else:
            groups.append([lane, lane])
    return ", ".join(
        str(first) if first == last else f"{first}–{last}"
        for first, last in groups
    )


# Show label and value pairs side by side on one line.
def report_facts(pairs: list[tuple[str, object]]) -> str:
    return "".join(
        '<span class="fact">'
        f'<span class="fact-label">{escape_report_value(label)}:</span> '
        f"{escape_report_value(value)}</span>"
        for label, value in pairs
    )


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


# List the lane fields that have a value in at least one lane.
def filled_lane_fields(
    lanes: list[dict], settings: dict | None
) -> list[tuple[str, str]]:
    fields = (
        [(field["name"], field["label"]) for field in settings["lane_fields"]]
        if settings
        else []
    )
    known_fields = {name for name, _ in fields}
    for lane in lanes:
        for name, value in lane.items():
            if name not in known_fields and has_report_value(value):
                fields.append((name, name.replace("_", " ").title()))
                known_fields.add(name)
    return [
        (name, label)
        for name, label in fields
        if any(has_report_value(lane.get(name)) for lane in lanes)
    ]


# Separate lane fields with one repeated value from fields that change.
def split_lane_fields(
    lanes: list[dict], fields: list[tuple[str, str]]
) -> tuple[dict[str, list[tuple[str, str]]], list[tuple[str, str]]]:
    same: dict[str, list[tuple[str, str]]] = {}
    changing = []
    for name, label in fields:
        filled = [
            (number, plain_report_value(lane.get(name)))
            for number, lane in enumerate(lanes, start=1)
            if has_report_value(lane.get(name))
        ]
        values = {value for _, value in filled}
        if len(values) == 1 and len(filled) > 1:
            if len(filled) == len(lanes):
                where = "all lanes"
            else:
                where = "lanes " + lane_ranges([number for number, _ in filled])
            same.setdefault(where, []).append((label, filled[0][1]))
        else:
            changing.append((name, label))
    return same, changing


# Render one compact card with the gel's picture, conditions, lanes, and bands.
def report_gel_section(gel: dict, settings: dict | None, image_uri: str) -> str:
    annotation = gel["annotation"]
    gel_values = annotation["gel"]
    lanes = annotation["lanes"]
    gel_labels = {
        field["name"]: field["label"]
        for field in (settings["gel_fields"] if settings else [])
    }
    gel_facts = [
        (gel_labels.get(name, label), gel_values.get(name))
        for name, label in GEL_DETAIL_FIELDS
        if has_report_value(gel_values.get(name))
    ]
    if gel["channel"]:
        gel_facts.append(("Imaging channel", gel["channel"]))

    same_fields, changing_fields = split_lane_fields(
        lanes, filled_lane_fields(lanes, settings)
    )
    same_html = "".join(
        f'<p class="facts"><strong>Same in {escape_report_value(where)}:'
        f"</strong> {report_facts(pairs)}</p>"
        for where, pairs in same_fields.items()
    )
    lane_html = ""
    if changing_fields:
        lane_html = report_table(
            ["Lane"] + [label for _, label in changing_fields],
            [
                [number] + [lane.get(name, "") for name, _ in changing_fields]
                for number, lane in enumerate(lanes, start=1)
            ],
        )
    bands = annotation.get("bands", [])
    band_html = ""
    if bands:
        band_text = " · ".join(
            f"{band['name']} (lanes {lane_ranges(band['lanes'])})"
            if band["lanes"]
            else band["name"]
            for band in bands
        )
        band_html = (
            f"<p><strong>Bands:</strong> {escape_report_value(band_text)}</p>"
        )

    notebook_fields = [
        ("conclusion", "Conclusion"),
        ("next_step", "Next step"),
        ("notebook_page", "Notebook page"),
    ]
    notebook_html = "".join(
        f"<p><strong>{label}:</strong> {escape_report_value(gel_values[name])}</p>"
        for name, label in notebook_fields
        if has_report_value(gel_values.get(name))
    )
    image_html = (
        f'<img class="gel-image" src="{image_uri}" '
        f'alt="Annotated gel: {escape_report_value(gel["display_name"])}">'
        if image_uri
        else "<p>No annotated image is available.</p>"
    )
    file_line = " · ".join(
        escape_report_value(value)
        for value in (gel["original_filename"], gel["date"])
    )
    return (
        f'<article class="gel-card" id="gel-{gel["report_index"]}">'
        f"<h3>{gel['report_index']}. "
        f"{escape_report_value(gel['display_name'])}</h3>"
        f'<p class="small">{file_line}</p>'
        f'<p class="facts">{report_facts(gel_facts)}</p>'
        f'<div class="gel-body"><div class="gel-picture">{image_html}</div>'
        f'<div class="gel-info">{notebook_html}{same_html}{lane_html}'
        f"{band_html}</div></div></article>"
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
    small_image_uris = {
        gel["id"]: embed_annotated_image(gel, max_width=240)
        for gel in annotated_gels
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
            f'<img class="summary-image" src="{small_image_uris[gel["id"]]}" '
            'alt="Annotated gel">'
            if small_image_uris[gel["id"]]
            else "—"
        )
        summary_rows.append(
            "<tr>"
            f"<td>{gel['report_index']}</td>"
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
        '<table class="summary"><thead><tr><th>#</th><th>Picture</th>'
        "<th>Name</th><th>Date</th><th>Experiment type</th>"
        "<th>Minicircle(s)</th><th>Tags</th><th>Conclusion</th></tr></thead>"
        f"<tbody>{''.join(summary_rows)}</tbody></table>"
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
        f"<td>{escape_report_value(gel['date'])}</td>"
        f"<td>{escape_report_value(gel['display_name'])}</td>"
        f"<td>{escape_report_value(gel['original_filename'])}</td>"
        "</tr>"
        for gel in not_annotated
    )
    not_annotated_html = (
        "<section class=\"not-annotated\"><h2>Not annotated yet</h2>"
        "<table><thead><tr><th>Date</th><th>Name</th><th>Original file</th>"
        f"</tr></thead><tbody>{not_annotated_rows}</tbody></table></section>"
    )
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Gel Image Organizer report</title>
<style>
@page {{ size: A4; margin: 12mm; }}
body {{ font: 10pt/1.35 Arial, sans-serif; color: #111; }}
h1 {{ font-size: 16pt; margin: 0 0 0.2rem; }}
h2 {{ font-size: 12pt; margin: 1.2rem 0 0.3rem; break-after: avoid;
      page-break-after: avoid; }}
h3 {{ font-size: 11pt; margin: 0; }}
p {{ margin: 0.25rem 0; }}
table {{ width: 100%; border-collapse: collapse; margin: 0.4rem 0; }}
th, td {{ border: 1px solid #bbb; padding: 0.15rem 0.35rem; text-align: left;
          vertical-align: top; overflow-wrap: break-word; }}
th {{ background: #eee; }}
thead {{ display: table-header-group; }}
tr, img {{ break-inside: avoid; page-break-inside: avoid; }}
.small {{ color: #555; font-size: 9pt; }}
.summary td {{ vertical-align: middle; }}
.summary td:nth-child(4) {{ white-space: nowrap; }}
.summary-image {{ display: block; max-width: 110px; max-height: 60px; }}
.gel-card {{ border: 1px solid #999; border-radius: 6px; padding: 0.6rem;
             margin: 0.8rem 0; break-inside: avoid; page-break-inside: avoid; }}
.facts {{ line-height: 1.9; }}
.fact {{ display: inline-block; background: #f1f1f1; border-radius: 4px;
         padding: 0 0.4rem; margin-right: 0.3rem; line-height: 1.5; }}
.fact-label {{ color: #555; }}
.gel-body {{ display: flex; gap: 0.8rem; align-items: flex-start;
             margin-top: 0.4rem; }}
.gel-picture {{ flex: 0 0 48%; }}
.gel-info {{ flex: 1 1 0; min-width: 0; }}
.gel-image {{ display: block; max-width: 100%; max-height: 110mm; }}
@media screen {{ body {{ max-width: 1000px; margin: 1.5rem auto;
                         padding: 0 1rem; }} }}
@media print {{ body {{ font-size: 8.5pt; }} }}
</style>
</head>
<body>
<header>
<h1>Gel Image Organizer report</h1>
<p class="small">Project(s): {escape_report_value(project_names or "—")} ·
Made: {date.today().isoformat()} · Gels: {len(gels)} ·
Annotated: {len(annotated_gels)}</p>
</header>
<main>
<h2>1. All annotated gels, one line each</h2>
<p class="small">Click a name to jump to that gel's details.</p>
{summary_table}
<h2>2. Details, one box per gel</h2>
{sections}
{not_annotated_html if not_annotated else ""}
</main>
</body>
</html>"""
