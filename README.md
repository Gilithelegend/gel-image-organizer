# Gel Image Organizer

## Project proposal

Gel Image Organizer is a small web app that helps organize gel images exported
from a Bio-Rad imager. It reads image files from a folder on your computer,
groups files from the same gel, and displays the gels in a web page. You can
filter the list by project, sort it by date, open a gel to see its files, and
write notes about the experiment.

The app is intended to run locally on your Mac. It will not upload or alter
image files. Notes will be saved as JSON files alongside the images.

## Input

Give the app one main folder. Each folder directly inside it is a project, and
the folder's name is used as the project name. The project folders contain
Bio-Rad export files. A file name has an account, date, time, and optionally a
channel in parentheses. Spaces and underscores can separate the parts. The
account can be any word.

For example, these files all belong to one gel:

```text
AFEK 2026-12-23 15h29m01s(Fluorescein).jpg
AFEK 2026-12-23 15h29m01s(Fluorescein).tif
AFEK 2026-12-23 15h29m01s(Fluorescein).raw16.tif
AFEK 2026-12-23 15h29m01s.scn
```

The gel is identified by its account, date, and time. The optional channel is
used to describe an image file, and the `.scn` file has no channel.

Example folder layout:

```text
gel-images/
├── Project A/
│   ├── AFEK 2026-12-23 15h29m01s(Fluorescein).jpg
│   ├── AFEK 2026-12-23 15h29m01s(Fluorescein).tif
│   └── AFEK 2026-12-23 15h29m01s.scn
└── Project B/
    └── ...
```

Files that do not match the expected naming pattern will be listed separately
as unrecognized files instead of stopping the app.

## Output

The list page will show one row for each gel, with a small JPEG preview when
available, project, date, time, channel, and whether notes exist. It will
support filtering by project and sorting by date, newest first by default.
When a gel has no JPEG, the page will say "no preview".

Opening a gel will show its JPEG preview on the left and a notes form on the
right, as well as the names of its other files. The form will include gel type,
gel percentage, buffer, stain or dye, lanes (one line per lane, including the
ladder), expected band size, result, brightness or crop changes, and free
notes. The notes will be saved in a JSON file named after the gel in its
project folder, for example:

```text
Project A/AFEK 2026-12-23 15h29m01s.json
```

When the gel is opened again, the saved notes will fill in the form.

## Download and setup on macOS

In Terminal, download the repository and enter its folder:

```sh
git clone https://github.com/Gilithelegend/gel-image-organizer.git
cd gel-image-organizer
```

Create and activate a virtual environment, then install the dependencies:

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

## Run the tests

With the virtual environment active, run:

```sh
pytest
```

## Run the project

Start the app and give it the path to your main gel folder:

```sh
python app.py "/path/to/gel-images"
```

Then open the local address printed by the app in your web browser. The
repository will include small sample files in `sample_data/` for trying the app
without using real lab data.

## Safety and scope

The app will only create or update its JSON notes files inside project
folders. It will not rename, move, edit, or delete image files. This version
will not include image drawing, automatic band detection, user accounts, a
database, or online hosting.

Written as part of the course: [Programming in Python using AI](https://github.com/code-maven/wis-python-course-2026-10).
