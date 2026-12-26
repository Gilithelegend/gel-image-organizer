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

### The gel list (main page)

- One row per gel: preview picture, name, original file name, project,
date, time, imaging channel, experiment type, tags, and whether it is
annotated.
- Click a gel's name to open it.
- **Search** by name, minicircle, notes or tag.
- **Filter** by project, date, experiment type, minicircle, label or tag.
- **Tag several gels at once:** tick them, type a tag, click "Add tag".
- **Hide gels** you don't want in the list. Tick "Show hidden gels" to
see them again. Hiding never deletes anything.
### The gel page

The page has three parts.

**1. Gel**
- Name: what you type is shown as the gel's name. If you leave it empty,
  the app builds a name from the date, experiment type and time.
- Experiment type, gel and run conditions, stain, number of lanes,
  loading dye, ladder, quality flags, notebook page, conclusion and
  next step.
- Picking a gel type fills in your usual values for it (a preset).
- "Copy annotation from this gel" starts from a gel you already filled in.
- Tags: type them with or without `#`.

**2. Lanes**
- One row per lane. The fields depend on the experiment type, for
  example minicircle, label, enzyme, dilution and time.
- "All lanes" row: set a value for every lane at once.
- "Fill series": tick some lanes and fill them with a list of values,
  such as time points.

**3. Picture**
- "Add band": click it, then click on the picture at the height of a
  band. Pick the band's name and tick the lanes that have it. Drag the
  line to move it.
- "Make annotated image": makes a copy of the gel with lane labels on
  top and band names at the side. If the labels don't line up, change
  the first and last lane positions and make it again.
- You can also upload your own annotated picture.

Every dropdown ends with "Other..." (a one-off value) and "Add new
option..." (adds a choice to the list for good). Nothing is saved until
you click **Save**.

### Getting your data out

- **Export all annotations:** a CSV table with one row per lane. Opens
in Excel.
- **Export report:** one HTML file with each annotated gel's picture and
details. It opens without the app, and "Print > Save as PDF" turns it
into a PDF. Gels you haven't annotated are listed at the end.
- **Import annotations:** download the template, fill it in (yourself or
with an AI), upload it, check the preview, then apply. Imported gels
get the tag `needs-review`.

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
