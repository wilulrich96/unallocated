import csv
from pathlib import Path

from flask import Flask, abort, render_template, request

PROJECTS_DIR = Path(__file__).parent / "projects"
ROWS_PER_PAGE = 100

# Sidebar sections: folder name inside each project -> label on the page
SECTIONS = {
    "raw": "Raw Data",
    "solver_inputs": "Solver Inputs",
    "solver_outputs": "Solver Outputs",
}

app = Flask(__name__)


def list_projects():
    """Each folder inside projects/ is one project."""
    return sorted(p.name for p in PROJECTS_DIR.iterdir() if p.is_dir())


def list_csvs(project, section):
    """CSV file names in one section of a project (empty if the folder doesn't exist)."""
    return sorted(
        (p.name for p in (PROJECTS_DIR / project / section).glob("*.csv")),
        key=str.lower,
    )


def read_csv(path):
    """Return (header, rows) with every value kept exactly as it is in the file."""
    with open(path, newline="", encoding="utf-8-sig") as f:
        rows = list(csv.reader(f))
    return (rows[0], rows[1:]) if rows else ([], [])


@app.route("/")
def index():
    return render_template("index.html", projects=list_projects())


@app.route("/projects/<project>/")
@app.route("/projects/<project>/<section>/")
@app.route("/projects/<project>/<section>/<filename>")
def project_page(project, section="raw", filename=None):
    if project not in list_projects() or section not in SECTIONS:
        abort(404)

    files = list_csvs(project, section)
    if filename is None and files:
        filename = files[0]
    elif filename is not None and filename not in files:
        abort(404)

    table = None
    if filename:
        header, rows = read_csv(PROJECTS_DIR / project / section / filename)
        pages = max(1, -(-len(rows) // ROWS_PER_PAGE))  # round up
        page = min(max(request.args.get("page", 1, type=int), 1), pages)
        start = (page - 1) * ROWS_PER_PAGE
        table = {
            "header": header,
            "rows": rows[start : start + ROWS_PER_PAGE],
            "first": start + 1 if rows else 0,
            "last": min(start + ROWS_PER_PAGE, len(rows)),
            "total": len(rows),
            "page": page,
            "pages": pages,
        }

    return render_template(
        "project.html",
        project=project,
        sections=SECTIONS,
        section=section,
        files=files,
        filename=filename,
        table=table,
    )


@app.errorhandler(404)
def not_found(error):
    return render_template("404.html"), 404


if __name__ == "__main__":
    app.run(debug=True)
