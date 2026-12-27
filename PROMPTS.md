# Project prompt

I am a beginner in Python, git and VS Code, working on a Mac. This folder is
my new GitHub repo "gel-image-organizer". It is my final project for the
Weizmann course "Programming in Python using AI"
(https://github.com/code-maven/wis-python-course-2026-10).
I must be able to explain every line, so keep the code simple.

## WHAT THE TOOL DOES

A small local web app that organizes gel images from a Bio-Rad imager.
It reads a folder of gel files, groups them into gels, shows them sorted by
project or by date, and lets me write notes for each gel in a side panel.

## INPUT

- One main folder. Inside it, one subfolder per project. The subfolder name
  is the project name.
- Inside each project folder are Bio-Rad export files named like this:
  - `AFEK 2026-12-23 15h29m01s(Fluorescein).jpg`
  - `AFEK 2026-12-23 15h29m01s(Fluorescein).tif`
  - `AFEK 2026-12-23 15h29m01s(Fluorescein).raw16.tif`
  - `AFEK 2026-12-23 15h29m01s.scn`
- Name pattern: account, date (YYYY-MM-DD), time (HHhMMmSSs), then an
  optional channel in parentheses, then the file ending. The .scn file has
  no channel.
- The gaps between the parts may be spaces or underscores. Accept both.
- The account word is not always "AFEK". Accept any word.
- Files with the same account, date and time are ONE gel.
- Ignore files that do not match the pattern, and list them on a separate
  "unrecognized files" page instead of crashing.

## OUTPUT

1. A list page: one row per gel with a small JPEG preview, project, date,
   time, channel and whether notes exist. I can filter by project and sort by
   date (newest first by default).
2. A gel page: the JPEG on the left, a notes form on the right, and the
   names of the other files of that gel (.tif, .raw16.tif, .scn).
3. If a gel has no .jpg, show "no preview" instead of an image.

## NOTES

- Form fields: gel type, gel percentage, buffer, stain or dye, lanes (one
  line per lane, including the ladder), expected band size, result
  (worked / did not work / unclear), brightness or crop changes, free notes.
- Save the notes as one JSON file per gel, in the same project folder, named
  after the gel, for example "AFEK 2026-12-23 15h29m01s.json".
- When I open a gel again, load the JSON and fill in the form.

## SAFETY RULE

Never rename, move, change or delete any image file. The only files the tool
may create or change inside the gel folder are the .json notes files.

## TECHNICAL CHOICES

- Python with Flask for the web pages. Standard library for everything else
  unless there is a strong reason.
- pytest for tests.
- requirements.txt for dependencies, installed with pip.
- The path of the main gel folder is given when starting the app.
- A .gitignore that ignores __pycache__.
- A small "sample_data" folder with fake example files (empty or tiny files
  with realistic names, in two project folders) so the tests and a demo can
  run without my real lab data.
- Plain, simple code: small functions with clear names, a short comment
  above each function, no classes unless really needed.

## NOT IN THIS VERSION

Drawing on images, automatic band detection, user accounts, a database,
putting it online.

## HOW TO WORK WITH ME

Work in the steps below. After each step: stop, tell me in plain words what
each new file and function does, tell me the exact command to run or test
it on macOS, and wait until I write "next". Do not commit or push. I do the
git steps myself.

Step 1. Write only README.md as the project proposal, then stop. I need it
  approved by my lecturer before any code is written. The README must have:
  - what the project does
  - what input it expects and what output it gives (with the file name
    example and the folder layout)
  - how to download it, install the dependencies, run the tests and run
    the project
  - a last line saying it was written as part of the course, with the link
    to the course repo above
  Also save this whole prompt in a file called PROMPTS.md.
Step 2. A function that takes one file name and returns account, date,
  time, channel and file ending, plus pytest tests for it (including names
  with underscores, the .scn file and a name that does not match).
Step 3. A function that scans the main folder and groups files into gels
  with their project, plus tests using sample_data.
Step 4. The Flask list page with filter and sort.
Step 5. The gel page with the notes form, saving and loading the JSON.
Step 6. Update the README so it matches what was built.

## Follow-up request

Change of plan: I am short on time. Do steps 3, 4, 5 and 6 now, one after
the other, without waiting for "next".

- After each step, run the tests and fix anything that fails.
- Git: first commit only README.md and PROMPTS.md with the message
  "Project proposal". Then commit step 2, and after that commit once per
  step with a clear message. Push to GitHub at the end.
- Keep the safety rule: never rename, move, change or delete image files.
- Add this message to PROMPTS.md.
- At the end, write a file called EXPLAIN.md. For every file and every
  function, write 2 or 3 plain sentences on what it does and why it is
  needed. Finish it with the exact macOS commands to install, run the
  tests and start the app.
- When everything is done, tell me the one command that starts the app
  on my real gel folder.

## Follow-up request: gel titles

Add a "title" field to the notes of each gel.
- It is the first field in the notes form on the gel page: a short name I
  choose, for example "LacI looping, buffer test 1".
- Save it in the same JSON notes file. Never rename any image file.
- On the list page, add a "Title" column right after the preview and make
  the title the link to the gel page. If a gel has no title yet, show
  "(no title)" as the link.
- Show the Project column as plain text, not a link.
- Add or update the tests and run them. Update README.md and EXPLAIN.md.
- Add this message to PROMPTS.md. Then commit and push.

## Follow-up request: structured annotation

The gel organizer works. Now I want to extend it with structured annotation,
based on my spec below. The goal: the next person in the lab can see what
every gel is without asking me.

Keep the same rules as before: I am a beginner and must be able to explain
the code, so keep it simple, with small functions and a short comment above
each one. Never rename, move, change or delete the original image files.
The tool may only create or change its own files (.json notes, settings,
.annotated.png, exports).

Work in three phases. After each phase: run all tests, fix failures, update
README.md and EXPLAIN.md, add this message to PROMPTS.md (once), commit and
push. Do Phase 1 and Phase 2 without stopping. STOP before Phase 3 and wait
until I write "next".

Existing notes files (.json) that I already saved must still load.

About the "title" field you just added: keep it. It becomes the "details"
part of the display name described in point 6 below, so any title I already
typed must still show.

==================================================
PHASE 1: reading names, dropdown annotation, search, export
==================================================

1. FILE NAMES
The parser must read all of these scanner names:
  AFEK 2026-11-19 16h32m34s(Fluorescein).tif
  AFEK_2026-12-22_14h00m58sFluorescein.jpg
  AFEK_2026-11-23_16h21m57sEthidium_Bromide.jpg
  AFEK_2026-11-24_16h36m35sSYBR___Gold.jpg
So: spaces or underscores between parts, the channel with or without
parentheses, and underscores inside the channel name (one or several) mean
a space. Show channels as "Fluorescein", "Ethidium Bromide", "SYBR Gold".
The .raw16.tif and .scn files still belong to their gel. Add a test for
each of the four names above.

2. SETTINGS FILE (no dropdown choices written inside the Python code)
- All fields, dropdown choices, templates and band names live in one JSON
  settings file per project folder, called "gel_settings.json".
- Put a ready-made settings file for my project in the repo at
  "settings_templates/s1_minicircle.json", and a small generic one at
  "settings_templates/generic.json".
- If a project folder has no gel_settings.json, the project page shows a
  dropdown of the templates in settings_templates/ and copies the one I
  pick into the project folder.
- Explain the layout of the settings file in the README, so the next
  person can add a choice by editing one line.
- Every dropdown also has an "other" choice with a text box.

3. GEL LEVEL (once per gel) - replaces the simple notes form
  Scan date and time: automatic, from the file name
  Imaging channel: automatic, from the file name
  Experiment type: S1 titration / S1 time course / S1 single time point /
    nick control / gel purification / library PCR check / other
  Gel type: denaturing / native
  Acrylamide %: number.  Thickness: default 1 mm
  Running buffer: TBE / TB
  Run conditions: pre-run, power, run time (three short text boxes)
  Stain: none (dye label only) / SYBR Gold / EtBr
  Number of lanes: 10 / 15
  Loading dye: F dye ++ / native dye.  Volume per lane: number in µL
  Ladder: text, or "none"
  Linked scans: pick other gels of the same project, each marked as
    "same gel rescanned" or "second gel of the same experiment"
  Quality flags (tick boxes): saturated / uneven run / smile /
    distorted lane / specks
  After the run (tick boxes): bands cut out / quantified, with a text box
    for a link or file name
  Notebook page, conclusion, next step: three free text boxes

4. LANE LEVEL (a table with one row per lane; rows = number of lanes)
  Lane role: sample / no-enzyme control / water control / ladder / empty
  Minicircle: HA_5 / HA_6 / HA_HIGH24 / HA_LOW24 / HA_6_nick / pool of four
  Circle size: 110 bp / 105 bp
  Prep batch: text (ligation date)
  DNA concentration in reaction: number in nM
  Enzyme: none / S1 / Nt.AlwI
  S1 dilution: 1:10 / 1:20 / 1:40 / 1:80, plus a text box for the final
    dilution in the tube
  S1 stock: text (supplier, lot, units)
  Time: 0 / 1 / 3 / 5 / 7 / 10 / 15 / 20 min
  Replicate: A / B
  Exclude from analysis: yes / no, with a reason text box
  Library gels only: template (text), dilution (1:2 / 1:4 / 1:8 / 1:16),
    PCR cycles (number), index pair (text), clean-up yes / no

5. TEMPLATES
Picking the experiment type decides which lane fields are shown:
- S1 titration, S1 time course, S1 single time point, nick control,
  gel purification, other: all lane fields except the "library gels only"
  ones.
- library PCR check: lane role, replicate, exclude from analysis and the
  "library gels only" fields.
This mapping is stored in the settings file, not in the code.

6. DISPLAY NAME (do NOT rename files)
- Each gel gets a display name built as: date_experiment_details_time,
  for example 2026-11-19_S1-time-course_pooled_nick-control_1632.
  Date, experiment type and time are filled in automatically; "details" is
  a short text box I fill in.
- The list page shows the display name as the link to the gel page. If the
  gel is not annotated yet, show the scanner time as the link text.
- The Project column becomes plain text.

7. LIST PAGE: search and filter
- A search box (matches display name, minicircle, notes text).
- Filters: project, date, experiment type, minicircle.
- Columns: preview, display name, project, date, channel, experiment type,
  annotated yes/no.

8. EXPORT
- A button "Export all annotations" that writes one CSV file with one row
  per lane. Each row also repeats the gel-level fields, the display name
  and the original file names, so the file is understandable in Excel
  without the tool.

==================================================
PHASE 2: saving clicks, and the annotated picture
==================================================

9. Fill a series: I select several lane rows, pick one field, type values
   separated by commas (for example 1, 3, 10, 20) and they are filled in
   order.
10. Copy a lane block: copy lanes 1 to 5 onto lanes 6 to 10 (I choose the
   ranges), so I only change the minicircle afterwards.
11. Editable lists: next to each dropdown, an "add option" link that adds
   a new choice to gel_settings.json (new circle, new enzyme, new band name).
   Items 9 to 11 may need a little JavaScript. Keep it short, in one file,
   with comments I can read out loud.
12. Annotated image: a button "Make annotated image" on the gel page.
   - With Pillow, make a COPY of the gel's JPEG with a white strip on top.
   - Write one short label per lane in the strip, rotated so it fits,
     built from the lane fields: for a sample, minicircle + enzyme and
     dilution + time; for other roles, the lane role.
   - Two number fields, "first lane position (%)" and "last lane position
     (%)", default 8 and 92, set where the first and last labels sit across
     the width. Labels between them are evenly spaced. Save the two numbers
     in the gel's JSON.
   - Write the display name in small text at the bottom.
   - Save it next to the gel files as "<gel name>.annotated.png". The
     scanner must treat this file as part of its gel.
   - Show the original and the annotated image on the gel page.
   - Also let me upload my own annotated image (png or jpg) that replaces
     the generated one. Add Pillow to requirements.txt and install it.

STOP HERE. Tell me what was built, the command to run it, and wait for
"next".

==================================================
PHASE 3: bands (only after I write "next")
==================================================

13. Band level. On the gel page I click on the image to place one
   horizontal line, pick its name from a list, then tick which lanes have
   that band. A band has a name only (no size, no confidence, no
   saturation tick). There is no "unknown" choice; a new name is added
   through the editable list.
   Band names for denaturing S1 gels: stuck in well / DS MC (closed circle) /
   SS MC (other strand nicked) / SS linear, full length / short fragment /
   smear.
   Band names for native library PCR gels: library product (~170 bp) /
   higher bands / primers or primer dimer / ladder band (size).
   Which list is offered depends on the template, and both lists live in the
   settings file.
   Save each band in the gel's JSON as: name, vertical position in % of the
   image height, and the list of lanes that have it.
   Draw the band lines and names at the side of the annotated image, and
   add the bands to the CSV export.

NOT IN THIS PROJECT
Band quantification, automatic lane or band detection, a database, user
accounts, putting it online.

## Follow-up: remove unused S1 lane fields

Remove these lane fields from the S1 minicircle settings:
- Prep batch (ligation date)
- S1 stock (supplier, lot, units)
- Replicate
- Exclude from analysis
- Exclusion reason

Keep "Time (min)". Do not remove it.

Remove the five fields in two places:
1. settings_templates/s1_minicircle.json in the repo, including the
   template mapping that says which lane fields each experiment type shows.
2. The copy my project already uses:
   /Users/gilithelegend/Desktop/Geli/S1_110bp_minicircle_gels/gel_settings.json
   Change only that settings file there. Do not touch any image or notes file.

Also:
- The CSV export should no longer have columns for the removed fields.
- Annotations I already saved must still load.
Update the tests, README.md, EXPLAIN.md and PROMPTS.md, then commit and push.

## Follow-up request: compact report layout

"make the export easier to read: smaller, info for each gel in one line"

## Follow-up request: band settings resilience and export report

Two parts, in this order. After each part run all tests and commit. Push
once at the end. Update README.md, EXPLAIN.md and PROMPTS.md. Never change,
rename, move or delete original image files. Saved annotations must keep
loading. Keep the code simple, with a short comment above each function.

### Part A: reliable band marking and settings upgrades

1. When a project's `gel_settings.json` is missing newer keys, fill only
   the missing keys from the template it came from, or from
   `s1_minicircle.json` if the source is unknown. Save the upgrade and keep
   every existing project choice. Include `band_names`,
   `band_names_by_experiment`, `band_name_aliases`, and `gel_type_presets`.
2. If the selected experiment type has no band list, show all project band
   names rather than disabling Add band.
3. When "Add new option..." adds an experiment type, copy the lane fields
   and band list from the type selected immediately before it, and save
   that configuration in the settings file.
4. Disable Add band only when there is no picture and show a no-picture
   message then. With no experiment type selected, Add band still works
   and offers all project band names.
5. Test an old settings file, "Other...", and a newly added experiment
   type. Verify in a real browser that Add band, followed by a picture
   click on an "Other..." gel, creates a band row.

### Part B: self-contained HTML export report

Add an "Export report" action to the list page. If gels are selected,
include those; otherwise include all gels visible under the current filters.
Always exclude hidden gels.

Download one standalone HTML file with embedded pictures and no external
JavaScript or internet dependency. Use only annotated images with lane
labels and band names, never plain gel previews. If annotations exist but
the annotated copy is missing or stale, regenerate it from the saved notes.
Do not include a picture for an unannotated gel; list those gels at the end
by name, original filename, and date.

At the top, show a report title, project names, creation date, and gel
count. Add a summary table with a small annotated image, name linking to its
section, date, experiment type, minicircles, tags, and conclusion. Give
each annotated gel a new printed page with its heading, original filename
and date, large annotated picture, non-empty gel details, lane fields,
bands and lane numbers, notebook page, conclusion, and next step. Use
A4-friendly print styles, keep tables from being cut off, scale pictures
to page width, and limit embedded images to 1600 px wide. The only image
files the app may write are its own `.annotated.png` files.

Put report generation in a separate module, add tests, and update the
documentation. When done, explain the changes in plain language.

## Follow-up request: improve the demo and polish the app

A review of the app found the problems below. Fix them in this order. After
each part run all tests and commit. Push once at the end. Update README.md,
EXPLAIN.md and PROMPTS.md. Never change, rename, move or delete original
image files. Saved annotations must keep loading.

PART 1: a working demo for people who only have the repository
Right now "python app.py sample_data" shows gels with no pictures, and
opening a gel redirects to the project settings page. A reviewer cannot see
what the app does.
1. Add a small script "make_sample_data.py" that draws a few clearly fake
   gel pictures with Pillow (lanes and bands as grey rectangles, no real lab
   data) and saves them into sample_data with realistic scanner file names.
   Commit both the script and the generated pictures.
2. Give each sample project a gel_settings.json, and annotate one sample gel
   completely (gel fields, lanes, two bands, a tag, a name) so the list, the
   gel page, the band table and an annotated image all show something.
3. Keep the tests passing. If a test needs the old text placeholders, give
   it its own temporary files.
4. README: add a "Quick start" section right after "Why I built this", with
   the four commands to clone, install, run the tests and start the demo,
   and one screenshot of the demo saved under docs/.

PART 2: "SYBR Gold" still shows as "SYBRÂ Gold" on my Mac
macOS stores accented letters in file names in split form (a letter plus a
separate accent mark), so the current replace of "Â®" does not match.
Normalize every file name with unicodedata.normalize("NFC", name) before
parsing and before showing it, and add a test that uses the split form
("A" + "\u0302" + "®").

PART 3: PNG exports
The imager also exports ".png" and ".raw16.png" files, and they are listed
as unrecognized. Accept ".png" like ".jpg" (usable as the preview) and
".raw16.png" like ".raw16.tif". The app's own ".annotated.png" must still
be treated as the annotated copy, never as an original.

PART 4: annotated image
1. The lane labels are too small to read. Make the label font size depend
   on the picture width (about 1/45 of the width, and never smaller than
   14 px), and make the top strip tall enough for the longest label.
2. Next to "Make annotated image", show the "First lane position" and "Last
   lane position" boxes directly (not folded away), with a one-line hint:
   "Raise the first number or lower the last number if the labels sit
   outside the lanes."

PART 5: small layout fix
The "Save" button for the Name box appears at the far right edge of the
page. Put it directly to the right of the Name box.

PART 6: unrecognized files page
For a file whose name ends in " (1)", " (2)" and so on before the ending,
add the hint "looks like a duplicate copy made by Finder or the browser".

When done, tell me in plain words what changed.

## Follow-up request: gel presets and band annotations

Four parts, in this order. After each part: run all tests, fix failures,
update README.md and EXPLAIN.md, and commit. Push once at the end. Add this
message to PROMPTS.md once. If a part is already done, say so and skip it.

Keep the code simple, with a short comment above each function. Never
change, rename, move or delete the original image files. Saved annotations
must keep loading.

==================================================
PART 1: four small fixes
==================================================
1. Original file name next to the display name.
   - List page: add an "Original file" column that shows the scanner name
     of the gel's JPEG (or its first file if there is no JPEG).
   - Gel page: show the original file name right under the display name.
   - Annotated image: write the original file name in small text at the
     bottom, next to the display name.
2. The channel "SYBR® Gold" is shown as "SYBRÂ® Gold". Fix how the file
   name is read so the ® sign does not break, and show this channel as
   "SYBR Gold".
3. Preview for gels without a JPEG: if a gel has no .jpg but has a normal
   .tif (not the .raw16.tif), make the preview from the .tif with Pillow.
   Save it as a small cached copy that the tool owns. Do not change the
   .tif itself.
4. On the list page, show a short hint when a gel has no preview at all:
   "No JPEG or TIF found. Export one from the imager software."

==================================================
PART 2: presets per gel type
==================================================
1. In gel_settings.json, each gel type (denaturing, native) can have a
   list of preset values for other gel-level fields.
2. On the gel page, when I pick a gel type, fill in its preset values at
   once. Only fill fields that are still empty, so nothing I typed is
   overwritten.
3. Add this preset for "denaturing" to both settings files
   (settings_templates/s1_minicircle.json and
   /Users/gilithelegend/Desktop/Geli/S1_110bp_minicircle_gels/gel_settings.json):
     Acrylamide %: 10
     Pre-run: 1 hour
     Power: 450 V
   Leave "native" with no preset for now.
4. Add a button "Save these values as the preset for this gel type" on
   the gel page.
5. In my project folder, change only gel_settings.json. Do not touch any
   image or notes file there.

==================================================
PART 3: README section
==================================================
Add this section to README.md, right after the title:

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

==================================================
PART 4: band labels (the biggest part, do it last)
==================================================
1. Marking a band
   - In part 3 of the gel page (Picture), I click on the gel image at the
     height of a band. A thin horizontal line appears across the image at
     that height.
   - A small form appears for that line: a dropdown to pick the band name,
     and one tick box per lane ("which lanes have this band"). All lanes
     start ticked, with "tick all" and "untick all" buttons.
   - I can add several bands. Each band is listed under the image with its
     name, its lanes and a "remove" button. I can re-click to move a line.

2. Band names come from the project settings file, not from the code.
   For denaturing S1 gels: stuck in well / DS MC (closed circle) /
   SS MC (other strand nicked) / SS linear, full length / short fragment /
   smear.
   For native library PCR gels: library product (~170 bp) / higher bands /
   primers or primer dimer / ladder band (size).
   The list offered depends on the gel's experiment type. The dropdown
   also has "Add new option...", like the other dropdowns. There is no
   "unknown" choice.

3. Saving
   Save the bands in the gel's JSON notes file. Each band has: name,
   vertical position as a percentage of the image height, and the list of
   lane numbers that have it. Bands are saved with the Save button, like
   everything else. Old notes without bands must still load.

4. Annotated image
   Add a white margin on the right side of the annotated image. For each
   band, draw a short tick at the band's height and write the band name
   next to it. Do not draw lines across the gel itself.

5. Other places
   - "Copy annotation from this gel" also copies the bands.
   - CSV export: add a "bands" column that lists, for each lane, the names
     of the bands ticked for that lane.

When everything is done, tell me in plain words what changed and remind
me of the command that starts the app.

## Follow-up: minicircle label and hidden gels

Two changes. Do both, then run all tests, update README.md, EXPLAIN.md and
PROMPTS.md, and commit and push once at the end.

CHANGE 1: add one lane field to the S1 minicircle settings

  Name: Minicircle label
  Choices: unlabeled / fluorescein-labeled

Put it right after the "Minicircle" field, for every experiment type that
shows the Minicircle field.

Add it in two places:
1. settings_templates/s1_minicircle.json in the repo.
2. The copy my project already uses:
   /Users/gilithelegend/Desktop/Geli/S1_110bp_minicircle_gels/gel_settings.json
   Change only that settings file there. Do not touch any image or notes file.

Also:
- CSV export: add a column for it.
- Annotated image: when a lane is fluorescein-labeled, add "(F)" after
  the minicircle name in the lane label.
- List page: add a "Label" filter next to the Minicircle filter.
- Annotations I already saved must still load, with this field empty.

CHANGE 2: remove "Copy lane block"

Remove the "Copy lane block" feature from the gel page: the four boxes,
the button, and its JavaScript and tests. Keep "Fill series" and the
"All lanes" row. Move the hint "Select lane rows using the first column"
so it sits directly under the Fill series controls. Add a way to hide gels from the list. Never delete, move or rename any
image file.

1. List page: next to "Add tag to selected gels", add a button
   "Hide selected gels". It marks every ticked gel as hidden.
2. Store the hidden mark in the gel's own JSON notes file
   ("hidden": true). Change nothing else in the notes.
3. Hidden gels do not appear in the list, the filters, the search or the
   CSV export.
4. Add a "Show hidden gels" tick box next to the filters. When ticked,
   hidden gels are listed too, shown in grey with a "hidden" mark, and I
   can select them and click "Unhide selected gels".
5. Gel page: a "Hide this gel" / "Unhide this gel" button.

Update the tests, README.md, EXPLAIN.md and PROMPTS.md, then commit and push.

## Follow-up: make annotation faster

The annotation form is too slow and confusing to fill in. Make the changes
below. Keep the code simple, with a short comment above each function, and
keep all saved annotations loading. Never change, rename, move or delete
image files.

Do the three parts in order. After each part run all tests, fix failures,
then commit. Push at the end. Update README.md, EXPLAIN.md and PROMPTS.md.

==================================================
PART A: remove linked scans, add tags
==================================================
Remove the "Linked scans" feature completely: the section on the gel page,
its field in the settings, and its columns in the CSV export. Old notes
files that still contain linked scans must still load; that data is simply
ignored.

Add tags instead:
1. Gel page: a "Tags" box where I type tags separated by spaces or commas,
   with or without "#", for example: #kinetics #rescan best-gel.
   Store them in the gel's JSON as a list of lowercase words without "#".
2. Under the box, show the tags already used in this project as buttons.
   Clicking one adds it to the box.
3. List page:
   - a "Tags" column that shows each gel's tags as #tag
   - clicking a tag filters the list to gels with that tag
   - a tag filter next to the other filters
   - the search box also matches tags
4. Tag several gels at once: a tick box on each row of the list page, a
   text box "add tag to selected gels" and a button. It adds the tag to
   every ticked gel and changes nothing else in their notes.
5. CSV export: a "tags" column.

==================================================
PART B: fill lanes faster
==================================================
1. "All lanes" row: one row at the top of the lane table. When I pick a
   value in it, that value is put into every lane for that field. I can
   still change single lanes afterwards.
2. Copy lane block: the two ranges no longer have to be the same size. If
   the target range is longer than the source, repeat the source lanes in
   order until the target is full. Copying lane 2 onto lanes 3 to 10 fills
   all eight lanes with lane 2. Copying lanes 1 to 2 onto lanes 3 to 8
   gives 1, 2, 1, 2, 1, 2. When the input is not valid, show a message
   that says what is wrong, not just "invalid".
3. Fill series: if I type one value, put it in all the selected lanes.

==================================================
PART C: fill gels faster, and less clutter
==================================================
1. Start from another gel: on the gel page, a dropdown of the gels in this
   project that are already annotated, and a button "Copy annotation from
   this gel". It copies the gel-level fields, the lanes and the tags into
   the form. Nothing is saved until I click Save.
2. Project defaults: let gel_settings.json hold a default value for any
   gel-level or lane-level field, and pre-fill it on a gel that has no
   annotation yet. Add a button "Save these gel values as project
   defaults" on the gel page.
3. Less clutter:
   - Put "Other..." and "Add new option..." inside each dropdown as its
     last two choices, and remove the separate text and button from every
     cell. Show the text box only after "Other..." is chosen.
   - Fold "First / last lane position" into a section that is closed until
     I click it.
   - Lay the gel page out in three numbered parts: 1. Gel, 2. Lanes,
     3. Picture.

When everything is done, tell me what changed in plain words and remind me
of the command that starts the app.

## Follow-up: original filenames and TIFF previews

Four small changes:

1. Original file name next to the display name.
   - List page: add an "Original file" column that shows the scanner name
     of the gel's JPEG (or its first file if there is no JPEG).
   - Gel page: show the original file name right under the display name.
   - Annotated image: write the original file name in small text at the
     bottom, next to the display name.
   - Never rename any file.

2. The channel "SYBR® Gold" is shown as "SYBRÂ® Gold". Fix how the file
   name is read so the ® sign does not break, and show this channel as
   "SYBR Gold".

3. Preview for gels without a JPEG: if a gel has no .jpg but has a normal
   .tif (not the .raw16.tif), make the preview from the .tif with Pillow.
   Save it as a small cached copy that the tool owns. Do not change the
   .tif itself.

4. On the list page, show a short hint when a gel has no preview at all:
   "No JPEG or TIF found. Export one from the imager software."

Update the tests, README.md, EXPLAIN.md and PROMPTS.md, then commit and push.

## Follow-up request: use Name as the display name

Change how the display name works.

1. On the gel page, rename the "Details" box to "Name" and put it at the
   very top of part 1.
2. If "Name" is filled in, the display name is exactly that text, with
   nothing added before or after it.
3. If "Name" is empty, keep the automatic name as it is now
   (date_experiment-type_time), so every gel still has something to show.
4. Names I already typed in Details must appear in the new Name box.
5. The date, time, experiment type and original file name stay visible in
   their own columns on the list page, and on the gel page under the name.
6. Use the same name on the annotated image and in the CSV export.

Update the tests, README.md, EXPLAIN.md and PROMPTS.md, then commit and push.

## Follow-up request: import annotations from CSV

Add "Import annotations from CSV", the mirror of the CSV export.

1. List page: a link "Download import template", next to "Export all
   annotations". It gives the same CSV as the export, with one row per
   lane for every gel (also gels that are not annotated yet), plus a
   second file "allowed_values.txt" that lists every field and its allowed
   choices from the project settings.
2. List page: a link "Import annotations", next to it, with a file upload.
   It accepts a CSV with the same columns as the export. Rows are matched
   to gels by project and original file names. Columns the tool fills by
   itself (date, time, channel, display name) are ignored.
3. Before saving anything, show a preview page:
   - which gels will be filled, and how many fields in each
   - rows that match no gel
   - values that are not in the allowed choices (keep them as "Other")
   - gel-level values that differ between rows of the same gel
   Nothing is saved until I click "Apply import".
4. By default the import only fills fields that are empty. A tick box
   "also overwrite existing values" changes that.
5. Every gel changed by an import gets the tag "needs-review".
6. Bands are not imported.
7. Only the JSON notes files are written. Never touch image files.

Keep the code simple, with a short comment above each function.
Update the tests, README.md, EXPLAIN.md and PROMPTS.md, then commit and push.

## Follow-up request: fix and rebuild band marking

Band marking does not work for me. In part 3 (Picture) of a gel page in my
S1 project, with an experiment type chosen, clicking on the gel picture does
nothing: no line, no form, no message.

STEP 1: find out why
Start the app on a test folder, open a gel page in a real browser, click on
the picture and read the browser console. Tell me in one or two plain
sentences what was wrong. Also check that the page loads the newest
annotations.js (add a version number to the script link so the browser
cannot keep an old copy).

STEP 2: rebuild band marking the way gel software usually does it
Keep the saved data format (name, position in % of image height, list of
lanes) so nothing already saved breaks.

1. An explicit button. Add a clear "Add band" button above the picture in
   part 3. Nothing happens on a plain click on the picture any more.
2. Add-band mode. After I click "Add band":
   - the cursor over the picture becomes a crosshair
   - a horizontal guide line follows the mouse across the picture
   - a short hint is shown: "Click on the picture at the height of the band"
   - one click places the line, and the mode ends
   - Escape or a "Cancel" button leaves the mode without adding a band
3. A band table next to the picture, one row per band, in top-to-bottom
   order:
   - band name dropdown (from the project settings, with "Add new option...")
   - one tick box per lane, with "all" and "none" buttons
   - a "Remove" button
   Hovering or clicking a row highlights its line on the picture, and
   clicking a line highlights its row.
4. Moving a band. I can drag a line up or down to correct its position.
5. Clear messages instead of silence:
   - if no experiment type is chosen, the "Add band" button is disabled
     and a note says "Choose an experiment type in part 1 first"
   - if the gel has no picture, a note says so
   - a reminder near the table: "Bands are saved when you click Save"
6. The lines are drawn as an overlay on top of the picture in the page.
   The image file itself is never changed. Positions must stay correct
   when the browser window is resized.
7. "Make annotated image" keeps drawing band ticks and names in the right
   margin, as now.

STEP 3: prove it works
Open the page in a real browser and check, on a gel with a picture:
- "Add band" then a click on the picture adds a line and a table row
- dragging the line changes its saved position
- Save, reload: the band is still there
- "Make annotated image" shows the band name in the right margin
- the browser console shows no errors
Tell me the result of each check.

STEP 4: band names in the dropdown
Change the band names for denaturing S1 gels to this list, in this order:
  stuck in well
  double-strand minicircle
  single-strand minicircle
  single-strand linear, full length
  short fragment
  smear
"double-strand minicircle" replaces "DS MC (closed circle)".
"single-strand minicircle" replaces "SS MC (other strand nicked)". Do not
mention "nick" or "nicked" in that name.
"single-strand linear, full length" replaces "SS linear, full length".
Make this change in settings_templates/s1_minicircle.json and in
/Users/gilithelegend/Desktop/Geli/S1_110bp_minicircle_gels/gel_settings.json
(change only that settings file there). If any saved gel already uses an
old band name, show it under the new name. Leave the native library PCR
band names as they are.

STEP 5: easier saving on the gel page
1. Add a "Save" button right next to the Name box at the top of part 1.
   It saves the whole form, the same as the existing Save button.
2. Keep a Save button always visible: a thin bar fixed to the bottom of
   the browser window with "Save" and "Make annotated image".
3. When I change anything and have not saved yet, show "Unsaved changes"
   in that bar. After saving, show "Saved" for a few seconds.
4. If I try to leave the page with unsaved changes, ask me to confirm.

Keep the JavaScript short, in the existing file, with a comment above each
function that I can read out loud. Update the tests, README.md, EXPLAIN.md
and PROMPTS.md, then commit and push.

## Follow-up request: shorten the denaturing S1 band names

Two follow-ups. If a part is already done, say so and skip it.

PART 1: band names for denaturing S1 gels
Set the list to exactly this, in this order:
  stuck in well
  DS MC
  SS MC
  SS linear, full length
  short fragment
  smear
Use the short names "DS MC" and "SS MC" with nothing after them. Do not
mention "nick" or "nicked". Replace any longer versions of these names,
such as "DS MC (closed circle)", "SS MC (other strand nicked)",
"double-strand minicircle" or "single-strand minicircle".
Change settings_templates/s1_minicircle.json and
/Users/gilithelegend/Desktop/Geli/S1_110bp_minicircle_gels/gel_settings.json
(only that settings file there). If a saved gel uses an old band name,
show it under the new short name. Leave the native library PCR band names
as they are.

PART 2: easier saving on the gel page
1. A "Save" button right next to the Name box at the top of part 1. It
   saves the whole form.
2. A thin bar fixed to the bottom of the browser window with "Save" and
   "Make annotated image", always visible.
3. Show "Unsaved changes" in that bar when I changed something, and
   "Saved" for a few seconds after saving.
4. Ask me to confirm if I leave the page with unsaved changes.

Update the tests, README.md, EXPLAIN.md and PROMPTS.md, then commit and push.
