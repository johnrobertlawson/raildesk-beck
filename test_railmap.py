import json
import math
import tempfile
import unittest
from pathlib import Path

from railmap import ROOT, build, load, normalize_project, snap_octilinear, unpack


class ProjectTests(unittest.TestCase):
    def test_roundtrip_strathclyde(self):
        project = load(ROOT / "web/strathclyde.json")
        with tempfile.TemporaryDirectory() as tmp:
            unpack(project, tmp)
            rebuilt = build(tmp)
        self.assertEqual(project, rebuilt)

    def test_roundtrip_tyne_wear_tees(self):
        project = load(ROOT / "web/tyne-wear-tees.json")
        with tempfile.TemporaryDirectory() as tmp:
            unpack(project, tmp)
            rebuilt = build(tmp)
        self.assertEqual(project, rebuilt)

    def test_roundtrip_tyne_wear_tees_2050(self):
        project = load(ROOT / "web/tyne-wear-tees-2050.json")
        with tempfile.TemporaryDirectory() as tmp:
            unpack(project, tmp)
            rebuilt = build(tmp)
        self.assertEqual(project, rebuilt)

    def test_roundtrip_greater_manchester(self):
        project = load(ROOT / "web/greater-manchester.json")
        with tempfile.TemporaryDirectory() as tmp:
            unpack(project, tmp)
            rebuilt = build(tmp)
        self.assertEqual(project, rebuilt)

    def test_roundtrip_okc_norman(self):
        for rel in ("web/okc-norman-past.json", "web/okc-norman.json", "web/okc-norman-2060.json"):
            project = load(ROOT / rel)
            with tempfile.TemporaryDirectory() as tmp:
                unpack(project, tmp)
                rebuilt = build(tmp)
            self.assertEqual(project, rebuilt)

    def test_examples_strictly_octilinear(self):
        for rel in (
            "web/strathclyde.json",
            "web/tyne-wear-tees.json",
            "web/tyne-wear-tees-2050.json",
            "web/greater-manchester.json",
            "web/okc-norman-past.json",
            "web/okc-norman.json",
            "web/okc-norman-2060.json",
        ):
            project = load(ROOT / rel)
            stations = project["stations"]
            for route in project["routes"]:
                stops = route["stops"]
                for a_id, b_id in zip(stops, stops[1:]):
                    a, b = stations[a_id], stations[b_id]
                    dx, dy = abs(b["x"] - a["x"]), abs(b["y"] - a["y"])
                    self.assertTrue(
                        dx == 0 or dy == 0 or dx == dy,
                        f"{rel} {route['line']} {a_id}->{b_id} not octilinear: dx={dx}, dy={dy}",
                    )

    def test_geography_branch_ports_badges_and_limited(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            (folder / "stations.csv").write_text(
                "station_id,name,lat,lon,x,y,kind,label,limited,closed,badges\n"
                'a,"Quay, West",55,-4,,,ring,W,,,ferry\n'
                "b,Airport Junction,55,-3,,,ring,N,,,airport|rail\n"
                "c,Harbour,54,-3,,,auto,E,true,,ferry\n"
                "d,Dunes,54,-4,,,auto,S,,true,\n",
                encoding="utf-8",
            )
            (folder / "routes.txt").write_text(
                "Sea | #15659b | open : a > b > c\n"
                "Sea | #15659b | limited : b > d\n",
                encoding="utf-8",
            )
            (folder / "links.txt").write_text("c > d | walk\n", encoding="utf-8")
            (folder / "metadata.json").write_text(
                json.dumps({
                    "title": "Coast Study",
                    "orientation": "square",
                    "water": [{"id": "bay", "kind": "river", "width": 20, "points": [[0, 0], [100, 0]]}],
                    "boundaries": [{"id": "county", "points": [[50, -50], [50, 50]], "labels": [{"text": "NORTH", "x": 20, "y": -20}]}],
                }),
                encoding="utf-8",
            )

            project = build(folder)
            self.assertLess(project["stations"]["a"]["x"], project["stations"]["b"]["x"])
            self.assertEqual(project["stations"]["a"]["name"], "Quay, West")
            self.assertEqual(project["stations"]["b"]["badges"], ["airport", "rail"])
            self.assertTrue(project["stations"]["c"].get("limited"))
            self.assertTrue(project["stations"]["d"].get("closed"))
            self.assertEqual(project["orientation"], "square")
            self.assertEqual(project["links"], [["c", "d", "walk"]])
            self.assertEqual(len(project["water"]), 1)
            self.assertEqual(len(project["boundaries"]), 1)

            # Verify full roundtrip with badges, limited, and water
            with tempfile.TemporaryDirectory() as tmp2:
                unpack(project, tmp2)
                rebuilt = build(tmp2)
            self.assertEqual(project, rebuilt)

            # Strict CSV catches missing station references
            (folder / "routes.txt").write_text("Sea : a > missing\n", encoding="utf-8")
            with self.assertRaises(ValueError):
                build(folder)

    def test_quick_inferred_stations(self):
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "routes.txt").write_text(
                "Blue : A > B > C\nGreen : A > B > D\n",
                encoding="utf-8",
            )
            project = build(tmp)
            self.assertEqual(len(project["stations"]), 4)
            self.assertNotEqual(project["stations"]["C"]["y"], project["stations"]["D"]["y"])

    def test_octilinear_snap(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            (folder / "stations.csv").write_text(
                "station_id,name,lat,lon\n"
                "s1,West,55.86,-4.35\n"
                "s2,Mid,55.862,-4.28\n"
                "s3,East,55.861,-4.21\n"
                "s4,South,55.81,-4.212\n",
                encoding="utf-8",
            )
            (folder / "routes.txt").write_text("Main | #1665ab | open : s1 > s2 > s3 > s4\n", encoding="utf-8")
            raw_proj = build(folder)
            snapped = snap_octilinear(raw_proj, grid=20)
            for s in snapped["stations"].values():
                self.assertEqual(s["x"] % 20, 0)
                self.assertEqual(s["y"] % 20, 0)
            # s1 -> s2 -> s3 should snap horizontal (equal y)
            self.assertEqual(snapped["stations"]["s1"]["y"], snapped["stations"]["s2"]["y"])
            self.assertEqual(snapped["stations"]["s2"]["y"], snapped["stations"]["s3"]["y"])
            # s3 -> s4 should snap vertical (equal x)
            self.assertEqual(snapped["stations"]["s3"]["x"], snapped["stations"]["s4"]["x"])

    def test_validation_rejects_bad_badge(self):
        with self.assertRaises(ValueError):
            normalize_project({
                "version": 1,
                "title": "Bad",
                "stations": {
                    "a": {"id": "a", "name": "A", "x": 0, "y": 0, "badges": ["spaceship"]},
                    "b": {"id": "b", "name": "B", "x": 50, "y": 0},
                },
                "lines": {"L": {"name": "Line", "color": "#112233"}},
                "routes": [{"line": "L", "stops": ["a", "b"]}],
            })


if __name__ == "__main__":
    unittest.main()
