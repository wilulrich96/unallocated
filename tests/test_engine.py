"""Tests for the allocation engine. Run with:  python -m unittest discover tests"""

import csv
import io
import shutil
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

from allocation_engine import InputError, ScenarioExists, run_project
from allocation_engine import cli

ROOT = Path(__file__).resolve().parents[1]
TWO_STORES = ROOT / "projects" / "two_stores_inventory" / "solver_inputs"


def make_project(files):
    """A temporary project with solver_inputs/<name> for each {name: text}."""
    folder = Path(tempfile.mkdtemp())
    inputs = folder / "solver_inputs"
    inputs.mkdir()
    for name, text in files.items():
        (inputs / name).write_text(text.strip() + "\n", encoding="utf-8")
    return folder


def read(folder, name):
    with open(folder / name, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


BASE = {
    "settings.csv": "setting,value\nplan_start_date,2024-05-01",
    "item_location.csv": """
item,location,genesis,onhand_qty
A,plant,TRUE,
A,dc,FALSE,2
A,store,FALSE,1
""",
    "lanes.csv": """
item,from_location,to_location,lead_time_days
A,plant,dc,10
A,dc,store,5
""",
}


class EngineTests(unittest.TestCase):
    def tearDown(self):
        for folder in getattr(self, "folders", []):
            shutil.rmtree(folder, ignore_errors=True)

    def project(self, **overrides):
        files = dict(BASE)
        files.update({name.replace("_csv", ".csv"): text for name, text in overrides.items()})
        folder = make_project(files)
        self.folders = getattr(self, "folders", []) + [folder]
        return folder

    def test_two_stores_project(self):
        folder = make_project({p.name: p.read_text(encoding="utf-8") for p in TWO_STORES.glob("*.csv")})
        self.folders = [folder]
        out = run_project(folder)
        self.assertEqual(
            [(r["demand_id"], r["on_time_qty"], r["status"]) for r in read(out, "demand_fulfillment.csv")],
            [("D0002", "1", "on time"), ("D0003", "2", "on time")],
        )
        self.assertEqual(
            [(r["from_location"], r["to_location"], r["ship_date"], r["arrival_date"], r["qty"])
             for r in read(out, "planned_shipments.csv")],
            [("dc_1", "store_2", "2024-08-24", "2024-08-29", "2")],
        )

    def test_stock_then_each_level_upstream(self):
        folder = self.project(demand_csv="item,location,need_date,demand_qty\nA,store,2024-06-30,5")
        out = run_project(folder)
        pegs = [(r["supply_location"], r["supply_type"], r["qty"], r["route"])
                for r in read(out, "item_location_pegging.csv")]
        self.assertEqual(pegs, [
            ("store", "on hand", "1", "store"),
            ("dc", "on hand", "2", "dc > store"),
            ("plant", "production", "2", "plant > dc > store"),
        ])
        ships = [(r["from_location"], r["to_location"], r["ship_date"], r["qty"])
                 for r in read(out, "planned_shipments.csv")]
        # dc -> store carries the dc stock and the new production together
        self.assertEqual(ships, [("plant", "dc", "2024-06-15", "2"), ("dc", "store", "2024-06-25", "4")])
        # no capacity.csv, so there's no capacity output (or chart, or summary line)
        self.assertFalse((out / "capacity_utilization.csv").exists())
        self.assertFalse((out / "capacity_utilization.png").exists())
        self.assertNotIn("capacity_utilization", (out / "summary.md").read_text())

    def test_inventory_report_tracks_weekly_stock(self):
        folder = self.project(demand_csv="item,location,need_date,demand_qty\nA,store,2024-06-30,5")
        rows = read(run_project(folder), "inventory_report.csv")
        self.assertEqual(len(rows), 27)  # 3 item-locations x 9 weeks from 2024-05-01
        cols = ("week_start", "opening_qty", "produced_qty", "received_qty", "shipped_qty",
                "consumed_qty", "closing_qty")
        pick = lambda loc, week: tuple(r[c] for c in cols for r in [rows_at(loc)[week]])
        rows_at = lambda loc: [r for r in rows if r["location"] == loc]
        self.assertEqual(pick("plant", 6), ("2024-06-12", "0", "2", "0", "2", "0", "0"))
        self.assertEqual(pick("dc", 0), ("2024-05-01", "2", "0", "0", "0", "0", "2"))
        self.assertEqual(pick("dc", 7), ("2024-06-19", "2", "0", "2", "4", "0", "0"))
        self.assertEqual(pick("store", 7)[-1], "1")  # store stock waits for the need date
        self.assertEqual(pick("store", 8), ("2024-06-26", "1", "0", "4", "0", "5", "0"))
        # unlimited production has no resource, and is finished just in time to ship
        plan = read(folder / "solver_outputs" / "base", "production_plan.csv")
        self.assertEqual([(r["location"], r["resource"], r["production_end_date"], r["qty"], r["wos_qty"])
                          for r in plan], [("plant", "", "2024-06-15", "2", "0")])

    def test_lane_priority_beats_lead_time(self):
        folder = self.project(
            item_location_csv="item,location,genesis,onhand_qty\nA,fast,FALSE,5\nA,slow,FALSE,5",
            lanes_csv="""
item,from_location,to_location,lead_time_days,priority
A,fast,store,1,2
A,slow,store,9,1
""",
            demand_csv="item,location,need_date,demand_qty\nA,store,2024-06-30,7",
        )
        out = run_project(folder)
        self.assertEqual([(r["supply_location"], r["qty"]) for r in read(out, "item_location_pegging.csv")],
                         [("slow", "5"), ("fast", "2")])

    def test_late_and_unfilled(self):
        folder = self.project(
            item_location_csv="item,location,genesis,onhand_qty\nA,dc,FALSE,3",
            lanes_csv="item,from_location,to_location,lead_time_days\nA,dc,store,10",
            demand_csv="item,location,need_date,demand_qty\nA,store,2024-05-04,5",
        )
        row = read(run_project(folder), "demand_fulfillment.csv")[0]
        self.assertEqual((row["late_qty"], row["unfilled_qty"], row["max_days_late"], row["status"]),
                         ("3", "2", "7", "partly filled"))

    def test_capacity_limits_production(self):
        folder = self.project(
            item_location_csv="item,location,genesis,onhand_qty\nA,plant,TRUE,",
            lanes_csv="item,from_location,to_location,lead_time_days\nA,plant,store,0",
            capacity_csv="""
resource,date,capacity_qty
line1,2024-04-01,9
line1,2024-05-10,2
line1,2024-05-20,3
line1,2024-06-10,4
""",
            item_resource_csv="item,location,resource\nA,plant,line1",
            demand_csv="item,location,need_date,demand_qty\nA,store,2024-05-25,10",
        )
        out = run_project(folder)
        cap = [(r["resource"], r["date"], r["used_qty"], r["usable"]) for r in read(out, "capacity_utilization.csv")]
        # latest on-time capacity first, then the earliest late capacity; capacity before the start is unusable
        self.assertEqual(cap, [("line1", "2024-04-01", "0", "no"), ("line1", "2024-05-10", "2", "yes"),
                               ("line1", "2024-05-20", "3", "yes"), ("line1", "2024-06-10", "4", "yes")])
        pegs = {r["resource"] for r in read(out, "item_location_pegging.csv")}
        self.assertEqual(pegs, {"line1"})
        plan = [(r["location"], r["resource"], r["item"], r["production_end_date"], r["qty"])
                for r in read(out, "production_plan.csv")]
        self.assertEqual(plan, [("plant", "line1", "A", "2024-05-10", "2"), ("plant", "line1", "A", "2024-05-20", "3"),
                                ("plant", "line1", "A", "2024-06-10", "4")])
        row = read(out, "demand_fulfillment.csv")[0]
        self.assertEqual((row["on_time_qty"], row["late_qty"], row["unfilled_qty"]), ("5", "4", "1"))

    def test_items_share_a_resource_first_come(self):
        folder = self.project(
            item_location_csv="item,location,genesis,onhand_qty\nA,plant,TRUE,\nB,plant,TRUE,",
            lanes_csv="item,from_location,to_location,lead_time_days\nA,plant,store,0\nB,plant,store,0",
            capacity_csv="resource,date,capacity_qty\nline1,2024-06-01,10",
            item_resource_csv="item,location,resource,usage_qty\nA,plant,line1,\nB,plant,line1,2",
            demand_csv="item,location,need_date,demand_qty\nB,store,2024-06-05,4\nA,store,2024-06-10,5",
        )
        out = run_project(folder)
        filled = {r["item"]: (r["on_time_qty"], r["unfilled_qty"]) for r in read(out, "demand_fulfillment.csv")}
        # B is needed first and takes 4 x 2 = 8 of the 10; A gets the 2 that are left
        self.assertEqual(filled, {"B": ("4", "0"), "A": ("2", "3")})
        cap = read(out, "capacity_utilization.csv")[0]
        self.assertEqual((cap["used_qty"], cap["remaining_qty"], cap["utilization_pct"]), ("10", "0", "100.0"))

    def test_resources_tried_in_priority_order(self):
        folder = self.project(
            item_location_csv="item,location,genesis,onhand_qty\nA,plant,TRUE,",
            lanes_csv="item,from_location,to_location,lead_time_days\nA,plant,store,0",
            capacity_csv="""
resource,date,capacity_qty
fast,2024-06-01,3
slow,2024-06-01,10
late_line,2024-07-01,10
""",
            item_resource_csv="""
item,location,resource,usage_qty,priority
A,plant,slow,0.5,2
A,plant,fast,,1
A,plant,late_line,,1
""",
            demand_csv="item,location,need_date,demand_qty\nA,store,2024-06-10,30",
        )
        out = run_project(folder)
        used = {r["resource"]: r["used_qty"] for r in read(out, "capacity_utilization.csv")}
        # on-time capacity on any resource comes before late capacity, even at the same priority:
        # fast makes 3, slow makes 20 at 0.5 each, then late_line makes the last 7
        self.assertEqual(used, {"fast": "3", "slow": "10", "late_line": "7"})
        row = read(out, "demand_fulfillment.csv")[0]
        self.assertEqual((row["on_time_qty"], row["late_qty"]), ("23", "7"))

    def test_unconstrained_records_capacity_without_limiting(self):
        folder = self.project(
            item_location_csv="item,location,genesis,onhand_qty\nA,plant,TRUE,\nB,plant,TRUE,",
            lanes_csv="item,from_location,to_location,lead_time_days\nA,plant,store,0\nB,plant,store,0",
            capacity_csv="resource,date,capacity_qty\nline1,2024-06-01,10\nline1,2024-06-08,10",
            item_resource_csv="item,location,resource,usage_qty\nA,plant,line1,\nB,plant,line1,2",
            demand_csv="item,location,need_date,demand_qty\nB,store,2024-06-05,4\nA,store,2024-06-10,15",
        )
        out = run_project(folder, "free", unconstrained=True)
        filled = {r["item"]: (r["on_time_qty"], r["unfilled_qty"]) for r in read(out, "demand_fulfillment.csv")}
        self.assertEqual(filled, {"B": ("4", "0"), "A": ("15", "0")})
        cap = [(r["date"], r["used_qty"], r["remaining_qty"], r["over_qty"])
               for r in read(out, "capacity_utilization.csv")]
        # B (4 x 2 = 8) on 06-05 books to the 06-01 bucket; A's 15 on 06-10 to the 06-08 bucket
        self.assertEqual(cap, [("2024-06-01", "8", "2", "0"), ("2024-06-08", "15", "-5", "5")])
        metrics = {r["metric"]: r["value"] for r in read(out, "run_summary.csv")}
        self.assertEqual((metrics["capacity_mode"], metrics["capacity_over_qty"]), ("unconstrained", "5"))
        summary = (out / "summary.md").read_text(encoding="utf-8")
        self.assertIn("**Unconstrained run.**", summary)
        self.assertIn("| line1 | 20 | 23 | 115.0% | 15 on 2024-06-08 | 5 | 1 |", summary)

        constrained = run_project(folder, "limited")
        metrics = {r["metric"]: r["value"] for r in read(constrained, "run_summary.csv")}
        self.assertEqual((metrics["capacity_mode"], metrics["capacity_over_qty"]), ("constrained", "0"))
        self.assertNotIn("Unconstrained run", (constrained / "summary.md").read_text(encoding="utf-8"))

    def test_no_late_builds_leaves_demand_unfilled(self):
        folder = self.project(
            item_location_csv="item,location,genesis,onhand_qty\nA,plant,TRUE,",
            lanes_csv="item,from_location,to_location,lead_time_days\nA,plant,store,0",
            capacity_csv="resource,date,capacity_qty\nline1,2024-06-01,3\nline1,2024-06-20,10",
            item_resource_csv="item,location,resource\nA,plant,line1",
            demand_csv="item,location,need_date,demand_qty\nA,store,2024-06-10,5",
        )
        late = read(run_project(folder, "late"), "demand_fulfillment.csv")[0]
        self.assertEqual((late["on_time_qty"], late["late_qty"], late["unfilled_qty"]), ("3", "2", "0"))
        out = run_project(folder, "strict", allow_late=False)
        row = read(out, "demand_fulfillment.csv")[0]
        self.assertEqual((row["on_time_qty"], row["late_qty"], row["unfilled_qty"]), ("3", "0", "2"))
        metrics = {r["metric"]: r["value"] for r in read(out, "run_summary.csv")}
        self.assertEqual(metrics["build_late"], "not allowed")
        self.assertIn("**Building late not allowed.**", (out / "summary.md").read_text(encoding="utf-8"))
        # unconstrained runs ignore it
        free = run_project(folder, "free", unconstrained=True, allow_late=False)
        metrics = {r["metric"]: r["value"] for r in read(free, "run_summary.csv")}
        self.assertEqual((metrics["build_late"], metrics["units_unfilled"]), ("n/a", "0"))

    def test_wos_targets_planned_like_demand(self):
        folder = self.project(
            item_location_csv="item,location,genesis,onhand_qty\nA,plant,TRUE,\nA,dc,FALSE,",
            lanes_csv="item,from_location,to_location,lead_time_days\nA,plant,dc,0\nA,dc,store,2",
            demand_csv="""
item,location,need_date,demand_qty
A,store,2024-04-20,7
A,store,2024-06-03,10
A,store,2024-06-10,10
A,store,2024-06-17,10
A,store,2024-06-20,5
""",
            wos_csv="item,location,date,wos\nA,dc,2024-06-03,1\nA,dc,2024-06-10,2\nA,dc,2024-06-17,0",
        )
        out = run_project(folder)
        targets = [(r["date"], r["target_qty"], r["wos_demand_qty"], r["released_qty"], r["held_qty"])
                   for r in read(out, "wos_targets.csv")]
        # Sized from need dates: units leave dc 2 days before they're needed at the store
        # (06-01, 06-08, 06-15, 06-18). A target covers the weeks after its own week, and the
        # past-due line (04-20) isn't counted.
        #   06-03, 1 week:  leaving 06-10 to 06-16 -> the 06-17 line, 10
        #   06-10, 2 weeks: leaving 06-17 to 06-30 -> the 06-20 line, 5
        #   06-17, 0 weeks: nothing
        self.assertEqual(targets, [("2024-06-03", "10", "10", "0", "10"),
                                   ("2024-06-10", "5", "0", "5", "5"),
                                   ("2024-06-17", "0", "0", "5", "0")])
        wos = [(r["need_date"], r["demand_qty"], r["status"])
               for r in read(out, "demand_fulfillment.csv") if r["demand_id"] == "WOS"]
        self.assertEqual(wos, [("2024-06-03", "10", "on time")])
        pegs = read(out, "item_location_pegging.csv")
        supply = lambda need: sorted((r["supply_type"], r["qty"]) for r in pegs if r["need_date"] == need
                                     and r["demand_id"] != "WOS")
        self.assertEqual(supply("2024-06-17"), [("WOS stock", "5"), ("production", "5")])  # released 06-10
        self.assertEqual(supply("2024-06-20"), [("WOS stock", "5")])  # released 06-17
        metrics = {r["metric"]: r["value"] for r in read(out, "run_summary.csv")}
        self.assertEqual((metrics["demand_units"], metrics["wos_units"], metrics["wos_units_released"]),
                         ("42", "10", "10"))
        self.assertTrue((out / "wos_targets.png").exists())
        summary = (out / "summary.md").read_text(encoding="utf-8")
        self.assertIn("## Weeks of supply", summary)
        self.assertIn("| on time | 4 | 35 |", summary)  # real demand only
        self.assertIn("| late | 1 | 7 |", summary)

    def test_capacity_needs_its_mapping(self):
        folder = self.project(demand_csv="item,location,need_date,demand_qty\nA,store,2024-06-30,1",
                              capacity_csv="resource,date,capacity_qty\nline1,2024-06-01,5")
        with self.assertRaises(InputError) as caught:
            run_project(folder)
        self.assertIn("capacity.csv: needs item_resource.csv too", str(caught.exception))
        folder = self.project(demand_csv="item,location,need_date,demand_qty\nA,store,2024-06-30,1",
                              capacity_csv="resource,date,capacity_qty\nline1,2024-06-01,5",
                              item_resource_csv="item,location,resource,usage_qty\nA,plant,line2,0")
        with self.assertRaises(InputError) as caught:
            run_project(folder)
        text = str(caught.exception)
        self.assertIn("item_resource.csv line 2: usage_qty must be a number more than 0", text)
        self.assertIn("item_resource.csv line 2: resource 'line2' has no capacity in capacity.csv", text)

    def test_loops_in_lanes_do_not_hang(self):
        folder = self.project(
            item_location_csv="item,location,genesis,onhand_qty\nA,a,FALSE,0\nA,b,FALSE,1",
            lanes_csv="item,from_location,to_location,lead_time_days\nA,a,b,1\nA,b,a,1\nA,a,store,1\nA,b,store,1",
            demand_csv="item,location,need_date,demand_qty\nA,store,2024-06-30,3",
        )
        row = read(run_project(folder), "demand_fulfillment.csv")[0]
        self.assertEqual((row["on_time_qty"], row["unfilled_qty"]), ("1", "2"))

    def test_same_inputs_give_identical_files(self):
        folder = self.project(demand_csv="""
item,location,need_date,demand_qty
A,store,7/30/2024,2
A,store,2024-06-30,4
A,dc,2024-06-30,1
""")
        first = {p.name: p.read_bytes() for p in run_project(folder, "one").iterdir()}
        second = {p.name: p.read_bytes() for p in run_project(folder, "one", overwrite=True).iterdir()}
        self.assertEqual(first, second)
        self.assertEqual(sorted(first), [
            "demand_fulfillment.csv",
            "demand_fulfillment.png", "inventory_report.csv", "item_location_pegging.csv", "item_location_pegging.png",
            "planned_shipments.csv", "planned_shipments.png", "production_plan.csv", "production_plan.png", "run_summary.csv", "run_summary.png",
            "summary.md"])

    def test_bad_inputs_list_every_problem(self):
        folder = self.project(
            settings_csv="setting,value\nplan_start_date,2024-13-01\ncolour,red",
            demand_csv="item,location,need_date,demand_qty,notes\nA,store,2024-06-30,1,x",
            capacity_csv="resource,date,capacity_qty\nline1,2024-06-01,5",
            item_resource_csv="item,location,resource\nA,dc,line1",
            wos_csv="item,location,date,wos\nA,nowhere,2024-06-03,2",
        )
        with self.assertRaises(InputError) as caught:
            run_project(folder)
        text = "\n".join(caught.exception.problems)
        self.assertIn("settings.csv line 2: value must be a date", text)
        self.assertIn("settings.csv line 3: unknown setting 'colour'", text)
        self.assertIn("demand.csv: unknown column(s): notes", text)
        self.assertIn("item_resource.csv line 2: dc isn't a genesis location for A", text)
        self.assertIn("wos.csv line 2: A at nowhere isn't listed in item_location.csv", text)
        self.assertFalse((folder / "solver_outputs").exists(), "nothing is written when inputs are bad")

    def test_missing_file(self):
        folder = self.project()
        with self.assertRaises(InputError) as caught:
            run_project(folder)
        self.assertEqual(caught.exception.problems, ["missing required file: demand.csv"])

    def test_lanes_are_optional(self):
        folder = self.project(demand_csv="item,location,need_date,demand_qty\nA,plant,2024-06-30,3\nA,store,2024-06-30,1")
        (folder / "solver_inputs" / "lanes.csv").unlink()
        rows = read(run_project(folder), "demand_fulfillment.csv")
        # the plant makes its own demand; the store has 1 on hand and nothing can ship to it
        self.assertEqual([(r["location"], r["on_time_qty"], r["unfilled_qty"]) for r in rows],
                         [("plant", "3", "0"), ("store", "1", "0")])
        self.assertEqual(read(run_project(folder, "again"), "planned_shipments.csv"), [])

    def test_existing_scenario_needs_overwrite(self):
        folder = self.project(demand_csv="item,location,need_date,demand_qty\nA,store,2024-06-30,1")
        run_project(folder)
        (folder / "solver_outputs" / "base" / "old_file.csv").write_text("x\n")
        with self.assertRaises(ScenarioExists):
            run_project(folder)
        out = run_project(folder, overwrite=True)
        self.assertFalse((out / "old_file.csv").exists(), "overwrite replaces the whole scenario")

    def test_cli_asks_before_overwriting(self):
        folder = self.project(demand_csv="item,location,need_date,demand_qty\nA,store,2024-06-30,1")
        self.assertEqual(cli.main(["run", str(folder)]), 0)
        with mock.patch.object(sys.stdin, "isatty", return_value=True), \
                mock.patch("builtins.input", side_effect=["n", "bad name!", "second"]), \
                redirect_stdout(io.StringIO()) as shown:
            self.assertEqual(cli.main(["run", str(folder)]), 0)
        self.assertIn("Saved scenario 'second'", shown.getvalue())
        with mock.patch.object(sys.stdin, "isatty", return_value=False), redirect_stderr(io.StringIO()):
            self.assertEqual(cli.main(["run", str(folder)]), 2)


class WebTests(unittest.TestCase):
    def setUp(self):
        sys.path.insert(0, str(ROOT))
        import app as web

        self.projects = Path(tempfile.mkdtemp())
        files = dict(BASE)
        files["demand.csv"] = "item,location,need_date,demand_qty\nA,store,2024-06-30,1"
        demo = make_project(files)
        shutil.move(str(demo), self.projects / "demo")
        self.patch = mock.patch.object(web, "PROJECTS_DIR", self.projects)
        self.patch.start()
        self.client = web.app.test_client()

    def tearDown(self):
        self.patch.stop()
        shutil.rmtree(self.projects, ignore_errors=True)

    def test_project_markdown_pages(self):
        (self.projects / "demo" / "transformation_summary.md").write_text("# How we got here\n\n- a\n- b\n")
        page = self.client.get("/projects/demo/raw/").get_data(as_text=True)
        self.assertRegex(page, r'href="/projects/demo/pages/transformation_summary"\s*>How we got here</a>')
        doc = self.client.get("/projects/demo/pages/transformation_summary").get_data(as_text=True)
        self.assertIn("<h1>How we got here</h1>", doc)
        self.assertIn("<li>a</li>", doc)
        self.assertEqual(self.client.get("/projects/demo/pages/missing").status_code, 404)

    def test_run_button_flow(self):
        page = self.client.get("/projects/demo/raw/").get_data(as_text=True)
        self.assertIn('href="/projects/demo/run"', page)

        first = self.client.post("/projects/demo/run", data={"scenario": "base"})
        self.assertEqual(first.headers["Location"], "/projects/demo/solver_outputs/base/summary.md")
        outputs = self.client.get(first.headers["Location"]).get_data(as_text=True)
        self.assertIn('data-group="demo/solver_outputs/base"', outputs)
        self.assertIn('<span class="group-name">base</span>', outputs)
        self.assertRegex(outputs, r'data-group="demo/solver_outputs/base"\s+data-current="true"')
        self.assertIn('href="/projects/demo/solver_outputs/base/planned_shipments.csv"', outputs)
        self.assertIn("<h1>Scenario summary: base</h1>", outputs)
        self.assertIn('src="/projects/demo/files/solver_outputs/base/run_summary.png"', outputs)
        table = self.client.get("/projects/demo/solver_outputs/base/planned_shipments.csv").get_data(as_text=True)
        self.assertIn('src="/projects/demo/files/solver_outputs/base/planned_shipments.png"', table)
        chart = self.client.get("/projects/demo/files/solver_outputs/base/planned_shipments.png")
        self.assertEqual(chart.data[:4], b"\x89PNG")
        chart.close()

        again = self.client.post("/projects/demo/run", data={"scenario": "base"}).get_data(as_text=True)
        self.assertIn("already has results. Overwrite them?", again)
        confirmed = self.client.post("/projects/demo/run", data={"scenario": "base", "overwrite": "yes"})
        self.assertEqual(confirmed.status_code, 302)

        page = self.client.get("/projects/demo/run").get_data(as_text=True)
        self.assertIn('name="unconstrained" value="yes"', page)
        free = self.client.post("/projects/demo/run", data={"scenario": "free", "unconstrained": "yes"})
        self.assertEqual(free.status_code, 302)
        metrics = read(self.projects / "demo" / "solver_outputs" / "free", "run_summary.csv")
        self.assertIn({"metric": "capacity_mode", "value": "unconstrained"}, metrics)
        again = self.client.post("/projects/demo/run", data={"scenario": "free", "unconstrained": "yes"})
        self.assertEqual(again.get_data(as_text=True).count('name="unconstrained" value="yes"'), 2)

        strict = self.client.post("/projects/demo/run", data={"scenario": "strict", "build_late": ["no"]})
        self.assertEqual(strict.status_code, 302)
        metrics = read(self.projects / "demo" / "solver_outputs" / "strict", "run_summary.csv")
        self.assertIn({"metric": "build_late", "value": "not allowed"}, metrics)
        ticked = self.client.post("/projects/demo/run", data={"scenario": "ticked", "build_late": ["no", "yes"]})
        self.assertEqual(ticked.status_code, 302)
        metrics = read(self.projects / "demo" / "solver_outputs" / "ticked", "run_summary.csv")
        self.assertIn({"metric": "build_late", "value": "allowed"}, metrics)

        inventory = self.client.get("/projects/demo/solver_outputs/base/inventory_report.csv?at=A|dc")
        html = inventory.get_data(as_text=True)
        self.assertIn('<option value="A|dc" selected>A at dc</option>', html)
        self.assertIn('src="/projects/demo/inventory-chart/base/inventory_report.csv?at=A%7Cdc"', html)
        self.assertNotIn("<td>store</td>", html)  # the table only shows the chosen item-location
        chart = self.client.get("/projects/demo/inventory-chart/base/inventory_report.csv?at=A|dc")
        self.assertEqual((chart.mimetype, chart.data[:4]), ("image/png", b"\x89PNG"))
        self.assertEqual(self.client.get("/projects/demo/inventory-chart/base/run_summary.csv").status_code, 404)

        bad = self.client.post("/projects/demo/run", data={"scenario": "no spaces"})
        self.assertEqual(bad.status_code, 400)

        (self.projects / "demo" / "solver_inputs" / "settings.csv").write_text("setting,value\n")
        broken = self.client.post("/projects/demo/run", data={"scenario": "other"})
        self.assertEqual(broken.status_code, 400)
        self.assertIn("plan_start_date is required", broken.get_data(as_text=True))


if __name__ == "__main__":
    unittest.main()
