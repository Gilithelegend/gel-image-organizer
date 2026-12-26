# How the project works

This guide describes every project file and function in plain language.
The app now uses structured gel and lane annotations driven by project JSON
settings. The existing `details` value is shown in the Name box and, when
filled, becomes the exact display name.

## Project and setup files

### `.gitignore`

This file tells Git not to track Python cache files, pytest's cache, or the local virtual environment. These files are generated on each computer and are not part of the app.

### `PROMPTS.md`

This file keeps the original project requirements and follow-up requests,
including the structured annotation specification. It records intended
behavior and safety rules so they remain easy to check.

### `README.md`

This is the user guide for the app, including why it was built, input naming,
project settings, structured annotations, search, CSV export, installation,
tests, and startup. It also explains that original gel image files are never
changed.

### `EXPLAIN.md`

This file is the beginner-oriented guide to every code, test, template, and sample-data file. Its final section gives the commands to install dependencies, run tests, and start the app.

### `requirements.txt`

This file lists Flask, pytest, and Pillow. Flask serves the local web pages,
pytest runs the tests, and Pillow creates and validates annotated image copies.

### `make_sample_data.py`

This script creates clearly synthetic grey-rectangle gel pictures with
realistic scanner filenames. It copies settings into both demo projects,
writes one complete gel and lane annotation with two bands and a tag, and
generates that gel's annotated PNG. It can be run again to recreate the demo.

### `docs/demo.png`

This screenshot shows the sample gel list using the generated demonstration
data. It contains no real lab pictures or results.

## Python files and functions

### `filename_parser.py`

This file holds the filename pattern and a function that extracts the parts of one export filename. The scanner uses it so filename rules are written in one place.

#### `parse_filename(filename)`

This function returns a dictionary containing account, date, time, channel,
and ending when the filename matches the export pattern. It changes channel
underscores to spaces and removes registered-mark symbols, including the
misread `Â®` sequence. It normalizes input to Unicode NFC before matching.
It returns `None` for a filename that does not match.

### `gel_scanner.py`

This file reads project folders and prepares gel records for the web app. It
does not modify scanner images; it can ask Pillow to create a small preview
copy from a regular TIFF when a JPEG is missing.

#### `scan_gel_folder(main_folder, generate_previews=True)`

This function groups recognized files by project, account, date, and time,
records NFC-normalized display filenames and previews, and returns nonmatching
filenames separately. It keeps the actual source paths so decomposed macOS
filenames can still be opened. JPEGs take preview priority over regular PNGs;
if neither is present, the first regular `.tif` is the preview source.
Raw16 and annotated copies are never previews. It raises an error if the main
folder is missing or is not a folder. The `generate_previews` switch lets CSV
and import routes scan without writing cached image copies.

### `gel_notes.py`

This file contains the list of supported note fields, including the gel title,
and the allowed result choices. Its functions read and write only the JSON
notes file for a gel.

#### `load_notes(notes_path)`

This function reads the JSON notes file and returns the saved text for each
form field. If no notes file exists or an older file has no title, it returns
empty values for missing fields; it rejects invalid data and symlinked files.

#### `save_notes(notes_path, form_values)`

This function saves only the allowed form fields, including the title, as JSON
and checks that the result is one of the supported choices. It refuses non-JSON
paths and symlinked notes files to help protect image files.

### `gel_settings.py`

This file reads, validates, and copies a project's `gel_settings.json` file.
Those settings define the gel and lane fields, dropdown choices, experiment
templates, and band-name lists without putting those choices in Python code.

#### `validate_settings(settings)`

This function checks that a settings object has the lists and field definitions
the forms need, including gel and lane field defaults. It removes the retired
linked-scan setting when loading an older project file and raises a clear error
for malformed configuration. Gel-type presets are optional for older settings;
when present, their gel types and field names must exist in the settings. It
also checks that experiment-to-band-list mappings point at configured names
and that old band-name aliases point to a current configured name. The S1
denaturing list is `stuck in well`, `DS MC`, `SS MC`, `SS linear, full length`,
`short fragment`, and `smear`; the native library PCR list stays unchanged.

#### `load_settings(settings_path)`

This function reads one project's settings JSON, fills missing keys from its
source template (or the S1 template when the source is unknown), and validates
the result. It writes the upgraded settings back while preserving existing
choices and refuses symlinked settings paths.

#### `upgrade_project_settings(settings_path, settings)`

This helper copies only absent template keys into a project settings object.
It filters template mappings to match the project's existing experiment types,
fields, and band names before saving an upgrade.

#### `list_settings_templates(template_folder)`

This function lists direct JSON template files in the repository's settings
template folder. It ignores directories and symlinks so only regular templates
can be selected.

#### `copy_settings_template(template_path, settings_path)`

This function validates a chosen template and writes a project-local copy
named `gel_settings.json`. It refuses to write through a symlink.
It also records the source template so future upgrades use the same starting
point.

#### `save_settings(settings_path, settings)`

This function validates and writes changed project settings. The editable
dropdown and band-name controls use it after adding a new choice.

#### `copy_experiment_setup(settings, source_type, new_type)`

This helper copies the selected experiment's lane fields and band-name list
when a new experiment type is added. An unmapped type receives the project-wide
band-name list.

#### `add_dropdown_option(settings, field_name, option, source_experiment_type)`

This function appends a new choice to a configured dropdown or band-name list.
When the choice is a new experiment type, it also saves a copy of the selected
type's lane and band configuration.

### `gel_annotations.py`

This file loads and saves gel-level and lane-level annotation data in the
per-gel JSON file used by older notes. It also prepares display names, search
text, and lane-by-lane CSV export rows.

#### `empty_gel_values(settings)`

This function creates empty gel form values from the configured fields and
defaults. It applies the project's gel defaults when a gel has no annotation.

#### `resize_lanes(lanes, lane_count)`

This function returns exactly the requested number of lane dictionaries,
keeping existing lane data where possible. It supports switching between the
configured lane counts.

#### `normalize_bands(bands, lane_count, allowed_names=None)`

This function checks each saved band name, percentage position, and lane
number. When an experiment has a configured band list, names must come from it.

#### `parse_bands(value, lane_count, allowed_names=None)`

This function reads the hidden JSON value from the gel form and validates it
with `normalize_bands`. Old notes without a bands field load as an empty list.

#### `migrate_band_names(bands, aliases)`

This helper changes an old band label to its current settings label in memory.
It keeps each band's position and lane list and does not rewrite saved notes.

#### `load_annotation(notes_path, settings)`

This function reads the per-gel JSON, merges configured defaults, and ensures
there is one lane record per lane. It preserves prior note keys and carries an
older title into the Details field, while the gel page keeps other legacy
notes visible in a Previous notes section. Old linked-scan data is ignored,
the hidden mark remains separate from annotation status, and new gels receive
the project's lane defaults. Old band names are displayed with their current
labels without rewriting the notes JSON.

#### `parse_tags(value)`

This function splits tags on spaces or commas, removes leading `#` signs,
converts them to lowercase, and rejects invalid tag names.

#### `normalize_saved_tags(value)`

This helper reads the current list format or older text tags and returns
normalized lowercase tag words.

#### `add_tag_to_notes(notes_path, tag)`

This function adds one tag to a notes JSON file without changing its other
saved values. The list page uses it for the multi-gel tag action.

#### `set_gel_hidden(notes_path, hidden)`

This function adds or removes only the `hidden` key in a gel's notes JSON.
Hiding an unannotated gel does not make it look annotated.

#### `save_annotation(notes_path, annotation)`

This function writes the structured annotation to the existing notes JSON
path. It refuses non-JSON paths and symlinked files.

#### `make_display_name(gel, annotation, settings=None)`

This function returns a saved Name exactly, or combines scan date, experiment
type, and compact scan time when Name is empty. It returns an automatic name
even for unannotated gels and separately reports annotation status.

#### `values_match(first, second)`

This helper compares a saved value with its configured default, including
numbers submitted as text. It prevents default values alone from making a gel
look annotated.

#### `annotation_search_text(display_name, annotation)`

This function turns the display name and saved annotation into case-insensitive
search text. The list page uses it for names, minicircles, and notes.

#### `make_export_rows(gels, settings_by_project)`

This function repeats gel-level information and original filenames into one
CSV row per lane and includes tags and the band names assigned to that lane.
For configured projects, it adds
the lane fields shown for each experiment to the CSV headers, including blank
fields from older notes. Removed fields do not create columns.

### `gel_import.py`

This file reads export-shaped CSV files and builds an import plan without
writing notes. The plan matches rows by project, original filenames, and lane
number; it reports unmatched rows, non-choice values, and gel-level conflicts.
The apply helper fills only empty values unless overwrite is selected, skips
conflicting fields, ignores bands, and adds `needs-review` when a gel changes.
Unknown dropdown values remain custom values, except an unsupported lane count
is skipped because saved lane counts must be configured.

#### `read_import_csv(content)`

This function checks the CSV header and reads its rows, including their source
line numbers for preview messages.

#### `original_names(value)`

This helper splits the export's semicolon-separated original filenames into a
set used to match the gel.

#### `gel_original_names(gel)`

This helper gets a gel's scanner filenames while omitting its app-generated
annotated copy.

#### `parse_field_value(field, raw_value, row_number)`

This function reads checkbox lists and numeric fields using the types in the
project settings. A malformed number or choice-list shape is reported with
its CSV row number.

#### `parse_legacy_value(raw_value)`

This helper retains older free-note columns from existing exports.

#### `row_experiment_type(row, field, current_value, gel_name, conflicts)`

This helper handles the export's repeated experiment-type columns, choosing
the edited value when one copy still matches the saved annotation.

#### `resolve_gel_value(values, label, gel_name, conflicts)`

This helper returns a consistent gel-level value or records a conflict when
rows for the same gel disagree.

#### `find_unlisted_values(project, gel_name, field, value, invalid_values)`

This function reports choices that are not configured while leaving the
custom value available as "Other" in dropdown fields.

#### `make_import_plan(rows, gels, settings_by_project)`

This function matches each CSV row to its gel, groups lane data, and builds
the preview plan. Conflicting gel-level values are reported and omitted.

#### `apply_import_group(annotation, group, settings, overwrite)`

This function prepares changed annotation data in memory and returns the
number of changed fields. It does not write files.

#### `make_allowed_values_text(settings_by_project)`

This function formats project settings' field choices for the
`allowed_values.txt` file inside the template ZIP.

### `gel_image.py`

This file creates cached TIFF previews, makes annotated PNG copies, and safely
converts uploaded PNG or JPG files to the app-owned output name. It never
writes to a scanner image path.

#### `make_tiff_preview(source_path)`

This function writes a maximum 640-pixel JPEG preview into the hidden
`.gel-image-organizer-preview-cache` folder. It reuses a cache unless the TIFF
has a newer modification time and never changes the TIFF.

#### `make_lane_label(lane, lane_number)`

This function makes a compact label from the minicircle, enzyme, dilution, and
time for sample lanes. Fluorescein-labeled samples get "(F)" after the
minicircle name. Other lane roles use their role name.

#### `create_annotated_image(source_path, output_path, annotation, display_name, original_filename)`

This function puts rotated lane labels in a white strip above a copy of the
source preview. At the bottom it writes the display name and original filename.
It draws band ticks and names in the white margin to the right of the gel,
never across the source image, and writes only the separate `.annotated.png`.
The source can be JPEG, PNG, or TIFF. Lane-label font size is scaled to the
image width, and the top strip is sized for the longest rotated label.

#### `save_uploaded_annotated_image(upload, output_path)`

This function verifies a PNG or JPEG upload and converts it to the app's PNG
output. It uses a fixed output path rather than trusting the uploaded filename.

### `app.py`

This file builds the Flask app and connects the pages to the folder supplied at startup. It also contains the command-line entry point used to start the local server.

#### `export_csv_bytes(gels, settings_by_project)`

This helper converts the shared export rows to UTF-8 CSV bytes for downloads.

#### `find_gel(main_folder, gel_id)`

This function rescans the main folder and finds the gel whose generated ID
matches the requested page. It prevents a URL from selecting an arbitrary
filesystem path.

#### `find_project_folder(main_folder, project)`

This function finds a direct, non-symlink project folder by its displayed
name. It keeps project settings routes inside the chosen main folder.

#### `add_gel_annotation(gel, settings)`

This function loads a gel's JSON annotation and adds its display name and
annotation status for the list page. It supports both old notes and newer
structured annotations.

#### `load_gels(main_folder, generate_previews=True)`

This function scans gels, loads each project's optional settings, and prepares
annotations for the list and export pages. It reads a project's settings once
per request, even when that project has several gels. Import and export routes
disable preview creation so their requests do not write image copies.

#### `gel_page_values(gel, settings)`

This function picks the lane fields for the gel's experiment type and finds
project tags and other annotated gels. The gel page uses them for tag buttons
and the copy-from-gel dropdown. It also passes gel-type presets to the page so
the browser can fill blank fields when a gel type is selected, and passes the
experiment's settings-based band-name choices.

#### `read_field_value(field, form, field_name)`

This function reads one submitted field using its configured type and choices.
It validates dropdowns, checkbox lists, and numeric values before saving.

#### `read_annotation_form(form, annotation, settings)`

This function updates gel, lane, tag, and band values from the submitted form.
It checks lane counts, label positions, band names, percentages, and lane
numbers. If the chosen type has no non-empty band list, band names are checked
against all project band names; hidden lane values remain intact when an
experiment type changes the visible fields.

#### `update_annotation_from_form(form, annotation, settings)`

This helper reads the submitted values using the project's settings.

#### `annotated_image_path(gel)`

This helper makes the fixed `<gel name>.annotated.png` destination beside the
gel's files. It does not use a client-supplied path.

#### `create_app(main_folder)`

This function checks the input folder, creates the Flask app, and registers the web routes. Tests call it with sample or temporary folders, and the command-line program calls it with the user's folder.

#### `load_copy_annotation(main_folder, target, source_id, settings)`

This helper checks that the source gel is annotated and belongs to the target
project, then reads its notes for the copy form.

#### `gel_list()`

This route displays visible gels and supports search plus project, date,
experiment type, minicircle, label, and tag filters. Hidden gels stay out
unless "Show hidden gels" is checked.

#### `add_tag_to_selected()`

This route validates selected gel IDs and adds one normalized tag to each
notes file, preserving the other saved values.

#### `hide_selected_gels()` and `unhide_selected_gels()`

These routes set or remove the hidden mark on selected gel notes while leaving
all other saved note values alone.

#### `toggle_gel_visibility(gel_id)`

This route hides or unhides one gel from its page using the same single-key
notes update as the bulk actions.

#### `copy_annotation(gel_id)`

This route validates the selected source gel and reloads the target page with
its values in the form. It does not write notes.

#### `save_project_defaults(gel_id)`

This route stores the form's gel-level values and first-lane values in the
project settings JSON without saving the gel's notes.

#### `save_gel_type_preset(gel_id)`

This route validates the current non-empty gel fields and saves them under the
selected gel type in `gel_type_presets`. It changes project settings only; it
does not save the gel's notes or touch its images.

#### `project_settings(project)`

This route shows the settings templates for a project that has no
`gel_settings.json`. When one is selected, it copies the checked JSON template
into that project's folder.

#### `export_annotations()`

This route makes a downloadable CSV with one row per lane and repeats the
gel-level context and original filenames. Hidden gels are always omitted. It
does not modify any image file.

#### `export_report()`

This route creates a self-contained HTML report for selected gels, or for the
current list filters when no gels are selected. It always leaves hidden gels
out and downloads the report instead of writing an HTML file.

#### `download_import_template()`

This route sends a ZIP containing the export-shaped CSV and project-specific
`allowed_values.txt`. It includes visible unannotated gels and scans without
creating TIFF preview copies.

#### `preview_import_annotations()`

This route reads the uploaded CSV and renders a preview. It keeps the plan in
memory and does not save notes or images.

#### `apply_import_annotations()`

This route applies a confirmed preview to per-gel JSON notes only. It reloads
the current annotations, checks that the matched gels are still the same, and
adds `needs-review` to each changed gel.

#### `add_project_option(project)`

This route adds a dropdown or band-name option to the project's JSON settings.
It checks the requested choice against the settings schema before writing it.
For a new experiment type it also copies the currently selected type's lane
and band configuration.

#### `unrecognized_files()`

This route scans the same main folder and displays filenames that do not match
the recognized image-export pattern. It also marks filenames with a numbered
suffix before the extension as likely Finder or browser copies.

#### `is_duplicate_copy(filename)`

This helper recognizes a space followed by a number in parentheses at the end
of a filename or just before its extension, including multi-part extensions.

#### `gel_image(gel_id)`

This route serves a registered JPEG or PNG preview, or a cached JPEG preview
made from a regular TIFF. It returns a not-found response when the gel has no
preview.

#### `gel_annotated_image(gel_id)`

This route serves an annotated PNG only when the scanner associates it with
that gel. It does not accept a filesystem path from the browser.

#### `make_annotated_image(gel_id)`

This route saves the current annotation and asks Pillow to create the labeled
copy from the registered preview. Its footer includes the original scanner
filename. It reports invalid source images or
lane-position values instead of changing the original.

#### `upload_annotated_image(gel_id)`

This route accepts only an image upload in PNG or JPEG format and saves its
converted copy to the app-owned annotated filename. It never uses the uploaded
filename as a path.

#### `gel_detail(gel_id)`

This route shows automatic scan information, gel-level fields, project tags,
and the configured lane table. When submitted, it validates and saves the
annotation data in the existing JSON notes file.

#### `main()`

This function reads the main gel folder path from the command line and starts Flask locally. It is the function run by `python app.py "/path/to/gel-folder"`.

### `gel_report.py`

This module builds the standalone report. It embeds only app-owned annotated
PNG copies, refreshes them from saved annotations when they are missing or
stale, scales embedded images to 1600 pixels wide, and provides A4 print CSS.

#### `escape_report_value(value)` and `has_report_value(value)`

These helpers escape text before it becomes HTML and identify values that are
empty, so report content is safe and blank fields can be left out.

#### `select_report_gels(gels, selected_ids, filters)`

This function returns checked gels or applies the current list filters when
none are checked. It always excludes hidden gels and keeps the selected sort
order.

#### `report_source_image(gel)`

This helper finds the existing preview or a regular TIFF source without making
a cached preview image.

#### `ensure_annotated_image(gel)`

This helper creates the gel's `.annotated.png` only when the gel is annotated
and its saved copy is absent or older than its notes or source image.

#### `embed_annotated_image(gel)`

This function reads only the annotated PNG, scales it down in memory if needed,
and returns a base64 data URI for the standalone HTML.

#### `report_table(headers, rows)`

This helper renders a table with all headings and cell values HTML-escaped.

#### `report_gel_section(gel, settings, image_uri)`

This function writes one printable section with its annotated picture, saved
gel details, filled lane fields, bands, notebook page, conclusion, and next step.

#### `build_report_html(gels, settings_by_project)`

This function assembles the report header, annotated-gel summary table,
one-page-per-gel sections, and the final list of unannotated gels.

## Web page templates

### `templates/index.html`

This template displays preview, display name, original filename, project,
date, time, channel, experiment type, tags, and annotation status. It also provides search,
filters, multi-gel tag checkboxes, project setup links, and the CSV export
action, the report download button, an import-template ZIP link, and a CSV
upload form. It can show hidden gels in grey and provides bulk hide and unhide
buttons.

### `templates/import_preview.html`

This template displays matched gels and changed-field counts, unmatched rows,
values outside configured choices, and conflicting gel-level values. Its
Apply import button submits the in-memory preview plan for confirmation.

### `templates/gel.html`

This template shows the original filename under the display name, plus the
date, time, experiment type, and channel under the display name. It shows the
original preview and files beside the structured annotation form and any
existing annotated copy. It renders configured gel fields, project tag
buttons, visibility controls, and one settings-driven row per lane. Its three
numbered sections are Gel, Lanes, and Picture. Save is available beside Name
without stretching the Name field across the row, and in a fixed bottom bar.
The Picture section has an explicit Add band mode,
a crosshair and mouse guide, a percentage-positioned overlay, and a table for
settings-based names and lane checkboxes. A user can drag lines, highlight a
line from its table row, or remove a band; clicking the picture outside Add
band mode does nothing. The fixed bar shows unsaved and saved states and the
browser confirms before leaving with unsaved edits. The fixed bar also shows
the first/last lane position controls next to Make annotated image, with an
adjustment hint.

### `templates/project.html`

This template lets a user choose a starter settings JSON for a project that
does not yet have its own settings file. It confirms when project settings are
already installed and provides controls for editing band-name lists.

### `templates/_fields.html`

This template macro renders text, number, textarea, dropdown, and checkbox-list
controls from settings field definitions. Dropdowns contain Other and Add new
option choices; the extra text box is hidden until Other is selected.
Checkboxes show imported custom values in a separate Other-values input so they
remain visible when the gel is edited later.

### `static/annotations.js`

This small JavaScript file shows "other" text boxes, adds project tags to the
tag box, saves added settings choices, fills lane values, and applies gel-type
presets without replacing non-empty fields. It also runs Add band mode, keeps
draggable overlay positions in percentages, updates the lane table, and tracks
unsaved edits. The script URL has a version query so browsers request its
current copy. The comments explain each browser action in simple terms.

#### `addTag(button)`

This function adds a clicked project tag button to the gel's Tags box if it is
not already there.

#### `updateOtherInput(select)`

This function shows the extra text box only while the matching dropdown's
"other" item is selected. It keeps unused custom-value boxes out of the way.

#### `addOption(select)`

This function asks for a new option and saves it to project settings. It adds
the choice to all matching dropdowns without reloading the gel.

#### `changeDropdown(select)`

This function opens the add-option prompt or shows the Other text box when a
dropdown's special choice is selected.

#### `fillSeries()`

This function fills one chosen field in the checked lane rows from a
comma-separated list. One value fills every selected row; otherwise there
must be one value for each selected row.

#### `fillAllLanes(control)`

This function copies the value chosen in the All lanes row to the matching
field in every lane.

#### `startBandPlacement()` and `cancelBandPlacement()`

These functions turn the explicit band-placement mode on and off. Escape and
Cancel both leave the mode without adding a band. The Add band button stays
available for unmapped or empty experiment types and uses all project band
names as its fallback.

#### `renderBands()` and `handlePicturePointerMove(event)`

These functions draw the saved band lines and table rows and keep line
positions aligned with the picture as it is resized or dragged.

#### `initializeAnnotationPage()`

This function connects the form controls, band editor, save status, and
unsaved-navigation warning when the gel page opens.

### `templates/unrecognized.html`

This template lists the names of files that were not recognized by the
filename parser and shows the duplicate-copy hint when a name has a numbered
suffix. It also provides a link back to the gel list.

## Test files and functions

### `tests/test_filename_parser.py`

This file checks the filename parser using pytest. It covers channel names, underscores, an SCN file without a channel, and a filename that does not match.

#### `test_parse_filename_with_channel()`

This test checks that the parser returns all five requested values for a JPEG with a channel. It would fail if any field were missing or had the wrong value.

#### `test_parse_filename_with_underscores()`

This test checks that underscores work between the account, date, time, and channel. It also checks that the raw16 TIFF ending is kept whole.

#### `test_parse_scn_filename_without_channel()`

This test checks that an SCN file parses without a channel. It verifies that the channel value is an empty string.

#### `test_parse_unrecognized_filename()`

This test checks that an unrelated text filename returns `None`. This lets the scanner list unexpected files rather than crash.

#### `test_parse_scanner_channel_names()`

This test checks scanner names with parentheses, direct channel suffixes, and
one or several underscores inside channel names. It verifies the displayed
channel uses normal spaces, split Unicode accents are normalized, and
registered-mark text is cleaned.

#### `test_parse_raw16_and_scn_scanner_files()`

This test checks that raw16 TIFF and SCN exports still parse without a channel.
Both endings must remain attached to their gel.

#### `test_parse_png_scanner_files()`

This test checks that ordinary PNG, raw16 PNG, and app-generated annotated PNG
endings are parsed as three distinct file types.

### `tests/test_gel_scanner.py`

This file checks scanning and grouping with temporary placeholder files, and
checks that the included sample projects have usable pictures and a complete
annotation. It verifies recognized groups, previews, notes, and unrecognized
filenames.

#### `test_scan_groups_files_by_project_and_gel()`

This test creates placeholder filenames in a temporary project and checks
that the expected channel, JPEG preview, grouped files, and unrecognized
filename are returned.

#### `test_scan_handles_missing_preview_and_saved_notes()`

This test creates a temporary gel without a JPEG and checks that its existing
JSON notes file is detected.

#### `test_scan_normalizes_split_unicode_filename()`

This test checks that a decomposed scanner filename and an unrecognized
filename are displayed in NFC, while the gel record retains the actual source
path for serving the image.

#### `test_sample_data_has_a_complete_picture_demo()`

This test checks that both sample projects have settings and that each sample
gel has a valid JPEG. It also loads the complete annotated example and checks
its lanes, bands, tag, and generated annotated PNG.

#### `test_scan_rejects_missing_folder(tmp_path)`

This test checks that scanning a nonexistent main folder raises a clear `FileNotFoundError`. The pytest temporary path keeps the test independent from real lab folders.

#### `test_scan_groups_annotated_png_with_its_gel(tmp_path)`

This test places an annotated PNG next to the original scanner file and checks
that both appear under one gel record. It also checks that the JPEG remains
the original preview.

#### `test_scan_uses_png_preview_and_excludes_other_png_types()`

This test checks that a regular PNG is selected as the preview, while raw16
PNG data is not used as a preview and the annotated copy stays separate.

#### `test_scan_makes_cached_preview_from_normal_tiff(tmp_path)`

This test checks that a regular TIFF gets a small cached JPEG preview, that a
raw16 TIFF is not used, and that the original TIFF bytes remain unchanged.

### `tests/test_app.py`

This file checks Flask pages, settings selection, annotation saving, filtering,
and CSV export. It uses sample data or a temporary folder and verifies that
saving annotations leaves original image bytes unchanged.

#### `make_test_client()`

This helper creates the Flask app with the included sample folder and returns a client that can request pages without starting a real server. The page tests reuse it to stay short.

#### `write_test_jpeg(image_path)`

This helper creates a small valid JPEG for image-copy tests. The tests compare
its original bytes after annotation generation and upload.

#### `test_image_route_serves_split_unicode_filename()`

This test requests a gel whose JPEG filename contains a decomposed accent and
checks that the image is served from its original filesystem path.

#### `test_image_route_serves_png_preview()`

This test requests a gel with a regular PNG scanner file and checks that the
preview route serves it as a PNG.

#### `test_top_save_stays_next_to_name()`

This test checks that the Name field and its Save button remain in the same
row without a flex rule stretching the field.

#### `test_legacy_notes_remain_visible(tmp_path)`

This test loads a pre-structured notes file after installing project settings.
It checks that the prior title appears in Details and the free-text notes
remain visible on the gel page.

#### `test_gel_list_shows_gels_and_default_sort()`

This test checks that the list page loads, puts the newest sample gel first, and displays channel and missing-preview information. It covers the default list behavior.

#### `test_gel_list_filters_and_sorts_by_project()`

This test requests only Project B and selects project sorting. It checks that the other project's gel does not appear in the filtered result.

#### `test_bulk_tags_filters_search_and_export(tmp_path)`

This test tags multiple gels, checks that their other notes stay unchanged, and
verifies tag filtering, search, and CSV export.

#### `test_copy_annotation_stays_unsaved_until_save(tmp_path)`

This test copies an annotated gel into the form and checks that the target
notes remain untouched until Save is clicked.

#### `test_save_and_apply_project_defaults(tmp_path)`

This test saves project defaults from a gel form and checks that a new gel is
pre-filled without creating its notes file.

#### `test_unrecognized_files_page()`

This test checks that the page lists unrecognized files and adds the duplicate
hint only to numbered-copy suffixes, including a multi-part extension.

#### `test_preview_route()`

This test checks that an existing registered preview can be served and a gel with no JPEG returns not found. It prevents the app from inventing a preview for a missing image.

#### `test_tiff_preview_route(tmp_path)`

This test requests a gel that only has a normal TIFF and verifies the cached
JPEG is served without changing the source TIFF.

#### `test_gel_page_saves_annotation_and_exports_csv(tmp_path)`

This test installs project settings, saves gel and lane values, and checks the
display name, search/filter routes, and CSV export. It also generates and
uploads annotated copies, then compares original image bytes before and after.

#### `test_band_marks_save_export_and_render_in_margin(tmp_path)`

This test saves multiple bands, checks the per-lane CSV column and the
settings-based name list, then verifies that generated ticks stay in the
right-side margin and the source JPEG remains byte-for-byte unchanged.

### `tests/test_gel_report.py`

#### `test_report_embeds_annotated_images_and_refreshes_notes(tmp_path)`

This test checks that a TIFF-only annotated gel produces an embedded,
at-most-1600-pixel annotated picture, that changed notes refresh it, and that
the TIFF and preview-cache directory remain unchanged.

#### `test_report_route_respects_selection_and_hidden_gels(tmp_path)`

This test selects an annotated and hidden gel, then checks that the download
contains only the visible selected gel.

#### `test_report_route_uses_filters_without_selected_gels(tmp_path)`

This test checks that the report uses current list filters when no gel rows are
selected.

### `tests/test_gel_settings.py`

This file checks project settings templates and the annotation helpers that
keep old notes readable. It also checks display names and lane-based exports.

#### `test_copy_project_settings_template(tmp_path)`

This test copies the S1 template into a temporary project and reloads it. It
confirms that settings are valid JSON with their expected experiment choices.

#### `test_load_annotation_preserves_legacy_title(tmp_path)`

This test reads an older notes file that only has the original title and free
notes. It checks that both remain available and configured lane rows are
created.

#### `test_hidden_gels_are_excluded_and_can_be_shown(tmp_path)`

This test hides and unhides gels from both pages, checks that hidden gels stay
out of default searches and exports, and verifies that the other notes remain
unchanged.

#### `test_project_field_defaults(tmp_path)`

This test loads gel and lane defaults from project settings and checks that
they fill an unannotated gel.

#### `test_removed_lane_fields_stay_loaded_but_are_not_exported(tmp_path)`

This test confirms older lane values still load while removed S1 fields do not
become CSV columns. It also checks that the new Minicircle label field is in
the S1 lane templates and exports blank for older annotations.

#### `test_make_display_name_and_csv_rows()`

This test checks the display name assembled from scan and annotation values.
It also verifies that a lane export row contains original filenames.

#### `test_add_dropdown_option_and_band_name(tmp_path)`

This test adds one dropdown choice and one band name to a project's settings
file. It reloads the file and confirms both additions were saved.

#### `test_band_name_templates_are_validated(tmp_path)`

This test checks that experiment-to-band-list mappings cannot refer to an
unknown band-name list.

### `tests/test_gel_image.py`

This file checks the compact text labels used in annotated image copies. It
covers both sample-specific details and role-only control labels.

#### `test_make_sample_lane_label()`

This test checks that sample labels include minicircle, enzyme, dilution, and
time in the expected order.

#### `test_make_control_lane_label()`

This test checks that a control label uses its lane role rather than sample
details.

#### `test_make_fluorescein_lane_label()`

This test checks that fluorescein-labeled samples show "(F)" after the
minicircle name.

#### `test_annotated_image_footer_includes_original_filename(tmp_path)`

This test checks that the generated image footer contains both the display
name and original scanner filename.

#### `test_annotated_image_accepts_png_preview(tmp_path)`

This test makes an annotated copy from a PNG preview and checks that the
output is a PNG image.

#### `test_annotated_image_scales_label_font_and_top_strip(tmp_path)`

This test checks the minimum and width-based label font sizes and verifies
that the top strip can contain the longest rotated label.

#### `test_annotated_image_draws_band_tick_in_right_margin(tmp_path)`

This test confirms that a band tick appears in the white margin and that the
same image row inside the gel remains unchanged.

### `settings_templates/s1_minicircle.json`

This ready-to-copy file provides the S1 minicircle experiment types, gel and
lane field definitions, dropdown choices, lane-template mapping, defaults,
and band-name lists. It places Minicircle label after Minicircle in each
matching experiment template, but not in the library PCR check template. It
maps S1 experiments to denaturing band names and library PCR checks to native
library band names.

### `settings_templates/generic.json`

This smaller ready-to-copy file gives other projects a simple starting set of
gel and lane fields. It uses the same JSON layout so a lab can extend its
choices by editing the file. Its sample band-name lists are empty and its
experiment map is ready to be filled with added names.

### `tests/test_gel_notes.py`

This file checks JSON notes independently from the browser pages. It tests empty defaults, save-and-load behavior, result validation, safe paths, and symlink protection.

#### `example_notes()`

This helper returns one complete example of the notes fields used by the form. Other tests reuse it so they check the same saved data.

#### `test_load_missing_notes_returns_empty_fields(tmp_path)`

This test checks that opening a gel with no notes file produces empty values for every form field. It ensures a new gel can be edited immediately.

#### `test_save_and_load_notes(tmp_path)`

This test saves an example set of notes to a temporary JSON file and loads it again. It checks both the returned values and the JSON stored on disk.

#### `test_save_notes_rejects_symlink(tmp_path)`

This test points a notes filename at a protected image file using a symlink and attempts to save. It checks that saving is refused and the image contents stay unchanged.

#### `test_save_notes_rejects_invalid_result_and_path(tmp_path)`

This test checks that unsupported result text and a non-JSON destination are rejected. These checks keep the saved data within the agreed form and file type.

## Sample data files

The generated sample JPEGs are synthetic illustrations, labeled "NOT LAB
DATA", with grey rectangular lanes and bands. They are safe to use for trying
the app and do not contain real lab results. Run `python make_sample_data.py`
to recreate the pictures, project settings, complete example annotation, and
app-generated annotated image.

### `sample_data/Project A/gel_settings.json`

This copy of the S1 template lets the first demo project open directly in the
gel form.

### `sample_data/Project A/AFEK 2026-12-23 15h29m01s(Fluorescein).jpg`

This generated synthetic picture belongs to the fully annotated example gel.

### `sample_data/Project A/AFEK 2026-12-23 15h29m01s.json`

This notes file fills the gel fields and all ten lane rows. It includes a
display name, two bands, and the `demo` tag.

### `sample_data/Project A/AFEK 2026-12-23 15h29m01s.annotated.png`

This picture is generated from the synthetic JPEG and shows the lane labels
and band names.

### `sample_data/Project A/AFEK_2026-12-22_14h00m58sFluorescein.jpg`

This second synthetic JPEG demonstrates another scanner naming style.

### `sample_data/Project B/gel_settings.json`

This copy of the generic template lets the second sample project open in the
gel form without a setup redirect.

### `sample_data/Project B/LAB_2026-12-24_09h10m11s.jpg`

This generated synthetic picture accompanies the sample SCN and empty notes
file.

## Exact macOS commands

From the repository folder, run these commands in Terminal:

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m pytest
python app.py "/path/to/your/real/gel-folder"
```
