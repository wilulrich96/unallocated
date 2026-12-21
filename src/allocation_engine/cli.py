"""Command line: allocation-engine run projects/two_stores_inventory"""

import argparse
import sys
from pathlib import Path

from .engine import (
    DEFAULT_SCENARIO,
    ScenarioExists,
    check_scenario_name,
    run_project,
    scenario_exists,
)
from .inputs import InputError


def _ask_scenario(project_dir, scenario):
    """Ask whether to overwrite; if not, ask for a new name. Returns (scenario, overwrite)."""
    while True:
        answer = input(f"Scenario '{scenario}' already has results. Overwrite them? [y/N] ")
        if answer.strip().lower() in ("y", "yes"):
            return scenario, True
        while True:
            scenario = input("Name for the new scenario: ").strip()
            problem = check_scenario_name(scenario)
            if not problem:
                break
            print(problem)
        if not scenario_exists(project_dir, scenario):
            return scenario, False


def main(argv=None):
    parser = argparse.ArgumentParser(
        prog="allocation-engine",
        description="Allocate demand to supply for a project and save the results.",
    )
    commands = parser.add_subparsers(dest="command", required=True)
    run = commands.add_parser("run", help="run the solver for one project")
    run.add_argument("project", help="project folder, e.g. projects/two_stores_inventory")
    run.add_argument("--scenario", default=DEFAULT_SCENARIO,
                     help=f"name for this run's results (default: {DEFAULT_SCENARIO})")
    run.add_argument("--overwrite", action="store_true",
                     help="replace the scenario's results without asking")
    run.add_argument("--unconstrained", action="store_true",
                     help="record capacity use but don't let capacity limit production")
    run.add_argument("--no-build-late", dest="allow_late", action="store_false",
                     help="constrained runs only: never build after the need date, so demand "
                          "capacity can't meet in time is unfilled")
    args = parser.parse_args(argv)

    project_dir = Path(args.project)
    if not project_dir.is_dir():
        parser.error(f"no project folder at {project_dir}")
    problem = check_scenario_name(args.scenario)
    if problem:
        parser.error(f"bad scenario name {args.scenario!r}: {problem}")

    scenario, overwrite = args.scenario, args.overwrite
    if scenario_exists(project_dir, scenario) and not overwrite:
        if not sys.stdin.isatty():
            print(
                f"Scenario '{scenario}' already has results. "
                "Pass --overwrite to replace them, or --scenario NAME to save a new one.",
                file=sys.stderr,
            )
            return 2
        try:
            scenario, overwrite = _ask_scenario(project_dir, scenario)
        except (EOFError, KeyboardInterrupt):
            print("\nNo answer, so nothing was run.", file=sys.stderr)
            return 2

    try:
        if args.unconstrained and not args.allow_late:
            print("Note: --no-build-late is ignored in an unconstrained run.", file=sys.stderr)
        folder = run_project(project_dir, scenario, overwrite=overwrite,
                             unconstrained=args.unconstrained, allow_late=args.allow_late)
    except InputError as error:
        print(f"The solver inputs have {len(error.problems)} problem(s):", file=sys.stderr)
        for line in error.problems:
            print(f"  - {line}", file=sys.stderr)
        return 1
    except ScenarioExists:
        print(f"Scenario '{scenario}' already has results.", file=sys.stderr)
        return 2

    print(f"Saved scenario '{scenario}' to {folder}")
    with open(folder / "run_summary.csv", encoding="utf-8") as f:
        next(f)
        for line in f:
            metric, value = line.rstrip("\n").split(",", 1)
            print(f"  {metric}: {value}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
