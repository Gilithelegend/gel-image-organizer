# Gel Image Organizer

## Why I built this

During my lab rotation I ran many gels. The imager saves each scan under a
name that holds only the date, the time and the dye, for example
`AFEK 2026-12-23 15h29m01s(Fluorescein).jpg`. Nothing in the name says
which experiment the gel belongs to, what was loaded in each lane, or
whether the gel worked. By the end of the rotation I had lost track of
which gel was which.

At the end of a rotation the project is handed to the next person, and
they need to understand every gel without asking me. Gel Image Organizer
is my answer to that. It reads the scanner file names, groups the files of
each scan into one gel, and lets me record what each gel and each lane is.
The annotations are saved next to the images, so the whole folder can be
handed over and understood by someone who was not there.

Gel Image Organizer is a small web app that runs locally on your Mac. It groups
Bio-Rad gel export files, shows them in a browsable list, and lets you save
experiment notes beside the source files.

## Quick start

These four commands install the app, run its tests, and start the included
demo. Python 3.10 or newer is required.

```sh
git clone https://github.com/Gilithelegend/gel-image-organizer.git && cd gel-image-organizer
python3 -m venv .venv && source .venv/bin/activate && python -m pip install -r requirements.txt
python -m pytest
python app.py sample_data
```

The gel list below includes synthetic preview pictures and one fully
annotated example:

![Sample gel list with synthetic picture previews and an annotated gel](docs/demo.png)

## Input files

Give the app one main folder. Each subfolder directly inside it is a project;
the folder name is shown as the project name. Put the Bio-Rad export files
directly inside each project folder.

Names have an account word, date (`YYYY-MM-DD`), time (`HHhMMmSSs`), an
optional channel with or without parentheses, and a supported ending. Spaces
and underscores can separate the account, date, and time. Underscores inside
channel names become spaces, including repeated underscores. The account can
be any word. Supported endings are `.jpg`, `.png`, `.tif`, `.raw16.tif`,
`.raw16.png`, and `.scn`; the SCN file has no channel. Regular JPEG or PNG
files can be used as previews; raw16 exports are grouped with their gel but
are not previews. Registered-mark symbols in channel names are removed for
display, so `SYBR® Gold` appears as `SYBR Gold`. Filenames are normalized to
Unicode NFC when parsed and shown. Files with the same project, account, date,
and time are grouped as one gel.

These example files belong to one gel:

```text
AFEK 2026-12-23 15h29m01s(Fluorescein).jpg
AFEK 2026-12-23 15h29m01s(Fluorescein).tif
AFEK 2026-12-23 15h29m01s(Fluorescein).raw16.tif
AFEK 2026-12-23 15h29m01s.scn
AFEK_2026-12-22_14h00m58sFluorescein.jpg
AFEK_2026-11-23_16h21m57sEthidium_Bromide.jpg
AFEK_2026-11-24_16h36m35sSYBR___Gold.jpg
```

Example folder layout:

```text
gel-images/
├── Project A/
│   ├── AFEK 2026-12-23 15h29m01s(Fluorescein).jpg
│   ├── AFEK 2026-12-23 15h29m01s(Fluorescein).tif
│   ├── AFEK 2026-12-23 15h29m01s(Fluorescein).raw16.tif
│   └── AFEK 2026-12-23 15h29m01s.scn
└── Project B/
    └── ...
```

Files that do not match the export naming pattern are listed on a separate
unrecognized-files page. Files ending in a numbered copy suffix, such as
`scan (1).jpg`, are marked as likely Finder or browser copies.
Notes JSON files are not listed as unrecognized.

## What the app shows

The main page shows preview, display name, original file, project, date, time,
channel, experiment type, tags, and annotation status. The display name links
to the gel page. A saved Name is shown exactly as entered; if Name is empty,
the automatic date/experiment/time name is shown instead. The project is
plain text. Search display names, minicircle names, saved notes, and tags.
Filter by project, date, experiment type, minicircle, label, and tag.
Click a tag to show gels with that tag. By default, hidden gels are excluded
from the list, filter choices, search results, and CSV export. Check "Show
hidden gels" to include them in the list and filtering, displayed in grey with
a hidden mark; CSV export still omits them.

Open a gel to see the date, time, experiment type, imaging channel, and
original filename under the display name. The first field in Part 1 is Name.
It is saved in the existing `details` field so previously entered Details and
legacy titles still appear there. The gel-level fields describe experiment
type, gel and run conditions, stain,
lane count, loading dye, ladder, quality flags, post-run work, notebook page,
conclusion, next step, and lane-label positions. A lane table provides a row
for every lane and shows the fields selected by the experiment type, including
sample identity, enzyme, dilution, and time. S1 minicircle lanes also include
a Minicircle label choice; fluorescein-labeled lanes get "(F)" after the
minicircle name in annotated-image labels. Older annotations load with this
new field blank. The S1 minicircle template does not include Prep batch, S1
stock, Replicate, Exclude from analysis, or Exclusion reason; values saved in
older notes remain loadable but are not included in CSV exports. The Tags box
accepts space- or comma-separated words, with or without `#`; saved tags are
lowercase and omit `#`. Click a project tag button to add it. The list also
lets you add one tag to several selected gels without changing their other
notes. "Hide this gel" or the bulk hide button stores only `hidden: true` in
the gel's notes JSON; unhiding removes that mark without changing the other
notes.

Export all annotations from the list page to a CSV with one row per lane, the
original filenames, tags, band names assigned to that lane, and the configured
lane fields for each experiment.
This includes the Minicircle label column, which is blank when an older note
does not have a saved label. Older notes that contain linked scans still load,
but the linked-scan data is ignored.

"Export report" downloads one self-contained HTML file. It includes selected
gels, or all gels shown by the current filters when none are selected, and
always leaves hidden gels out. The report embeds only annotated pictures,
refreshing a missing or outdated app-owned copy from saved notes; unannotated
gels are listed at the end without a picture. The report includes a linked
summary and a print-ready section per annotated gel, with A4 page styling.
Pictures are scaled to at most 1600 pixels wide, so the file opens offline and
can be printed to PDF without relying on the app or internet.

To edit annotations in a spreadsheet, download the import template ZIP. It
contains the export-shaped CSV for every visible gel, including gels without
saved annotations, and `allowed_values.txt` with each project's fields and
choices. Upload the edited CSV with "Import annotations" to preview the
changes before saving. Rows are matched by project and original filenames;
scanner date, time, channel, and display name columns are ignored. The preview
shows unmatched rows, custom values, and gel-level conflicts. Unlisted
dropdown values remain available as Other; lane count must use a configured
choice. Conflicting gel-level fields are skipped. Only non-empty CSV cells are
imported. By default they fill empty fields; check "Also overwrite existing
values" to replace existing values. Imported bands are ignored, and each gel
whose annotation changes gets the `needs-review` tag. Applying the import
writes only per-gel JSON notes, not image files.

On the gel page, use the "All lanes" row to set a field in every lane, or
select lane rows and fill a field with one value or comma-separated values.
Select another annotated gel and click "Copy annotation from this gel" to
prefill the form; this does not save until you click Save. "Save these gel
values as project defaults" stores the current gel fields and the first lane's
values in the project settings, then pre-fills new gels. The gel page is
organized into Gel, Lanes, and Picture sections. First/last lane positions
are shown beside "Make annotated image" in the fixed save bar, with a hint for
adjusting them. Dropdowns end with "Other..." and "Add new option..."; the
extra text box appears only for Other. The S1 template places
Minicircle label just after Minicircle for experiments that show Minicircle.
Its choices are `unlabeled` and `fluorescein-labeled`.

If a gel has no JPEG or regular PNG preview but has a regular `.tif`, Pillow
creates a small JPEG preview in the hidden
`.gel-image-organizer-preview-cache` folder. This cached copy is refreshed
when its TIF has a newer modification time. The original TIF is only read and
is never modified; `.raw16.tif` is not used as a preview.

The "Make annotated image" button uses Pillow to create a new PNG beside the
gel files. It adds a white strip above a copy of the preview, places rotated
lane labels using the first/last lane percentages, and writes the display name
and original filename in small text at the bottom. Lane-label font size scales
with image width, and the top strip expands to fit the longest label. The
original JPEG, PNG, or TIF is only read and is never modified. To mark a band,
click "Add band". This works even when the experiment type has no band-name
mapping, or when no experiment type is selected; in those cases the dropdown
offers all band names in the project. Only a gel without a picture disables
the button. A crosshair and guide line help place a band with one click;
Escape or Cancel leaves placement mode. A plain click does nothing.
The table beside the picture has a settings-based name dropdown and a checkbox
for every lane; new bands start with every lane checked, and All/None buttons
change the lane selection. Drag a line to move it. Selecting a table row or
line highlights both. Bands are saved with the rest of the form. A Save button
is next to Name and a fixed bar at the bottom also provides Save and Make
annotated image. The bar shows unsaved changes and confirms before leaving
with edits; after a save it briefly shows Saved. The generated copy shows band
ticks and names in a white margin to the right of the gel; it does not draw a
line over the source image. You can upload your own PNG or JPG to replace that
app-owned `<gel name>.annotated.png` copy. The list scanner recognizes the
generated copy as belonging to its gel. The Name field does not stretch
across the page, so its Save button stays directly beside it.

## Project settings

Each project folder can have one `gel_settings.json` file. On the project
settings page, choose a starter file from `settings_templates/`; the app
copies it into the project. `s1_minicircle.json` contains the S1 minicircle
choices and lane-field mapping, while `generic.json` is a smaller starting
point.

Settings are ordinary JSON. The `gel_fields` and `lane_fields` lists describe
the form fields; a field's `type` controls whether it is text, a number,
dropdown, checkbox list, or text area. Add or edit an item in an `options`
array to change a dropdown choice. `lane_fields_by_experiment` lists the lane
field names shown for each experiment type. `band_names` holds the available
band names, and `band_names_by_experiment` connects each experiment type to
one of those lists. The S1 template's denaturing names are `stuck in well`,
`DS MC`, `SS MC`, `SS linear, full length`, `short fragment`, and `smear`;
its native library PCR names are unchanged. `band_name_aliases` maps older
saved S1 labels to their current names when notes load, without rewriting the
notes JSON. `field_defaults` has `gel` and `lane` objects whose keys are field
names; project defaults are applied to gels that do not yet have an
annotation. The button on a gel page saves its gel values and first-lane
values there. Each field dropdown has "Other..." and "Add new option..." as
its last choices. Selecting Other reveals a text box for an unlisted value.
When a project settings file is missing newer template keys, the app fills
only those missing keys from the template recorded in `_template_source`, or
from the S1 template when the source is unknown. Existing project choices are
preserved. Adding an experiment type copies the selected type's lane fields
and band-name setup.

`gel_type_presets` maps each gel type to values for other gel-level fields.
The S1 template starts with a denaturing preset of 10% acrylamide, a 1-hour
pre-run, and 450 V; native has no preset. Changing gel type fills only fields
that are blank. Use "Save these values as the preset for this gel type" to
store the current non-empty gel values in this project's settings.

Notes remain in one JSON file per gel in its project folder, for example:

```text
Project A/AFEK 2026-12-23 15h29m01s.json
```

Existing notes JSON files are still loaded. An older title or a value already
saved in Details is shown in the Name box and as the exact display name.

## Safety and scope

The app only creates or updates its per-gel JSON notes, per-project JSON
settings, cached TIFF preview copies, and its own `.annotated.png` copies; CSV
and HTML exports are sent as downloads. Report generation embeds only
annotated pictures and does not create preview-cache files. It never renames,
moves, edits, or deletes original image files, and it does not follow symlinked
project folders or image files. The app runs
locally and does not upload lab data. Band quantification, automatic band
detection, user accounts, a database, and online hosting are not included.

The `sample_data/` folder contains clearly labeled synthetic gel pictures,
project settings, and a complete example annotation. The pictures are drawn
from grey rectangles and contain no real lab data. Run
`python make_sample_data.py` to regenerate the demo assets.

## Install on macOS

In Terminal, download the repository and enter its folder:

```sh
git clone https://github.com/Gilithelegend/gel-image-organizer.git
cd gel-image-organizer
```

Python 3.10 or newer is required. Create a virtual environment and install the
app and test dependencies, including Pillow for the annotated image copies:

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

## Run the tests

With the virtual environment active, run:

```sh
python -m pytest
```

## Start the app

Pass the path to your main gel folder as the command's argument:

```sh
python app.py "/path/to/your/gel-images"
```

Open the local address printed in Terminal in your web browser. For a demo
using the included sample folders, run:

```sh
python app.py sample_data
```

Written as part of the course: [Programming in Python using AI](https://github.com/code-maven/wis-python-course-2026-10).
