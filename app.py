from pathlib import Path

from flask import Flask, render_template

PROJECTS_DIR = Path(__file__).parent / "projects"

app = Flask(__name__)


def list_projects():
    """Each folder inside projects/ is one project."""
    return sorted(p.name for p in PROJECTS_DIR.iterdir() if p.is_dir())


@app.route("/")
def index():
    return render_template("index.html", projects=list_projects())


if __name__ == "__main__":
    app.run(debug=True)
