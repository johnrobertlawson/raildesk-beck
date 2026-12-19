#!/usr/bin/env python3
"""Raildesk local schematic editor, source-file compiler, octilinear layout helper, and renderer.

Requires Python 3.10+ (standard library only for editing, building, unpacking, and macOS native rendering).
"""
from __future__ import annotations

import argparse
import csv
import functools
import json
import math
import re
import subprocess
import sys
import threading
import webbrowser
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent
WEB = ROOT / "web"

CSV_FIELDS = [
    "station_id",
    "name",
    "lat",
    "lon",
    "x",
    "y",
    "kind",
    "label",
    "limited",
    "closed",
    "proposed",
    "badges",
]

VALID_KINDS = {"auto", "ring", "arrow", "via"}
VALID_LABELS = {"auto", "N", "S", "E", "W", "NE", "NW", "SE", "SW"}
VALID_STATUSES = {"open", "vision", "limited", "proposal"}
VALID_LINE_STYLES = {"solid", "double", "triple", "brt", "freight"}
VALID_ORIENTATIONS = {"landscape", "portrait", "square", "auto"}
VALID_LINKS = {"internal", "walk"}
VALID_BADGES = {"airport", "ferry", "rail", "subway"}
HEX_COLOR_RE = re.compile(r"^#[\da-fA-F]{6}$")


def write_json(path: str | Path, obj: dict[str, Any]) -> None:
    """Write formatted UTF-8 JSON with trailing newline."""
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(obj, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def load(path: str | Path) -> dict[str, Any]:
    """Load a Raildesk JSON project file and normalize defaults."""
    data = json.loads(Path(path).read_text(encoding="utf-8-sig"))
    return normalize_project(data)


def parse_bool(value: Any) -> bool:
    """Parse truthy CSV/JSON values."""
    if isinstance(value, bool):
        return value
    return str(value or "").strip().lower() in {"1", "true", "yes", "y", "dagger", "+"}


def parse_badges(value: Any) -> list[str]:
    """Parse badge identifiers from list or delimited string."""
    if not value:
        return []
    if isinstance(value, list):
        raw = [str(x).strip().lower() for x in value]
    else:
        raw = [x.strip().lower() for x in re.split(r"[|,\s]+", str(value)) if x.strip()]
    seen: list[str] = []
    for badge in raw:
        if badge not in VALID_BADGES:
            raise ValueError(f"Unknown transport badge: {badge!r}")
        if badge not in seen:
            seen.append(badge)
    return seen


def normalize_station(station_id: str, raw: dict[str, Any]) -> dict[str, Any]:
    """Normalize a station record to canonical schema fields."""
    kind = (raw.get("kind") or "auto").strip()
    label = (raw.get("label") or "auto").strip()
    if kind not in VALID_KINDS:
        raise ValueError(f"Invalid station kind {kind!r} for {station_id}")
    if label not in VALID_LABELS:
        raise ValueError(f"Invalid label side {label!r} for {station_id}")

    record: dict[str, Any] = {
        "id": station_id,
        "name": str(raw.get("name", station_id)),
        "kind": kind,
        "label": label,
    }
    for coord in ("lat", "lon", "x", "y"):
        val = raw.get(coord)
        if val is not None and val != "":
            num = float(val)
            if not math.isfinite(num):
                raise ValueError(f"Non-finite {coord} for station {station_id}")
            if coord in ("x", "y") and num.is_integer():
                record[coord] = int(num)
            else:
                record[coord] = num

    if parse_bool(raw.get("limited")):
        record["limited"] = True

    if parse_bool(raw.get("closed")):
        record["closed"] = True

    if parse_bool(raw.get("proposed")):
        record["proposed"] = True

    badges = parse_badges(raw.get("badges"))
    if badges:
        record["badges"] = badges

    return record


def normalize_project(project: dict[str, Any]) -> dict[str, Any]:
    """Validate and normalize an in-memory project dictionary."""
    if not isinstance(project, dict) or project.get("version") != 1:
        raise ValueError("Expected a version 1 Raildesk project.")
    title = str(project.get("title") or "").strip()
    if not title:
        raise ValueError("Project requires a non-empty title.")
    routes_in = project.get("routes")
    if not isinstance(routes_in, list) or not routes_in:
        raise ValueError("Project requires at least one route.")

    stations: dict[str, dict[str, Any]] = {}
    for sid, sraw in (project.get("stations") or {}).items():
        if sraw.get("id", sid) != sid:
            raise ValueError(f"Mismatched station key {sid!r} vs id {sraw.get('id')!r}")
        stations[sid] = normalize_station(sid, sraw)
        if "x" not in stations[sid] or "y" not in stations[sid]:
            raise ValueError(f"Station {sid!r} is missing x/y coordinates.")

    lines: dict[str, dict[str, str]] = {}
    for lid, lraw in (project.get("lines") or {}).items():
        color = str(lraw.get("color") or "").strip()
        if not HEX_COLOR_RE.fullmatch(color):
            raise ValueError(f"Invalid #rrggbb colour {color!r} on line {lid!r}")
        style = str(lraw.get("style") or "solid").strip().lower()
        if style not in VALID_LINE_STYLES:
            raise ValueError(f"Invalid line style {style!r} on line {lid!r}")
        entry: dict[str, str] = {"name": str(lraw.get("name") or lid), "color": color.lower()}
        if style != "solid":
            entry["style"] = style
        note = str(lraw.get("note") or "").strip()
        if note:
            entry["note"] = note
            note_color = str(lraw.get("noteColor") or "").strip()
            if note_color and HEX_COLOR_RE.fullmatch(note_color):
                entry["noteColor"] = note_color.lower()
        lines[lid] = entry

    routes: list[dict[str, Any]] = []
    for r in routes_in:
        lid = r.get("line")
        status = r.get("status") or "open"
        stops = list(r.get("stops") or [])
        skip = list(r.get("skip") or [])
        if lid not in lines:
            raise ValueError(f"Route references undefined line {lid!r}")
        if status not in VALID_STATUSES:
            raise ValueError(f"Invalid route status {status!r}")
        if len(stops) < 2:
            raise ValueError(f"Route on line {lid!r} needs at least 2 stops")
        for sid in stops:
            if sid not in stations:
                raise ValueError(f"Route on line {lid!r} references missing station {sid!r}")
        routes.append({"line": lid, "stops": stops, "skip": skip, "status": status})

    links: list[list[str]] = []
    for link in project.get("links") or []:
        if not isinstance(link, (list, tuple)) or len(link) != 3:
            raise ValueError(f"Invalid link entry: {link!r}")
        a, b, kind = str(link[0]).strip(), str(link[1]).strip(), str(link[2]).strip()
        if a == b or a not in stations or b not in stations or kind not in VALID_LINKS:
            raise ValueError(f"Invalid interchange link: {link!r}")
        links.append([a, b, kind])

    result: dict[str, Any] = {
        "version": 1,
        "title": title,
        "subtitle": str(project.get("subtitle") or "Custom network  /  schematic study"),
        "stations": stations,
        "lines": lines,
        "routes": routes,
        "links": links,
    }
    if "orientation" in project and project["orientation"] is not None:
        ori = str(project["orientation"]).strip().lower()
        if ori not in VALID_ORIENTATIONS:
            raise ValueError(f"Invalid page orientation: {ori!r}")
        if ori != "landscape":
            result["orientation"] = ori
    for extra_key in ("water", "boundaries", "sources", "notes"):
        if extra_key in project and project[extra_key] is not None:
            result[extra_key] = project[extra_key]
    for key, val in project.items():
        if key not in result and key != "orientation":
            result[key] = val
    return result


def unpack(project: dict[str, Any], folder: str | Path) -> None:
    """Unpack a project dict into editable stations.csv, routes.txt, links.txt, and metadata.json."""
    project = normalize_project(project)
    out_dir = Path(folder)
    out_dir.mkdir(exist_ok=True, parents=True)

    with (out_dir / "stations.csv").open("w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        writer.writerow(CSV_FIELDS)
        for sid, station in project["stations"].items():
            row = [
                sid,
                station.get("name", ""),
                station.get("lat", ""),
                station.get("lon", ""),
                station.get("x", ""),
                station.get("y", ""),
                station.get("kind", "auto"),
                station.get("label", "auto"),
                "true" if station.get("limited") else "",
                "true" if station.get("closed") else "",
                "true" if station.get("proposed") else "",
                "|".join(station.get("badges", [])),
            ]
            writer.writerow(row)

    route_lines: list[str] = []
    for route in project["routes"]:
        line = project["lines"][route["line"]]
        parts = [route["line"], line["name"], line["color"], route.get("status", "open")]
        if line.get("style") and line.get("style") != "solid":
            parts.append(line["style"])
        header = " | ".join(parts)
        skip_set = set(route.get("skip") or [])
        stops_str = " > ".join(("~" if sid in skip_set else "") + sid for sid in route["stops"])
        route_lines.append(f"{header} : {stops_str}")
    (out_dir / "routes.txt").write_text("\n".join(route_lines) + "\n", encoding="utf-8")

    links_str = "".join(f"{a} > {b} | {kind}\n" for a, b, kind in project.get("links", []))
    (out_dir / "links.txt").write_text(links_str, encoding="utf-8")

    core_keys = {"stations", "lines", "routes", "links"}
    metadata = {k: v for k, v in project.items() if k not in core_keys}
    line_notes = {
        lid: {k: v for k, v in ldef.items() if k in ("note", "noteColor")}
        for lid, ldef in project.get("lines", {}).items()
        if ldef.get("note")
    }
    if line_notes:
        metadata["lineNotes"] = line_notes
    write_json(out_dir / "metadata.json", metadata)


def build(folder: str | Path) -> dict[str, Any]:
    """Compile stations.csv, routes.txt, links.txt, and metadata.json into a validated project dict."""
    src_dir = Path(folder)
    meta_path = src_dir / "metadata.json"
    project: dict[str, Any] = json.loads(meta_path.read_text(encoding="utf-8-sig")) if meta_path.exists() else {}

    project.setdefault("title", src_dir.name)
    project.setdefault("subtitle", "Custom network  /  schematic study")
    project["version"] = 1
    meta_line_notes = project.pop("lineNotes", None) or {}

    stations: dict[str, dict[str, Any]] = {}
    lines: dict[str, dict[str, str]] = {}
    routes: list[dict[str, Any]] = []
    links: list[list[str]] = []

    csv_path = src_dir / "stations.csv"
    if csv_path.exists():
        with csv_path.open(encoding="utf-8-sig", newline="") as fh:
            for row in csv.DictReader(fh):
                sid = (row.get("station_id") or row.get("id") or "").strip()
                if not sid or sid in stations:
                    raise ValueError(f"Missing or duplicate station ID: {sid!r}")
                raw_station: dict[str, Any] = {
                    "id": sid,
                    "name": row.get("name") if row.get("name") is not None else sid,
                    "kind": (row.get("kind") or "auto").strip(),
                    "label": (row.get("label") or "auto").strip(),
                    "limited": row.get("limited", ""),
                    "closed": row.get("closed", ""),
                    "proposed": row.get("proposed", ""),
                    "badges": row.get("badges", ""),
                }
                for coord in ("lat", "lon", "x", "y"):
                    if row.get(coord):
                        raw_station[coord] = float(row[coord])
                stations[sid] = normalize_station(sid, raw_station)

    strict_stations = bool(stations)
    routes_path = src_dir / "routes.txt"
    if not routes_path.exists():
        raise ValueError(f"Missing routes.txt in {src_dir}")

    for raw_line in routes_path.read_text(encoding="utf-8-sig").splitlines():
        stripped = raw_line.strip()
        if not stripped or stripped.startswith("//") or stripped.startswith("#"):
            continue
        if ":" not in stripped:
            raise ValueError(f"Missing ':' separator in route: {raw_line}")
        header, body = stripped.split(":", 1)
        spec = [part.strip() for part in header.split("|")]
        if len(spec) == 5:
            lid, name, color, status, style = spec
        elif len(spec) == 4:
            lid, name, color, status = spec
            style = "solid"
        elif 1 <= len(spec) <= 3:
            lid = name = spec[0]
            color = spec[1] if len(spec) > 1 else "#17678a"
            status = spec[2] if len(spec) > 2 else "open"
            style = "solid"
        else:
            raise ValueError(f"Bad route header: {header}")

        color = color.lower()
        style = style.lower()
        if not lid or not HEX_COLOR_RE.fullmatch(color) or status not in VALID_STATUSES or style not in VALID_LINE_STYLES:
            raise ValueError(f"Bad colour, status, or style in route header: {header}")
        line_def: dict[str, str] = {"name": name, "color": color}
        if style != "solid":
            line_def["style"] = style
        meta_line_note = meta_line_notes.get(lid)
        if isinstance(meta_line_note, dict) and meta_line_note.get("note"):
            line_def["note"] = str(meta_line_note["note"]).strip()
            if meta_line_note.get("noteColor"):
                line_def["noteColor"] = str(meta_line_note["noteColor"]).strip().lower()
        if lid in lines and lines[lid] != line_def:
            raise ValueError(f"Inconsistent line family definition for {lid!r}")
        lines[lid] = line_def

        stop_ids: list[str] = []
        skip_ids: list[str] = []
        for token in body.split(">"):
            tok = token.strip()
            passthrough = tok.startswith("~")
            sid = tok.lstrip("~").strip()
            if not sid or (strict_stations and sid not in stations):
                raise ValueError(f"Missing or unknown station in route: {sid!r}")
            if passthrough:
                skip_ids.append(sid)
            if sid not in stations:
                stations[sid] = normalize_station(sid, {"id": sid, "name": sid})
            stop_ids.append(sid)

        if len(stop_ids) < 2:
            raise ValueError(f"Each route section needs at least two stops: {raw_line}")
        routes.append({"line": lid, "stops": stop_ids, "skip": skip_ids, "status": status})

    if not routes:
        raise ValueError("No route sections found in routes.txt")

    # Seed missing x/y from equirectangular lat/lon projection if present
    geo_stations = [s for s in stations.values() if "lat" in s and "lon" in s]
    if geo_stations:
        mean_lat = sum(s["lat"] for s in geo_stations) / len(geo_stations)
        mean_lon = sum(s["lon"] for s in geo_stations) / len(geo_stations)
        cos_lat = math.cos(math.radians(mean_lat))
        projected = [((s["lon"] - mean_lon) * cos_lat, mean_lat - s["lat"]) for s in geo_stations]
        span = max(0.001, max(max(abs(px), abs(py)) * 2 for px, py in projected))
        scale = 1200.0 / span
        for station, (px, py) in zip(geo_stations, projected):
            if "x" not in station or "y" not in station:
                station["x"] = int(round(px * scale / 5) * 5)
                station["y"] = int(round(py * scale / 5) * 5)

    # Seed any remaining unplaced stations along horizontal schematic rows
    occupied = {(s["x"], s["y"]) for s in stations.values() if "x" in s and "y" in s}
    for route_idx, route in enumerate(routes):
        for stop_idx, sid in enumerate(route["stops"]):
            station = stations[sid]
            if "x" in station and "y" in station:
                continue
            prev = stations[route["stops"][stop_idx - 1]] if stop_idx > 0 else None
            x, y = (prev["x"] + 95, prev["y"]) if prev else (90, 70 + route_idx * 92)
            while (x, y) in occupied:
                y += 65
            station["x"] = int(x)
            station["y"] = int(y)
            occupied.add((station["x"], station["y"]))

    links_path = src_dir / "links.txt"
    if links_path.exists():
        for raw_link in links_path.read_text(encoding="utf-8-sig").splitlines():
            stripped = raw_link.strip()
            if not stripped or stripped.startswith("//") or stripped.startswith("#"):
                continue
            pair, _, kind = stripped.partition("|")
            parts = [p.strip() for p in pair.split(">")]
            link_kind = kind.strip() or "internal"
            if len(parts) != 2 or parts[0] == parts[1] or parts[0] not in stations or parts[1] not in stations or link_kind not in VALID_LINKS:
                raise ValueError(f"Bad interchange link: {raw_link}")
            links.append([parts[0], parts[1], link_kind])

    if any(not all(math.isfinite(s.get(k, float("nan"))) for k in ("x", "y")) for s in stations.values()):
        raise ValueError("Missing or non-finite position; unplaced stations must appear on a route.")

    project.update(stations=stations, lines=lines, routes=routes, links=links)
    return normalize_project(project)


def snap_octilinear(project: dict[str, Any], grid: int = 20, iterations: int = 18) -> dict[str, Any]:
    """Snap a geographic or freehand network toward clean 0/45/90-degree Beck octilinear angles."""
    proj = normalize_project(json.loads(json.dumps(project)))
    stations = proj["stations"]

    # Collect unique undirected route adjacency edges
    neighbors: dict[str, set[str]] = {sid: set() for sid in stations}
    edges: list[tuple[str, str]] = []
    seen_edges: set[tuple[str, str]] = set()
    for route in proj["routes"]:
        stops = route["stops"]
        for i in range(1, len(stops)):
            a, b = stops[i - 1], stops[i]
            if a == b:
                continue
            neighbors[a].add(b)
            neighbors[b].add(a)
            key = (a, b) if a < b else (b, a)
            if key not in seen_edges:
                seen_edges.add(key)
                edges.append(key)

    dirs = [
        (1.0, 0.0),
        (-1.0, 0.0),
        (0.0, 1.0),
        (0.0, -1.0),
        (math.sqrt(0.5), math.sqrt(0.5)),
        (math.sqrt(0.5), -math.sqrt(0.5)),
        (-math.sqrt(0.5), math.sqrt(0.5)),
        (-math.sqrt(0.5), -math.sqrt(0.5)),
    ]
    min_len = max(grid * 2.5, 45.0)
    pos = {sid: [float(s["x"]), float(s["y"])] for sid, s in stations.items()}
    orig = {sid: [float(s["x"]), float(s["y"])] for sid, s in stations.items()}

    for _ in range(iterations):
        forces = {sid: [0.0, 0.0] for sid in stations}
        for a, b in edges:
            ax, ay = pos[a]
            bx, by = pos[b]
            dx, dy = bx - ax, by - ay
            dist = math.hypot(dx, dy) or 1.0
            ux, uy = dx / dist, dy / dist
            best_dir = max(dirs, key=lambda d: d[0] * ux + d[1] * uy)
            target_len = max(min_len, round(dist / grid) * grid)
            tx, ty = best_dir[0] * target_len, best_dir[1] * target_len
            err_x = (tx - dx) * 0.22
            err_y = (ty - dy) * 0.22
            forces[a][0] -= err_x
            forces[a][1] -= err_y
            forces[b][0] += err_x
            forces[b][1] += err_y

        # Gentle anchor pull to preserve global geography and repulsion to prevent collisions
        sids = list(stations.keys())
        for sid in sids:
            forces[sid][0] += (orig[sid][0] - pos[sid][0]) * 0.05
            forces[sid][1] += (orig[sid][1] - pos[sid][1]) * 0.05

        for i in range(len(sids)):
            a = sids[i]
            for j in range(i + 1, len(sids)):
                b = sids[j]
                dx = pos[b][0] - pos[a][0]
                dy = pos[b][1] - pos[a][1]
                d = math.hypot(dx, dy)
                if d < min_len * 0.85:
                    push = (min_len * 0.85 - d) * 0.3
                    nx, ny = (dx / d, dy / d) if d > 0.1 else (1.0, 0.0)
                    forces[a][0] -= nx * push
                    forces[a][1] -= ny * push
                    forces[b][0] += nx * push
                    forces[b][1] += ny * push

        for sid in sids:
            pos[sid][0] += forces[sid][0]
            pos[sid][1] += forces[sid][1]

    occupied: set[tuple[int, int]] = set()
    for sid, station in stations.items():
        gx = int(round(pos[sid][0] / grid) * grid)
        gy = int(round(pos[sid][1] / grid) * grid)
        while (gx, gy) in occupied:
            gx += grid
        occupied.add((gx, gy))
        station["x"] = gx
        station["y"] = gy

    return proj


def create_server(project: dict[str, Any] | None = None) -> ThreadingHTTPServer:
    """Start an ephemeral local HTTP server serving web/ and optional /local-project.json."""

    class Handler(SimpleHTTPRequestHandler):
        def do_GET(self) -> None:
            if project is not None and self.path.split("?", 1)[0] == "/local-project.json":
                payload = json.dumps(project).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)
            else:
                super().do_GET()

        def log_message(self, *args: Any) -> None:
            pass

    return ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Handler, directory=str(WEB)))


def find_native_renderer() -> Path | None:
    """Locate the native macOS Raildesk binary if built or installed."""
    candidates = [
        ROOT / "dist" / "Raildesk.app" / "Contents" / "MacOS" / "Raildesk",
        Path("/Applications/Raildesk.app/Contents/MacOS/Raildesk"),
        Path.home() / "Applications" / "Raildesk.app" / "Contents" / "MacOS" / "Raildesk",
    ]
    for candidate in candidates:
        if candidate.is_file():
            return candidate
    return None


def render_project(
    project_path: str | Path,
    output_path: str | Path,
    no_proposals: bool = False,
    no_water: bool = False,
) -> None:
    """Render a project JSON to vector .pdf or .svg using native macOS WebKit or Playwright fallback."""
    out = Path(output_path).resolve()
    suffix = out.suffix.lower()
    if suffix not in {".pdf", ".svg"}:
        raise ValueError("Output file must end in .pdf or .svg")

    native_bin = find_native_renderer()
    if sys.platform == "darwin" and native_bin is not None:
        cmd = [str(native_bin), "--render", str(Path(project_path).resolve()), str(out)]
        if no_proposals:
            cmd.append("--no-proposals")
        if no_water:
            cmd.append("--no-water")
        subprocess.run(cmd, check=True)
        return

    project = load(project_path)
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        sys.exit(
            "Headless CLI rendering requires either the built macOS Raildesk.app "
            "(./scripts/build_macos.sh) or Playwright:\n"
            "  python -m pip install playwright && python -m playwright install chromium"
        )

    with create_server(project) as http:
        url = f"http://127.0.0.1:{http.server_port}/?project=local"
        threading.Thread(target=http.serve_forever, daemon=True).start()
        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            page = browser.new_page()
            page.goto(url)
            page.evaluate("() => window.ready")
            page.evaluate("(p) => window.railAPI.set(p)", project)
            if no_proposals:
                page.locator("#proposed").uncheck()
            if no_water:
                page.locator("#waterToggle").uncheck()
            out.parent.mkdir(parents=True, exist_ok=True)
            if suffix == ".svg":
                out.write_text(page.evaluate("() => window.railAPI.exportSVGString()"), encoding="utf-8")
            else:
                pdf_bytes = bytes(
                    page.evaluate("async () => Array.from(new Uint8Array(await window.railAPI.exportPDF(false)))")
                )
                out.write_bytes(pdf_bytes)
            browser.close()
        http.shutdown()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_edit = sub.add_parser("edit", help="Launch local browser editor")
    p_edit.add_argument("project", nargs="?", help="Optional project JSON path")
    p_edit.add_argument("--no-browser", action="store_true", help="Do not auto-open browser tab")

    p_unpack = sub.add_parser("unpack", help="Unpack project JSON into editable text/CSV folder")
    p_unpack.add_argument("project", help="Input project JSON")
    p_unpack.add_argument("folder", help="Output folder")

    p_build = sub.add_parser("build", help="Compile editable text/CSV folder into project JSON")
    p_build.add_argument("folder", help="Input folder")
    p_build.add_argument("output", help="Output project JSON")

    p_snap = sub.add_parser("snap", help="Snap a project JSON toward 0/45/90-degree octilinear geometry")
    p_snap.add_argument("project", help="Input project JSON")
    p_snap.add_argument("output", help="Output project JSON")
    p_snap.add_argument("--grid", type=int, default=20, help="Schematic grid spacing (default: 20)")

    p_render = sub.add_parser("render", help="Render project JSON to vector PDF or SVG")
    p_render.add_argument("project", help="Input project JSON")
    p_render.add_argument("output", help="Output .pdf or .svg path")
    p_render.add_argument("--no-proposals", action="store_true", help="Hide proposed corridors")
    p_render.add_argument("--no-water", action="store_true", help="Hide schematic water layer")

    args = parser.parse_args()

    if args.cmd == "unpack":
        unpack(load(args.project), args.folder)
        return
    if args.cmd == "build":
        write_json(args.output, build(args.folder))
        return
    if args.cmd == "snap":
        write_json(args.output, snap_octilinear(load(args.project), grid=args.grid))
        return
    if args.cmd == "render":
        render_project(args.project, args.output, no_proposals=args.no_proposals, no_water=args.no_water)
        return

    project = load(args.project) if args.project else None
    with create_server(project) as http:
        url = f"http://127.0.0.1:{http.server_port}/" + ("?project=local" if project else "")
        print(url, flush=True)
        if not args.no_browser:
            webbrowser.open_new_tab(url)
        try:
            http.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
