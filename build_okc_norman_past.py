#!/usr/bin/env python3
"""Compile the OKC–Norman Historic Rail & Interurban schematic (Option B: Tiered Hybrid) into
web/okc-norman-past.json and examples/okc-norman-past/.

Physical-evidence tiering (present-day traces & reopening potential take precedence):
  - Tier 1 (Solid 'open'): Historic passenger & freight lines whose steel rails are still live today
    (AT&SF -> BNSF, Rock Island -> UP/AOK, Frisco -> SLWC, and the 3-mi MKT Oklahoma Railway Museum track).
  - Tier 2 (Pastel-cored 'vision'): Late-20th-century abandonments (1970s–1985) with intact public trail ROW
    or clearly visible earthworks/abutments (OKC Katy Trail & MKT Witcher–Arcadia–Luther grade; OCAA to Newalla/Ada).
  - Tier 3 (Pecked hollow rails 'proposal'): 1940s abandonments now paved over or reverted to farmland,
    included for their landmark regional significance (Oklahoma Railway Co. electric interurbans to Guthrie,
    El Reno & Norman [closed 1946–47], and the Oklahoma Central Railway Purcell–Blanchard–Chickasha [1940s]).
"""
from __future__ import annotations

import re
import unicodedata
from typing import Any

from railmap import ROOT, normalize_project, unpack, write_json

SOURCES = [
    ["Oklahoma Historical Society — Atchison, Topeka & Santa Fe, Rock Island, Frisco, Katy & Oklahoma Central Ry.", "https://www.okhistory.org/"],
    ["Oklahoma Railway Company (ORy) Electric Interurban Network (1904–1947) — Norman, El Reno & Guthrie Lines", "https://en.wikipedia.org/wiki/Oklahoma_Railway_Company"],
    ["Oklahoma Railway Museum & OKC Katy Trail — Surviving ex-MKT (Katy) Steel & Public Rail-Trail ROW", "https://www.oklahomarailwaymuseum.org/"],
    ["AbandonedRails.com — Oklahoma City, Ada & Atoka (OCAA, 1985) and Oklahoma Central Railway (1940s)", "https://www.abandonedrails.com/"],
    ["Oklahoma Department of Transportation (ODOT) Historic & Active Railroad Maps", "https://oklahoma.gov/odot.html"],
    ["Design touchstone: February 2000 London Underground pocket map & Garbutt pecked-rail motif", "https://foi.tfl.gov.uk/FOI-3352-2425/Pocket%20Tube%20Map%20-%20February%202000.pdf"],
]

# Tuple format: (display_name, hex_color, line_style, optional_legend_note, optional_note_color)
# 6 classic historic operators across 2 ultra-clean 3-column rows in the bottom-right Key Cartouche.
PALETTE: dict[str, tuple[str, str, str, str | None, str | None]] = {
    "ATSF": ("Santa Fe (AT&SF) · Texas Chief", "#b91c1c", "solid", "Tier 1: Live steel today (BNSF / Amtrak)", "#15803d"),
    "CRIP": ("Rock Island (CRI&P) · Rockets", "#d97706", "solid", "Tier 1: Live steel today (UP & AOK)", "#15803d"),
    "SLSF": ("Frisco (SL&SF) · Meteor / Will Rogers", "#1d4ed8", "solid", "Tier 1: Live steel today (SLWC)", "#15803d"),
    "MKT": ("Katy (MKT) · OKC – Luther – Cushing", "#15803d", "solid", "Tier 1–2: Live museum rail + Katy Trail / grade", "#1d4ed8"),
    "OCAA": ("OKC – Ada – Atoka Ry. (OCAA)", "#7c3aed", "solid", "Tier 2: Abandoned 1985; visible grade & Ada trail", "#1d4ed8"),
    "ORY": ("Oklahoma Railway Co. Interurban", "#0284c7", "double", "Tier 3: Electric interurban closed 1946–47 (erased)", "#64748b"),
    "OCR": ("Oklahoma Central Ry. (AT&SF)", "#9a3412", "solid", "Tier 3: Purcell–Chickasha abandoned 1940s (erased)", "#64748b"),
}


def slug_id(name: str) -> str:
    norm = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", norm).strip("-")


def build_okc_norman_past() -> dict[str, Any]:
    nodes: dict[str, dict[str, Any]] = {}
    routes: list[dict[str, Any]] = []

    def section(line: str, seq: str, status: str = "open") -> None:
        stop_ids: list[str] = []
        skip_ids: list[str] = []
        for raw_tok in seq.split("|"):
            token = raw_tok.strip()
            if token.startswith("+"):
                x_str, y_str = token[1:].split(",")
                x, y = int(x_str), int(y_str)
                vid = f"bend-{x}-{y}"
                nodes.setdefault(vid, {"id": vid, "name": "", "kind": "via", "label": "auto", "x": x, "y": y})
                stop_ids.append(vid)
                continue

            raw_name, _, xy = token.partition("@")
            passthrough = raw_name.startswith("~")
            clean_name = raw_name.lstrip("~")
            sid = slug_id(clean_name)
            station = nodes.setdefault(sid, {"id": sid, "name": clean_name, "kind": "auto", "label": "auto"})
            if xy:
                sx, sy = map(int, xy.split(","))
                station["x"] = sx
                station["y"] = sy
            stop_ids.append(sid)
            if passthrough:
                skip_ids.append(sid)

        anchors = [idx for idx, sid in enumerate(stop_ids) if "x" in nodes[sid]]
        assert anchors and anchors[0] == 0 and anchors[-1] == len(stop_ids) - 1, f"Missing end anchor in {line}: {seq}"

        for left, right in zip(anchors, anchors[1:]):
            p, q = nodes[stop_ids[left]], nodes[stop_ids[right]]
            dx, dy = q["x"] - p["x"], q["y"] - p["y"]
            assert dx == 0 or dy == 0 or abs(dx) == abs(dy), (
                f"Non-octilinear segment on {line}: {p['id']}({p['x']},{p['y']}) -> {q['id']}({q['x']},{q['y']}) dx={dx} dy={dy}"
            )
            for idx in range(left + 1, right):
                t = (idx - left) / (right - left)
                nodes[stop_ids[idx]]["x"] = round(p["x"] + dx * t)
                nodes[stop_ids[idx]]["y"] = round(p["y"] + dy * t)

        routes.append({"line": line, "stops": stop_ids, "skip": skip_ids, "status": status})

    # =========================================================================
    # TIER 1 — LIVE STEEL RAILS STILL IN PLACE TODAY (status = "open")
    # =========================================================================

    # 1. Atchison, Topeka & Santa Fe (AT&SF) — Mainline Spine (x = 1480) + WWII Norman Naval Base Spurs (1942–46)
    section(
        "ATSF",
        "Wichita and Kansas City@1480,45|Guthrie@1480,120|Edmond@1480,215|"
        "+1480,290|Britton@1480,385|Nowers Yard@1480,515|"
        "OKC Santa Fe Depot@1480,954|Flynn / South OKC@1480,1255|"
        "Moore@1480,1315|+1480,1395|Norman@1480,1485|+1480,1560|"
        "Noble@1480,1630|Purcell@1480,1720|"
        "Pauls Valley, Ardmore and Fort Worth@1480,1790",
        "open",
    )
    # WWII U.S. Navy Base Santa Fe Spurs (1942–1946; Tier 3 abandoned post-war)
    section(
        "ATSF",
        "Moore|+1480,1395|+1440,1435|NAS Norman · North Base@1255,1435",
        "proposal",
    )
    section(
        "ATSF",
        "Norman|+1480,1560|+1440,1600|NATTC · South Base@1315,1600",
        "proposal",
    )

    # 2. Chicago, Rock Island & Pacific (CRI&P) — Twin Star Rocket (N-S) & Choctaw Route (E-W)
    section(
        "CRIP",
        "Enid and Minneapolis@190,195|Okarche@190,445|El Reno@190,760|"
        "Minco@190,1135|Chickasha@190,1485|Duncan and Houston@190,1680",
        "open",
    )
    section(
        "CRIP",
        "El Reno|+355,925|Yukon@465,925|Bethany@615,925|+695,925|+865,1095|"
        "+985,1095|OKC Union Station@1055,1095|Harter Yard@1770,1095|"
        "Del City@1905,1095|Midwest City@2045,1095|Tinker Field@2190,1095|"
        "Choctaw@2315,1095|Harrah@2415,1095|Shawnee and Memphis@2505,1095",
        "open",
    )

    # 3. St. Louis–San Francisco Railway (SL&SF / Frisco) — Tulsa via OKC Union Station to Chickasha & Lawton
    section(
        "SLSF",
        "Sapulpa, Tulsa and St. Louis@2420,305|Luther@2285,440|Jones@2150,575|"
        "Spencer@2015,710|+1905,820|Del City|Harter Yard|OKC Union Station|"
        "+985,1095|Wheatland@825,1255|Mustang@725,1355|Tuttle@625,1455|"
        "+595,1485|Chickasha|+135,1540|Lawton and Snyder@80,1595",
        "open",
    )

    # =========================================================================
    # TIER 1 + TIER 2 — KATY (MKT) & OCAA (Live museum rail + intact trail/1985 grade)
    # =========================================================================

    # 4. Missouri–Kansas–Texas (MKT / "Katy")
    #    - Tier 1 live museum steel: NE 16th -> NE 23rd -> Oakwood Depot (NE 36th)
    section(
        "MKT",
        "NE 16th (ex-Katy)@1685,680|NE 23rd@1685,610|Oakwood Depot (NE 36th)@1685,540",
        "open",
    )
    #    - Tier 2 intact public Katy Trail ROW (Katy Depot / NE 4th -> NE 16th)
    section(
        "MKT",
        "Katy Depot (OKC)@1685,954|NE 4th (Katy Trail)@1685,815|NE 16th (ex-Katy)",
        "vision",
    )
    #    - Tier 2 intact Katy Trail north to NE 50th + visible 1970s–80s rural grade via Witcher, Arcadia & Luther
    section(
        "MKT",
        "Oakwood Depot (NE 36th)|NE 50th (Katy Trail)@1685,440|"
        "Witcher@1845,440|Arcadia@2045,440|Luther|"
        "Fallis@2285,310|Cushing and Parsons@2285,190",
        "vision",
    )

    # 5. Oklahoma City, Ada & Atoka Railway (OCAA — abandoned 1985; short east stub + visible earthworks & Ada trail)
    section(
        "OCAA",
        "Katy Depot (OKC)|+1685,1010|Harter Yard|Del City|Midwest City|"
        "+2115,1095|Newalla@2230,1210|Shawnee (OCAA)@2355,1210|Ada and Atoka@2495,1210",
        "vision",
    )

    # =========================================================================
    # TIER 3 — 1940s ABANDONED / ERASED ALIGNMENTS (Pecked Hollow Rails 'proposal')
    # =========================================================================

    # 6. Oklahoma Railway Company (ORy) Electric Interurbans (1904–1947; paved over / erased)
    #    - Northern Trunk: OKC Interurban Terminal -> Classen -> Belle Isle -> Britton -> Edmond -> Guthrie
    section(
        "ORY",
        "OKC Interurban Terminal@1190,910|Classen & NW 16th@1190,740|"
        "Belle Isle@1190,580|Britton (ORy)@1295,475|+1480,290|Edmond|Guthrie",
        "proposal",
    )
    #    - Western Trunk: OKC Interurban Terminal -> Classen -> Putnam City -> Bethany -> Lake Overholser -> Yukon -> El Reno
    section(
        "ORY",
        "OKC Interurban Terminal|Classen & NW 16th|+1190,700|+1095,605|"
        "Putnam City@955,605|Bethany (ORy)@755,605|Lake Overholser@570,605|"
        "+465,605|Yukon (ORy)@385,685|+310,760|El Reno",
        "proposal",
    )
    #    - Southern Trunk: OKC Interurban Terminal -> Capitol Hill -> Mishak -> Moore -> Expanded Norman (105 W. Main & OU Campus)
    section(
        "ORY",
        "OKC Interurban Terminal|Capitol Hill (ORy)@1190,1190|+1190,1225|"
        "Mishak (ORy)@1235,1270|+1280,1315|Moore|+1400,1395|Norman Interurban@1400,1485|OU Campus Interurban@1400,1555",
        "proposal",
    )

    # 7. Oklahoma Central Railway (AT&SF subsidiary — Purcell to Chickasha via Blanchard, abandoned 1940s)
    section(
        "OCR",
        "Chickasha|+360,1485|Tabler@445,1570|Middleberg@525,1650|+595,1720|"
        "Blanchard@760,1720|Cole@975,1720|Washington@1210,1720|Purcell|"
        "Byars, Ada and Lehigh@1635,1720",
        "proposal",
    )

    # =========================================================================
    # 8. HISTORIC HUB INTERCHANGES, ARROWS & LABELS
    # =========================================================================
    links: list[list[str]] = [
        # Historic downtown depot walking connections (none collinear with arriving tracks)
        ["okc-santa-fe-depot", "katy-depot-okc", "walk"],
        ["norman", "norman-interurban", "walk"],
    ]

    for sid in (
        "guthrie",
        "edmond",
        "okc-santa-fe-depot",
        "okc-union-station",
        "okc-interurban-terminal",
        "katy-depot-okc",
        "moore",
        "norman",
        "norman-interurban",
        "purcell",
        "el-reno",
        "chickasha",
        "harter-yard",
        "del-city",
        "midwest-city",
        "luther",
        "oakwood-depot-ne-36th",
        "ne-16th-ex-katy",
    ):
        nodes[sid]["kind"] = "ring"

    for sid in (
        "wichita-and-kansas-city",
        "pauls-valley-ardmore-and-fort-worth",
        "enid-and-minneapolis",
        "duncan-and-houston",
        "sapulpa-tulsa-and-st-louis",
        "lawton-and-snyder",
        "shawnee-and-memphis",
        "cushing-and-parsons",
        "ada-and-atoka",
        "byars-ada-and-lehigh",
    ):
        nodes[sid]["kind"] = "arrow"

    nodes["norman"]["name"] = "Norman Santa Fe Depot (1909)"
    nodes["norman-interurban"]["name"] = "Norman (105 W. Main · ORy)"
    nodes["ou-campus-interurban"]["name"] = "OU Campus / Campus Corner (1947)"
    nodes["nas-norman-north-base"]["name"] = "NAS Norman · North Base (WWII)"
    nodes["nattc-south-base"]["name"] = "NATTC · South Base (WWII)"
    nodes["okc-santa-fe-depot"]["name"] = "OKC Santa Fe Depot (1934)"
    nodes["okc-union-station"]["name"] = "OKC Union Station (1928)"
    nodes["katy-depot-okc"]["name"] = "Katy Depot"
    nodes["flynn-south-okc"]["name"] = "South OKC"

    # Mark historic demolished / museum-only landmarks with clean station notes where helpful
    label_overrides: dict[str, str] = {
        # North–South ATSF spine
        "wichita-and-kansas-city": "E",
        "guthrie": "E",
        "edmond": "E",
        "britton": "E",
        "nowers-yard": "E",
        "okc-santa-fe-depot": "SW",
        "flynn-south-okc": "E",
        "moore": "E",
        "norman": "E",
        "norman-interurban": "W",
        "ou-campus-interurban": "W",
        "nas-norman-north-base": "W",
        "nattc-south-base": "W",
        "noble": "E",
        "purcell": "NE",
        "pauls-valley-ardmore-and-fort-worth": "E",
        "byars-ada-and-lehigh": "S",
        # Western Rock Island, Frisco & ORy El Reno
        "enid-and-minneapolis": "E",
        "okarche": "E",
        "el-reno": "W",
        "minco": "W",
        "chickasha": "W",
        "duncan-and-houston": "E",
        "lawton-and-snyder": "E",
        "yukon": "S",
        "bethany": "S",
        "okc-union-station": "N",
        "wheatland": "NW",
        "mustang": "NW",
        "tuttle": "NW",
        # Oklahoma Central Railway (Purcell – Blanchard – Chickasha)
        "tabler": "SW",
        "middleberg": "SW",
        "blanchard": "S",
        "cole": "S",
        "washington": "S",
        # ORy Electric Interurbans
        "okc-interurban-terminal": "W",
        "classen-nw-16th": "E",
        "belle-isle": "W",
        "britton-ory": "NW",
        "putnam-city": "N",
        "bethany-ory": "N",
        "lake-overholser": "N",
        "yukon-ory": "N",
        "capitol-hill-ory": "W",
        "mishak-ory": "SW",
        # Eastern Katy, Frisco, Rock Island & OCAA
        "katy-depot-okc": "E",
        "ne-4th-katy-trail": "E",
        "ne-16th-ex-katy": "E",
        "ne-23rd": "E",
        "oakwood-depot-ne-36th": "E",
        "ne-50th-katy-trail": "NW",
        "witcher": "N",
        "arcadia": "N",
        "luther": "SE",
        "fallis": "W",
        "cushing-and-parsons": "E",
        "sapulpa-tulsa-and-st-louis": "E",
        "jones": "NW",
        "spencer": "NW",
        "harter-yard": "N",
        "del-city": "NE",
        "midwest-city": "N",
        "tinker-field": "N",
        "choctaw": "N",
        "harrah": "N",
        "shawnee-and-memphis": "N",
        "newalla": "SW",
        "shawnee-ocaa": "S",
        "ada-and-atoka": "S",
    }
    for sid, side in label_overrides.items():
        if sid in nodes:
            nodes[sid]["label"] = side

    # =========================================================================
    # 9. SCHEMATIC WATER & COUNTIES (Identical frame to Present & 2060 Vision!)
    # =========================================================================
    water = [
        {
            "id": "oklahoma-river",
            "name": "Oklahoma River",
            "kind": "river",
            "width": 20,
            "points": [
                [80, 680],
                [305, 680],
                [460, 835],
                [765, 835],
                [765, 1075],
                [835, 1145],
                [1860, 1145],
                [1905, 1190],
                [2520, 1190],
            ],
            "labels": [
                {"text": "North Canadian (Oklahoma) River", "x": 1335, "y": 1145, "angle": 0, "size": 12},
                {"text": "North Canadian River", "x": 615, "y": 835, "angle": 0, "size": 11},
            ],
        },
        {
            "id": "canadian-river",
            "name": "Canadian River",
            "kind": "river",
            "width": 22,
            "points": [
                [80, 1170],
                [390, 1170],
                [885, 1665],
                [1680, 1665],
            ],
            "labels": [
                {"text": "Canadian River", "x": 1130, "y": 1665, "angle": 0, "size": 12},
            ],
        },
    ]

    boundaries = [
        {
            "id": "logan-oklahoma",
            "points": [[120, 165], [1640, 165], [1820, 345], [2480, 345]],
            "labels": [
                {"text": "LOGAN COUNTY", "x": 1180, "y": 135},
                {"text": "OKLAHOMA COUNTY", "x": 2020, "y": 230},
            ],
        },
        {
            "id": "canadian-oklahoma",
            "points": [[565, 165], [565, 1165], [460, 1270], [460, 1410]],
            "labels": [
                {"text": "CANADIAN COUNTY", "x": 360, "y": 480},
            ],
        },
        {
            "id": "oklahoma-cleveland",
            "points": [[600, 1300], [1760, 1300]],
            "labels": [
                {"text": "CLEVELAND COUNTY", "x": 1030, "y": 1525},
            ],
        },
        {
            "id": "grady-mcclain",
            "points": [[80, 1280], [460, 1280], [660, 1480], [660, 1740]],
            "labels": [
                {"text": "GRADY COUNTY", "x": 310, "y": 1620},
                {"text": "McCLAIN COUNTY", "x": 1150, "y": 1775},
            ],
        },
        {
            "id": "oklahoma-pottawatomie",
            "points": [[2455, 840], [2455, 1220]],
            "labels": [
                {"text": "POTTAWATOMIE CO.", "x": 2365, "y": 875},
            ],
        },
    ]

    lines = {}
    for code, (name, color, style, note, note_color) in PALETTE.items():
        entry: dict[str, str] = {"name": name, "color": color}
        if style != "solid":
            entry["style"] = style
        if note:
            entry["note"] = note
            if note_color:
                entry["noteColor"] = note_color
        lines[code] = entry

    project = normalize_project(
        {
            "version": 1,
            "title": "OKC – Norman Historic Rail & Interurban",
            "subtitle": "Golden-age network (1920s–1985)  ·  Tiered by surviving physical trace today  ·  Not to scale",
            "orientation": "landscape",
            "metroLabel": "Electric interurban (Oklahoma Railway Co.)",
            "visionLabel": "Tier 2 · Intact trail ROW or visible 1970s–85 grade",
            "proposalLabel": "Tier 3 · 1940s abandoned / erased alignment",
            "stations": nodes,
            "lines": lines,
            "routes": routes,
            "links": links,
            "water": water,
            "boundaries": boundaries,
            "sources": SOURCES,
            "notes": (
                "Tiered Hybrid historic schematic of Central Oklahoma's golden-age railroads and electric interurbans, "
                "using the exact same schematic frame as the Present and 2060 Vision maps. Solid lines denote Tier 1 "
                "historic corridors whose steel rails remain live today (Santa Fe, Rock Island, Frisco, and the 3-mile "
                "MKT Oklahoma Railway Museum track); pastel-cored lines denote Tier 2 late-20th-century abandonments "
                "with intact public trail ROW or visible earthworks (OKC Katy Trail, MKT Witcher–Arcadia–Luther, and "
                "OCAA abandoned 1985); pecked hollow rails denote Tier 3 1940s erased alignments included for regional "
                "history (Oklahoma Railway Co. electric interurbans [closed 1946–47] and the Oklahoma Central Railway "
                "Purcell–Blanchard–Chickasha [abandoned 1940s])."
            ),
        }
    )

    write_json(ROOT / "web/okc-norman-past.json", project)
    unpack(project, ROOT / "examples/okc-norman-past")
    print(f"Built OKC-Norman Historic Past example: {len(project['stations'])} nodes, {len(project['routes'])} sections, synced examples/okc-norman-past/.")
    return project


if __name__ == "__main__":
    build_okc_norman_past()
