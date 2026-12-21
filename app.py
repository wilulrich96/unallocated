import csv
import re
from pathlib import Path
from xml.etree import ElementTree

import markdown
from allocation_engine import (
    DEFAULT_SCENARIO,
    InputError,
    ScenarioExists,
    check_scenario_name,
    run_project,
)
from allocation_engine.charts import inventory_chart_png
from flask import (
    Flask,
    Response,
    abort,
    redirect,
    render_template,
    request,
    send_from_directory,
    url_for,
)
from markdown.extensions import Extension
from markdown.preprocessors import Preprocessor
from markdown.treeprocessors import Treeprocessor

PROJECTS_DIR = Path(__file__).parent / "projects"
ROWS_PER_PAGE = 100
SUMMARIES_FOLDER = "data_summaries"  # summaries/<csv name>.md, e.g. capacity_plan.md
IMAGE_TYPES = {".png", ".jpg", ".jpeg", ".gif", ".svg", ".webp"}

# Sidebar sections: folder name inside each project -> label on the page
SCENARIO_SUMMARY = "summary.md"
INVENTORY_REPORT = "inventory_report.csv"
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
    """File paths in one section of a project (empty if the folder doesn't exist).

    Files directly in the folder come first, then files one folder down, such as
    solver_outputs/base/demand_fulfillment.csv, listed as "base/demand_fulfillment.csv".
    A folder's summary.md (the scenario summary the solver writes) comes first in its group.
    """
    folder = PROJECTS_DIR / project / section
    top = sorted((p.name for p in folder.glob("*.csv")), key=str.lower)
    nested = [p for pattern in ("[!.]*/*.csv", f"[!.]*/{SCENARIO_SUMMARY}") for p in folder.glob(pattern)]
    nested = sorted(
        (p.relative_to(folder).as_posix() for p in nested),
        key=lambda path: (path.split("/")[0].lower(), not path.endswith(".md"), path.lower()),
    )
    return top + nested


def read_csv(path):
    """Return (header, rows) with every value kept exactly as it is in the file."""
    with open(path, newline="", encoding="utf-8-sig") as f:
        rows = list(csv.reader(f))
    return (rows[0], rows[1:]) if rows else ([], [])


_LIST_ITEM = re.compile(r"^(\s*)([-*+]|\d+\.)\s")


class _GitHubStyleLists(Preprocessor):
    """Lets summaries use lists the way GitHub does.

    Python-Markdown needs a blank line before a list and 4-space indents for
    nested items. Summaries often have neither, so add the blank line and
    double the indent of nested items.
    """

    def run(self, lines):
        out = []
        for line in lines:
            item = _LIST_ITEM.match(line)
            if item:
                indent = item.group(1)
                if indent:
                    line = indent * 2 + line[len(indent):]
                if out and out[-1].strip() and not _LIST_ITEM.match(out[-1]):
                    out.append("")
            out.append(line)
        return out


class _TidySummary(Treeprocessor):
    """Cleans up a rendered summary before it goes on the page.

    - Drops the first heading if it only repeats the file name (when filename is given).
    - Points images at the project's files, and drops images whose file doesn't exist.
      Image paths are relative to the markdown file's folder (base_dir).
    - Drops table header rows that are completely empty (`| | |`).
    """

    def __init__(self, md, project, base_dir, filename=None):
        super().__init__(md)
        self.project = project
        self.base_dir = base_dir
        self.filename = filename

    def run(self, root):
        first = root[0] if len(root) else None
        if self.filename and first is not None and first.tag == "h1":
            title = "".join(first.itertext()).strip()
            if title in (self.filename, Path(self.filename).stem):
                root.remove(first)

        project_dir = (PROJECTS_DIR / self.project).resolve()
        parents = {child: parent for parent in root.iter() for child in parent}

        for img in list(root.iter("img")):
            target = (self.base_dir / img.get("src", "")).resolve()
            usable = (
                target.is_relative_to(project_dir)
                and target.suffix.lower() in IMAGE_TYPES
                and target.is_file()
            )
            if usable:
                relative = target.relative_to(project_dir).as_posix()
                img.set("src", url_for("project_asset", project=self.project, path=relative))
                img.set("class", "summary-chart")
            else:
                parent = parents[img]
                parent.remove(img)
                # Remove a paragraph that held nothing but missing images
                if parent.tag == "p" and len(parent) == 0 and not (parent.text or "").strip():
                    parents[parent].remove(parent)

        for thead in list(root.iter("thead")):
            if not "".join(thead.itertext()).strip():
                parents[thead].remove(thead)


class _TidySummaryExtension(Extension):
    def __init__(self, project, base_dir, filename=None):
        super().__init__()
        self.project = project
        self.base_dir = base_dir
        self.filename = filename

    def extendMarkdown(self, md):
        md.preprocessors.register(_GitHubStyleLists(md), "github_style_lists", 25)
        md.treeprocessors.register(
            _TidySummary(md, self.project, self.base_dir, self.filename), "tidy_summary", 0
        )


def render_markdown(project, path, filename=None):
    text = path.read_text(encoding="utf-8-sig")
    return markdown.markdown(
        text, extensions=["tables", _TidySummaryExtension(project, path.parent, filename)]
    )


def render_summary(project, filename):
    """HTML for projects/<project>/data_summaries/<file stem>.md, or None if there isn't one."""
    path = PROJECTS_DIR / project / SUMMARIES_FOLDER / f"{Path(filename).stem}.md"
    if not path.is_file():
        return None
    return render_markdown(project, path, filename)


@app.template_filter("file_groups")
def file_groups(paths):
    """Split a section's files into top-level files and folders, for the sidebar.

    Returns (top-level paths, [(folder, [paths in it])]), keeping list_csvs' order.
    """
    top, folders = [], {}
    for path in paths:
        folder, _, _ = path.rpartition("/")
        if folder:
            folders.setdefault(folder, []).append(path)
        else:
            top.append(path)
    return top, list(folders.items())


def list_pages(project):
    """Markdown files in the project folder, such as transformation_summary.md.

    Returns [(page name, title)], where the title is the file's first "# " heading.
    """
    pages = []
    for path in sorted((PROJECTS_DIR / project).glob("*.md"), key=lambda p: p.name.lower()):
        title = path.stem.replace("_", " ").capitalize()
        for line in path.read_text(encoding="utf-8-sig").splitlines():
            if line.startswith("# "):
                title = line[2:].strip()
                break
        pages.append((path.stem, title))
    return pages


@app.route("/")
def index():
    return render_template("index.html", projects=list_projects())


@app.route("/projects/<project>/")
@app.route("/projects/<project>/<section>/")
@app.route("/projects/<project>/<section>/<path:filename>")
def project_page(project, section="raw", filename=None):
    if project not in list_projects() or section not in SECTIONS:
        abort(404)

    section_files = {key: list_csvs(project, key) for key in SECTIONS}
    files = section_files[section]
    if filename is None and files:
        filename = files[0]
    elif filename is not None and filename not in files:
        abort(404)

    table = page_html = chart = None
    path = PROJECTS_DIR / project / section / (filename or "")
    if filename and filename.endswith(".md"):
        page_html = render_markdown(project, path)
    elif filename:
        if path.with_suffix(".png").is_file():
            chart = url_for("project_asset", project=project,
                            path=f"{section}/{Path(filename).with_suffix('.png').as_posix()}")
        header, rows = read_csv(path)
        picker = None
        if section == "solver_outputs" and Path(filename).name == INVENTORY_REPORT:
            # Pick one item-location: the chart and the table show only that one
            picker = inventory_picker(header, rows, request.args.get("at", ""))
            rows = picker["rows"]
            chart = url_for("inventory_chart", project=project, filename=filename, at=picker["at"])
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
            "args": {"at": picker["at"]} if picker else {},
            "picker": picker,
        }

    return render_template(
        "project.html",
        project=project,
        sections=SECTIONS,
        section=section,
        section_files=section_files,
        pages=list_pages(project),
        page=None,
        page_html=page_html,
        chart=chart,
        filename=filename,
        summary=render_summary(project, filename) if table else None,
        table=table,
    )


def inventory_picker(header, rows, at):
    """Item-locations in an inventory report, the one picked ("item|location"), and its rows.

    Falls back to the first item-location when `at` is missing or unknown.
    """
    item_col, location_col = header.index("item"), header.index("location")
    options = sorted({(row[item_col], row[location_col]) for row in rows})
    chosen = next((o for o in options if f"{o[0]}|{o[1]}" == at), options[0] if options else None)
    return {
        "options": [(f"{item}|{location}", f"{item} at {location}") for item, location in options],
        "at": f"{chosen[0]}|{chosen[1]}" if chosen else "",
        "rows": [row for row in rows if chosen and (row[item_col], row[location_col]) == chosen],
    }


@app.route("/projects/<project>/inventory-chart/<path:filename>")
def inventory_chart(project, filename):
    """PNG of one item-location's stock from a scenario's inventory_report.csv."""
    if (project not in list_projects() or Path(filename).name != INVENTORY_REPORT
            or filename not in list_csvs(project, "solver_outputs")):
        abort(404)
    path = PROJECTS_DIR / project / "solver_outputs" / filename
    header, rows = read_csv(path)
    picker = inventory_picker(header, rows, request.args.get("at", ""))
    item, _, location = picker["at"].partition("|")
    records = [dict(zip(header, row)) for row in picker["rows"]]
    return Response(inventory_chart_png(records, item, location), mimetype="image/png")


@app.route("/projects/<project>/files/<path:path>")
def project_asset(project, path):
    """Images used by a project's summaries, such as charts/capacity.png."""
    if project not in list_projects() or Path(path).suffix.lower() not in IMAGE_TYPES:
        abort(404)
    return send_from_directory(PROJECTS_DIR / project, path)


@app.route("/projects/<project>/pages/<page>")
def project_doc(project, page):
    """A markdown page from the project folder, such as the transformation summary."""
    if project not in list_projects():
        abort(404)
    pages = list_pages(project)
    if page not in dict(pages):
        abort(404)
    return render_template(
        "project.html",
        project=project,
        sections=SECTIONS,
        section=None,
        section_files={key: list_csvs(project, key) for key in SECTIONS},
        pages=pages,
        page=page,
        page_html=render_markdown(project, PROJECTS_DIR / project / f"{page}.md"),
        filename=None,
        chart=None,
        summary=None,
        table=None,
    )


@app.route("/projects/<project>/run", methods=["GET", "POST"])
def run_solver(project):
    """Run the allocation engine, asking before it overwrites a scenario's results."""
    if project not in list_projects():
        abort(404)
    project_dir = PROJECTS_DIR / project
    page = {
        "project": project,
        "scenario": DEFAULT_SCENARIO,
        "has_inputs": (project_dir / "solver_inputs").is_dir(),
        "confirm_overwrite": False,
        "name_problem": None,
        "input_problems": [],
        "unconstrained": False,
        "allow_late": True,
    }
    if request.method == "GET" or not page["has_inputs"]:
        return render_template("run.html", **page)

    scenario = request.form.get("scenario", "").strip()
    page["scenario"] = scenario
    page["unconstrained"] = request.form.get("unconstrained") == "yes"
    # A hidden "no" comes before the checkbox, so the last value is the checkbox's when ticked
    page["allow_late"] = (request.form.getlist("build_late") or ["yes"])[-1] == "yes"
    page["name_problem"] = check_scenario_name(scenario)
    if page["name_problem"]:
        return render_template("run.html", **page), 400

    try:
        run_project(project_dir, scenario, overwrite=request.form.get("overwrite") == "yes",
                    unconstrained=page["unconstrained"], allow_late=page["allow_late"])
    except ScenarioExists:
        page["confirm_overwrite"] = True
        return render_template("run.html", **page)
    except InputError as error:
        page["input_problems"] = error.problems
        return render_template("run.html", **page), 400

    return redirect(
        url_for(
            "project_page",
            project=project,
            section="solver_outputs",
            filename=f"{scenario}/{SCENARIO_SUMMARY}",
        )
    )


@app.errorhandler(404)
def not_found(error):
    return render_template("404.html"), 404


if __name__ == "__main__":
    app.run(debug=True)
