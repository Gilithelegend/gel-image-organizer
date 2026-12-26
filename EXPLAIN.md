# How the project works

This guide describes every project file and function in plain language.
The gel notes form starts with a title that is saved in the per-gel JSON file.
On the main list, the title links to the gel page and the project is plain text.

## Project and setup files

### `.gitignore`

This file tells Git not to track Python cache files, pytest's cache, or the local virtual environment. These files are generated on each computer and are not part of the app.

### `PROMPTS.md`

This file keeps the original project requirements and the later request to finish Steps 3–6. It records the intended behavior and the safety rule so they remain easy to check.

### `README.md`

This is the user guide for the finished app, including its input format, pages, installation, tests, and startup command. It also describes the sample files and the safety limits.

### `EXPLAIN.md`

This file is the beginner-oriented guide to every code, test, template, and sample-data file. Its final section gives the commands to install dependencies, run tests, and start the app.

### `requirements.txt`

This file lists Flask, which serves the local web pages, and pytest, which runs the tests. Installing from this file gives the app and test runner the packages they need.

## Python files and functions

### `filename_parser.py`

This file holds the filename pattern and a function that extracts the parts of one export filename. The scanner uses it so filename rules are written in one place.

#### `parse_filename(filename)`

This function returns a dictionary containing account, date, time, channel, and ending when the filename matches the export pattern. It returns `None` for a filename that does not match.

### `gel_scanner.py`

This file reads project folders and prepares gel records for the web app. It only reads file and folder names and checks whether notes exist; it does not modify image files.

#### `scan_gel_folder(main_folder)`

This function groups recognized files by project, account, date, and time, and records the preview, channels, and notes path for each gel. It also returns nonmatching filenames separately and raises an error if the main folder is missing or is not a folder.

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

### `app.py`

This file builds the Flask app and connects the pages to the folder supplied at startup. It also contains the command-line entry point used to start the local server.

#### `find_gel(main_folder, gel_id)`

This function rescans the main folder and finds the gel whose safe, generated ID matches the requested page. It prevents a URL from selecting an arbitrary filesystem path.

#### `create_app(main_folder)`

This function checks the input folder, creates the Flask app, and registers the web routes. Tests call it with sample or temporary folders, and the command-line program calls it with the user's folder.

#### `gel_list()`

This route displays the gels and their saved titles, applies a valid project
filter, and sorts by project or by date. Date sorting is newest-first unless
the user selects project sorting.

#### `unrecognized_files()`

This route scans the same main folder and displays filenames that do not match the recognized image-export pattern. It keeps unexpected filenames visible without preventing the gel list from loading.

#### `gel_image(gel_id)`

This route serves the JPEG only when it belongs to a gel returned by the scanner. It returns a not-found response when the gel or its preview does not exist.

#### `gel_detail(gel_id)`

This route shows one gel's preview, other filenames, and notes form, and loads previously saved notes on a normal page visit. When the form is submitted, it validates and saves the notes JSON, then redirects to show that the save succeeded.

#### `main()`

This function reads the main gel folder path from the command line and starts Flask locally. It is the function run by `python app.py "/path/to/gel-folder"`.

## Web page templates

### `templates/index.html`

This template displays the gel table, preview thumbnails, gel titles, project
filter, and sort menu. The title links to the gel page, showing "(no title)"
when empty, while project names are plain text.

### `templates/gel.html`

This template places the gel preview and other filenames beside the notes form.
The title is the first form field, followed by the other notes fields, and the
page displays save confirmation or validation errors.

### `templates/unrecognized.html`

This template lists the names of files that were not recognized by the filename parser. It also provides a link back to the gel list.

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

### `tests/test_gel_scanner.py`

This file checks scanning and grouping against the included sample projects. It verifies recognized groups, previews, notes, and unrecognized filenames.

#### `test_scan_groups_files_by_project_and_gel()`

This test checks that the Project A exports become one gel with the expected channel and JPEG. It also checks that the unrelated text file appears in the unrecognized-files result.

#### `test_scan_handles_missing_preview_and_saved_notes()`

This test checks that a gel can exist without a JPEG and that an existing JSON notes file is detected. It protects both expected page behaviors from accidental removal.

#### `test_scan_rejects_missing_folder(tmp_path)`

This test checks that scanning a nonexistent main folder raises a clear `FileNotFoundError`. The pytest temporary path keeps the test independent from real lab folders.

### `tests/test_app.py`

This file checks Flask pages and the save workflow with its test client. It uses sample data or a temporary folder and verifies that saving notes leaves image bytes unchanged.

#### `make_test_client()`

This helper creates the Flask app with the included sample folder and returns a client that can request pages without starting a real server. The page tests reuse it to stay short.

#### `test_gel_list_shows_gels_and_default_sort()`

This test checks that the list page loads, puts the newest sample gel first, and displays channel and missing-preview information. It covers the default list behavior.

#### `test_gel_list_filters_and_sorts_by_project()`

This test requests only Project B and selects project sorting. It checks that the other project's gel does not appear in the filtered result.

#### `test_unrecognized_files_page()`

This test checks that the separate page loads and includes the sample unrecognized filename. It confirms that unexpected files are displayed rather than breaking the scan.

#### `test_preview_route()`

This test checks that an existing registered preview can be served and a gel with no JPEG returns not found. It prevents the app from inventing a preview for a missing image.

#### `test_gel_page_saves_and_loads_notes(tmp_path)`

This test creates a temporary project and checks that the gel page accepts and reloads notes. It also compares the image bytes before and after the save to verify that the image was not changed.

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

The sample files below are tiny text placeholders with realistic names; they are not valid gel images. They are useful for scanner tests and trying the pages without exposing real lab data.

### `sample_data/Project A/AFEK 2026-12-23 15h29m01s(Fluorescein).jpg`

This placeholder has the same name as a JPEG preview and lets the scanner test preview detection. Its contents are fake text, not a real JPEG.

### `sample_data/Project A/AFEK 2026-12-23 15h29m01s(Fluorescein).raw16.tif`

This placeholder represents the raw16 TIFF export for the sample gel. It lets the scanner group this less common ending with the other files.

### `sample_data/Project A/AFEK 2026-12-23 15h29m01s(Fluorescein).tif`

This placeholder represents the ordinary TIFF export for the sample gel. Its realistic filename exercises grouping across file formats.

### `sample_data/Project A/AFEK 2026-12-23 15h29m01s.scn`

This placeholder represents the SCN file, which has no channel in its name. It confirms that the scanner groups this format with the matching account, date, and time.

### `sample_data/Project A/notes.txt`

This small text file intentionally does not follow the export naming pattern. It gives the unrecognized-files page and scanner tests a predictable example.

### `sample_data/Project B/LAB 2026-12-24 09h10m11s.json`

This file is an empty example notes JSON file for Project B's gel. It lets the scanner and list page demonstrate the saved-notes indicator.

### `sample_data/Project B/LAB_2026-12-24_09h10m11s.scn`

This placeholder uses underscores and an account other than AFEK. It also represents a gel without a JPEG preview.

## Exact macOS commands

From the repository folder, run these commands in Terminal:

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m pytest
python app.py "/path/to/your/real/gel-folder"
```
