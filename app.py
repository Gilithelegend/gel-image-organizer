import argparse
from pathlib import Path

from flask import (
    Flask,
    abort,
    redirect,
    render_template,
    request,
    send_from_directory,
    url_for,
)

from gel_scanner import scan_gel_folder
from gel_notes import NOTE_FIELDS, load_notes, save_notes


# Find one gel in the current scan by its project and canonical filename.
def find_gel(main_folder: Path, gel_id: str) -> dict | None:
    gels, _ = scan_gel_folder(main_folder)
    return next((gel for gel in gels if gel["id"] == gel_id), None)


# Create the Flask app and connect its pages to the supplied gel folder.
def create_app(main_folder: Path) -> Flask:
    scan_gel_folder(main_folder)
    app = Flask(__name__)
    app.config["MAIN_FOLDER"] = main_folder

    # Show gels with project filtering and date or project sorting.
    @app.get("/")
    def gel_list():
        gels, _ = scan_gel_folder(app.config["MAIN_FOLDER"])
        for gel in gels:
            try:
                gel["title"] = load_notes(gel["notes_path"])["title"]
            except ValueError as error_message:
                abort(500, description=str(error_message))
        projects = sorted({gel["project"] for gel in gels})
        selected_project = request.args.get("project", "")
        if selected_project not in projects:
            selected_project = ""
        if selected_project:
            gels = [
                gel for gel in gels if gel["project"] == selected_project
            ]

        sort_order = request.args.get("sort", "date")
        if sort_order == "project":
            gels.sort(
                key=lambda gel: (
                    gel["project"].casefold(),
                    gel["date"],
                    gel["time"],
                )
            )
        else:
            sort_order = "date"
            gels.sort(
                key=lambda gel: (gel["date"], gel["time"], gel["project"]),
                reverse=True,
            )

        return render_template(
            "index.html",
            gels=gels,
            projects=projects,
            selected_project=selected_project,
            sort_order=sort_order,
        )

    # List filenames that do not match the Bio-Rad export format.
    @app.get("/unrecognized")
    def unrecognized_files():
        _, files = scan_gel_folder(app.config["MAIN_FOLDER"])
        return render_template("unrecognized.html", files=files)

    # Send a gel's registered JPEG preview without changing the source file.
    @app.get("/image/<path:gel_id>")
    def gel_image(gel_id: str):
        gel = find_gel(app.config["MAIN_FOLDER"], gel_id)
        if gel is None or gel["preview"] is None:
            abort(404)
        return send_from_directory(gel["project_path"], gel["preview"])

    # Show a gel's files and read or save its experiment notes.
    @app.route("/gel/<path:gel_id>", methods=["GET", "POST"])
    def gel_detail(gel_id: str):
        gel = find_gel(app.config["MAIN_FOLDER"], gel_id)
        if gel is None:
            abort(404)

        error = None
        if request.method == "POST":
            try:
                save_notes(gel["notes_path"], request.form)
            except ValueError as error_message:
                error = str(error_message)
                notes = {
                    field: request.form.get(field, "") for field in NOTE_FIELDS
                }
                return (
                    render_template(
                        "gel.html", gel=gel, notes=notes, error=error
                    ),
                    400,
                )
            return redirect(
                url_for("gel_detail", gel_id=gel_id, saved="yes")
            )

        try:
            notes = load_notes(gel["notes_path"])
        except ValueError as error_message:
            abort(500, description=str(error_message))
        return render_template(
            "gel.html",
            gel=gel,
            notes=notes,
            error=error,
            saved=request.args.get("saved") == "yes",
        )

    return app


# Start the local web server using the main folder from the command line.
def main() -> None:
    parser = argparse.ArgumentParser(
        description="Browse and take notes on Bio-Rad gel exports."
    )
    parser.add_argument("main_folder", type=Path)
    arguments = parser.parse_args()
    app = create_app(arguments.main_folder)
    app.run(debug=False)


if __name__ == "__main__":
    main()
