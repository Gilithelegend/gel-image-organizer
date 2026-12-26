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
