# Gel Image Organizer

Gel Image Organizer is a small web app that runs locally on your Mac. It groups
Bio-Rad gel export files, shows them in a browsable list, and lets you save
experiment notes beside the source files.

## Input files

Give the app one main folder. Each subfolder directly inside it is a project;
the folder name is shown as the project name. Put the Bio-Rad export files
directly inside each project folder.

Names have an account word, date (`YYYY-MM-DD`), time (`HHhMMmSSs`), an
optional channel in parentheses, and a supported ending. Spaces and
underscores can separate the account, date, and time. The account can be any
word. Supported endings are `.jpg`, `.tif`, `.raw16.tif`, and `.scn`; the SCN
file has no channel. Files with the same project, account, date, and time are
grouped as one gel.

These example files belong to one gel:

```text
AFEK 2026-12-23 15h29m01s(Fluorescein).jpg
AFEK 2026-12-23 15h29m01s(Fluorescein).tif
AFEK 2026-12-23 15h29m01s(Fluorescein).raw16.tif
AFEK 2026-12-23 15h29m01s.scn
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
unrecognized-files page. Notes JSON files are not listed as unrecognized.

## What the app shows

The main page shows one row per gel, with a JPEG preview when present, its
title, project, date, time, channel, and whether notes have been saved. The
title links to the gel page; gels without a title link as "(no title)". The
project name is plain text. Filter by project and sort by date (newest first by
default) or project. A gel without a JPEG says "no preview".

Open a gel to see its preview on the left, its other filenames, and the notes
form on the right. The first form field is a title, such as "LacI looping,
buffer test 1". The form also includes gel type, gel percentage, buffer, stain
or dye, lanes (one line per lane, including the ladder), expected band size,
result (worked / did not work / unclear), brightness or crop changes, and free
notes. All notes, including the title, are saved in a JSON file named after the
gel in its project folder, for example:

```text
Project A/AFEK 2026-12-23 15h29m01s.json
```

Saved notes are loaded when the gel is opened again.

## Safety and scope

The app only creates or updates the per-gel JSON notes file. It never renames,
moves, edits, or deletes image files, and it does not follow symlinked project
folders or image files. The app runs locally and does not upload lab data.
Drawing on images, automatic band detection, user accounts, a database, and
online hosting are not included.

The `sample_data/` folder contains tiny fake text placeholders with realistic
filenames for tests and a quick demo; they are not real or viewable gel images.

## Install on macOS

In Terminal, download the repository and enter its folder:

```sh
git clone https://github.com/Gilithelegend/gel-image-organizer.git
cd gel-image-organizer
```

Python 3.10 or newer is required. Create a virtual environment and install the
app and test dependencies:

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
