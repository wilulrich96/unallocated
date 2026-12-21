"""Run the solver for a project folder and save the results as a scenario."""

import re
import shutil
from pathlib import Path

from .inputs import load_inputs
from .charts import write_charts
from .outputs import build_tables, write_summary, write_tables
from .solver import solve

DEFAULT_SCENARIO = "base"
_SCENARIO_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,39}$")


class ScenarioExists(Exception):
    """The scenario already has results and overwrite wasn't confirmed."""


def check_scenario_name(name):
    """Return a problem with the name, or None if it's fine."""
    if not _SCENARIO_NAME.match(name or ""):
        return "Use 1–40 letters, numbers, dashes or underscores, starting with a letter or number."
    return None


def scenario_folder(project_dir, scenario):
    return Path(project_dir) / "solver_outputs" / scenario


def scenario_exists(project_dir, scenario):
    return scenario_folder(project_dir, scenario).is_dir()


def run_project(project_dir, scenario=DEFAULT_SCENARIO, overwrite=False, unconstrained=False,
                allow_late=True):
    """Solve projects/<name>/solver_inputs and write projects/<name>/solver_outputs/<scenario>/.

    Writes each output CSV, a PNG chart beside it, and summary.md. With unconstrained=True,
    capacity is recorded but doesn't limit production. With allow_late=False, a constrained
    run never builds after a demand's need date (ignored when unconstrained).

    Raises InputError if the inputs are wrong, ScenarioExists if the scenario has results
    and overwrite is False, and ValueError for a bad scenario name. Returns the output
    folder. Nothing is written unless the whole run succeeds.
    """
    problem = check_scenario_name(scenario)
    if problem:
        raise ValueError(problem)
    project_dir = Path(project_dir)
    target = scenario_folder(project_dir, scenario)
    if target.exists() and not overwrite:
        raise ScenarioExists(scenario)

    inputs = load_inputs(project_dir / "solver_inputs")
    tables = build_tables(solve(inputs, unconstrained, allow_late))

    # Write to a temporary folder first, then swap it in
    target.parent.mkdir(parents=True, exist_ok=True)
    staging = target.parent / f".{scenario}.tmp"
    if staging.exists():
        shutil.rmtree(staging)
    staging.mkdir()
    write_tables(tables, staging)
    write_charts(tables, staging)
    write_summary(tables, inputs, scenario, staging)
    if target.exists():
        shutil.rmtree(target)
    staging.rename(target)
    return target
