#!/usr/bin/env python3
"""Compile the OKC–Norman Present & Active Proposals schematic into web/okc-norman.json and examples/okc-norman/.

Conventions:
  - Name@x,y anchors a station on the schematic coordinate grid.
  - +x,y places an invisible octilinear bend point (kind='via').
  - ~Name indicates a route runs through without a depicted call.
  - Every segment between consecutive anchors must be strictly horizontal, vertical, or 45 degrees.
"""
from __future__ import annotations

import re
import unicodedata
from typing import Any

from railmap import ROOT, normalize_project, unpack, write_json

SOURCES = [
    ["Amtrak Heartland Flyer & FRA Corridor ID Northern Extension (ODOT / KDOT / TxDOT)", "https://www.amtrak.com/heartland-flyer-train"],
    ["ONE Transit / RTA of Central Oklahoma — North–South Commuter Rail & East Regional BRT", "https://www.onetransit.org/"],
    ["EMBARK OKC Streetcar (22-stop Downtown & Bricktown Loops) and RAPID NW BRT", "https://www.embarkok.com/"],
    ["City of Oklahoma City MAPS 4 Northeast–South BRT Locally Preferred Alternative (2024)", "https://www.okc.gov/government/maps-4"],
    ["Oklahoma Department of Transportation (ODOT) Official State Railroad Map & Rail Plan", "https://oklahoma.gov/odot.html"],
    ["Oklahoma Railway Museum — Historic ex-MKT (Katy) Excursion Line, Oakwood Depot", "https://www.oklahomarailwaymuseum.org/"],
    ["Design touchstone: February 2000 London Underground pocket map & Garbutt pecked-rail extensions", "https://foi.tfl.gov.uk/FOI-3352-2425/Pocket%20Tube%20Map%20-%20February%202000.pdf"],
]

# Tuple format: (display_name, hex_color, line_style, optional_legend_note, optional_note_color)
# 12 line families arranged across 4 clean 3-column rows (or 2-column) in the Landscape A3 Key Cartouche:
# Row 1–2: Passenger Rail, Streetcar & Heritage
# Row 3: Bus Rapid Transit (BRT)
# Row 4: Active Freight Railroads (muted mineral/earth palette)
PALETTE: dict[str, tuple[str, str, str, str | None, str | None]] = {
    "HF": ("Amtrak · Heartland Flyer", "#1d4ed8", "solid", "Daily OKC–Fort Worth; Wichita ext. in FRA Corridor ID", "#1d4ed8"),
    "RTA": ("ONE Transit · N–S Commuter Rail", "#c8102e", "solid", "Proposed RTA 39-mi corridor (Edmond–Norman)", "#64748b"),
    "ORM": ("Oklahoma Railway Museum", "#881337", "solid", "Heritage: 1st & 3rd Saturdays Apr–Aug & specials", "#1d4ed8"),
    "SD": ("OKC Streetcar · Downtown Loop", "#0077c8", "double", None, None),
    "SB": ("OKC Streetcar · Bricktown Loop", "#009a76", "double", None, None),
    "BNW": ("EMBARK · RAPID NW BRT", "#0284c7", "brt", None, None),
    "BNS": ("MAPS 4 · NE–South BRT", "#e85d04", "brt", "Approved LPA (2024); in design", "#64748b"),
    "BE": ("ONE Transit · East Regional BRT", "#16a34a", "brt", "Proposed Downtown–Midwest City–Tinker AFB", "#64748b"),
    "NEX": ("EMBARK · Norman Express (Rt 024)", "#c27803", "brt", "Mon–Fri peak express (ex-Sooner Express)", "#1d4ed8"),
    "BNSF": ("BNSF · Red Rock Sub (Freight)", "#64748b", "freight", None, None),
    "UP": ("Union Pacific · Duncan & OKC Subs", "#9c8252", "freight", None, None),
    "SLWC": ("Stillwater Central · Sooner & Chickasha", "#5c7d6e", "freight", None, None),
    "AOK": ("Arkansas–Oklahoma · Choctaw Line", "#8c6d73", "freight", None, None),
}


def slug_id(name: str) -> str:
    norm = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", norm).strip("-")


def build_okc_norman() -> dict[str, Any]:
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
    # 1. NORTH–SOUTH SPINE (x = 1480): BNSF Red Rock Sub, Amtrak Heartland Flyer,
    #    and proposed ONE Transit (RTA) North–South Commuter Rail.
    #    Strict same-edge parity across every shared segment!
    # =========================================================================
    section(
        "BNSF",
        "Wichita and Newton@1480,45|~Guthrie@1480,120|~Edmond@1480,215|"
        "~Edmond 15th St@1480,290|~Britton@1480,365|~NE 50th@1480,440|"
        "Nowers Yard@1480,490|~Santa Fe Depot@1480,954|"
        "~SW 59th@1480,1185|Flynn Yard@1480,1295|~Moore@1480,1350|"
        "~North Norman@1480,1405|~Norman@1480,1485|~OU Campus Event@1480,1555|"
        "Noble@1480,1625|~Purcell@1480,1720|"
        "Pauls Valley, Ardmore and Fort Worth@1480,1790",
    )

    # Amtrak Heartland Flyer — active daily service OKC -> Norman -> Purcell -> Fort Worth
    section(
        "HF",
        "Santa Fe Depot|~SW 59th|~Flynn Yard|~Moore|~North Norman|Norman|"
        "~OU Campus Event|~Noble|Purcell|Pauls Valley, Ardmore and Fort Worth",
        "open",
    )
    # Amtrak Heartland Flyer Northern Extension — FRA Corridor ID Program
    section(
        "HF",
        "Wichita and Newton|Guthrie|Edmond|~Edmond 15th St|~Britton|~NE 50th|~Nowers Yard|Santa Fe Depot",
        "proposal",
    )

    # ONE Transit (RTA) North–South Commuter Rail — 39-mi LPA (Edmond – OKC – Norman + OU Event)
    section(
        "RTA",
        "Edmond|Edmond 15th St|Britton|NE 50th|~Nowers Yard|Santa Fe Depot|"
        "SW 59th|~Flynn Yard|Moore|North Norman|Norman|OU Campus Event",
        "proposal",
    )

    # =========================================================================
    # 2. UNION PACIFIC FREIGHT NETWORK (muted bronze-ochre)
    #    - Duncan / Enid Sub (vertical western spine at x = 190)
    #    - Oklahoma City Sub (El Reno -> Yukon -> Bethany -> Stockyards/Union Station -> Harter Yard)
    # =========================================================================
    section(
        "UP",
        "Enid and Wichita@190,195|Okarche@190,445|El Reno@190,760|"
        "Minco@190,1135|Chickasha@190,1485|Duncan and Fort Worth@190,1680",
    )
    section(
        "UP",
        "El Reno|+355,925|Yukon@465,925|Bethany@615,925|+695,925|+865,1095|"
        "Stockyards / Union Station@905,1095|+1426,1095|Harter Yard@1785,1095",
    )

    # =========================================================================
    # 3. STILLWATER CENTRAL RAILROAD (SLWC — muted sage-teal)
    #    - Sooner Sub (Tulsa -> Luther -> Jones -> Spencer -> Del City)
    #    - Chickasha / Lawton Sub (Del City -> Wheatland/Airport -> Mustang -> Tuttle -> Chickasha -> Lawton)
    # =========================================================================
    section(
        "SLWC",
        "Sapulpa and Tulsa@2420,305|Luther@2285,440|Jones@2150,575|"
        "+1895,830|Del City@1895,1095|+1895,1125|+1765,1255|"
        "Wheatland@845,1255|+825,1255|Mustang@725,1355|Tuttle@625,1455|+595,1485|"
        "Chickasha|+135,1540|Lawton and Snyder@80,1595",
    )

    # =========================================================================
    # 4. ARKANSAS–OKLAHOMA RAILROAD (AOK — muted warm mauve-clay)
    #    - Former Rock Island Choctaw Route (Harter Yard -> Del City -> Choctaw -> Shawnee)
    #      Freight passes through Midwest City & Tinker AFB without drawing phantom freight stations.
    # =========================================================================
    section(
        "AOK",
        "Harter Yard|Del City|~Midwest City@2045,1095|~Tinker AFB@2190,1095|"
        "Choctaw@2315,1095|Shawnee@2505,1095",
    )

    # =========================================================================
    # 5. OKLAHOMA RAILWAY MUSEUM (Heritage Excursion Line — ex-MKT / Katy)
    #    Positioned cleanly east of MAPS 4 Adventure District & west of SLWC Sooner Sub
    # =========================================================================
    section(
        "ORM",
        "Oakwood Depot@1805,540|NE 23rd Heritage@1805,610|NE 16th (ex-Katy)@1805,680",
        "limited",
    )

    # =========================================================================
    # 6. OKC STREETCAR — EXPANDED DOWNTOWN & BRICKTOWN CORE (ALL 22 STOPS!)
    #    - Downtown Loop (SD): full 22-stop figure-8 loop
    #    - Bricktown Loop (SB): dedicated inner loop sharing Bricktown & Reno
    #    Same-edge parity maintained on shared Bricktown, Reno, and NW 4th corridors!
    # =========================================================================
    section(
        "SD",
        "Santa Fe Hub@1426,1008|Arena@1290,1008|+1225,1008|+1175,1058|"
        "Scissortail Park@1125,1058|+1045,1058|+995,1008|"
        "Myriad Gardens@995,945|Library@995,870|+995,795|Transit Center South@1045,795|"
        "Federal Courthouse@1135,795|Broadway Avenue@1290,795|+1345,795|"
        "Automobile Alley@1345,715|Art Park@1345,635|+1345,555|"
        "North Hudson@1040,555|Dewey Avenue@885,555|+840,555|+840,635|"
        "Midtown@955,635|NW 10th Street@1215,635|Law School@1215,692|"
        "Memorial Museum@1215,748|Business District@1215,850|Century Center@1215,898|"
        "Bricktown@1620,898|Mickey Mantle@1705,898|+1765,898|"
        "East Bricktown@1765,953|+1765,1008|Ballpark@1635,1008|Santa Fe Hub",
    )
    section(
        "SB",
        "Century Center|Bricktown|Mickey Mantle|+1765,898|East Bricktown|+1765,1008|"
        "Ballpark|Santa Fe Hub|Arena|+1225,1008|+1215,998|Century Center",
    )

    # =========================================================================
    # 7. BUS RAPID TRANSIT (BRT — Roadway Lane-Stripe!)
    #    - EMBARK RAPID NW (active today, open)
    #    - MAPS 4 NE–South BRT (approved July 2024 LPA, proposal)
    #    - ONE Transit East Regional BRT (proposed Downtown–Midwest City–Tinker AFB)
    # =========================================================================
    section(
        "BNW",
        "Meridian & Expressway@435,120|NW 63rd & Meridian@515,200|"
        "NW 56th & Portland@595,280|Penn Square@675,360|"
        "Classen Curve@755,440|Uptown 23rd@755,525|Classen & NW 13th@755,615|"
        "+755,755|+795,755|Transit Center@1045,755",
        "open",
    )

    section(
        "BNS",
        "Adventure District / Zoo@1745,380|Metro Tech@1665,460|"
        "Innovation District@1575,550|+1525,600|+1525,715|+1445,795|"
        "+1345,795|Broadway Avenue|~Federal Courthouse|Transit Center South|+995,795|"
        "+930,860|+930,995|+1125,1190|Capitol Hill@1125,1225|"
        "INTEGRIS Southwest@1125,1320|OCCC@1045,1400|SW 89th & Portland@965,1480",
        "proposal",
    )

    section(
        "BE",
        "Santa Fe Hub|+1426,1095|Harter Yard|Del City|Midwest City|Tinker AFB",
        "proposal",
    )

    # EMBARK Route 024 — Norman Express (formerly Sooner Express): Mon–Fri peak commuter express
    # Norman Transit Center (320 E Comanche) -> W. Main & 24th NW (I-35) -> OU Health / Innovation District -> OKC Transit Center
    section(
        "NEX",
        "Norman Transit Center@1540,1485|+1540,1445|W. Main & 24th NW@1315,1445|"
        "+1315,1220|+1540,1220|+1540,585|Innovation District|+1540,515|+795,515|+795,755|Transit Center",
        "limited",
    )

    # =========================================================================
    # 8. INTERCHANGE COMPLEXES & STATION METADATA
    # =========================================================================
    links: list[list[str]] = [
        ["santa-fe-depot", "santa-fe-hub", "internal"],
        ["transit-center", "transit-center-south", "internal"],
        ["norman", "norman-transit-center", "walk"],
    ]

    # Explicit ring interchanges (never on straight-through intermediate stops)
    for sid in (
        "edmond",
        "santa-fe-depot",
        "santa-fe-hub",
        "norman",
        "norman-transit-center",
        "purcell",
        "el-reno",
        "chickasha",
        "harter-yard",
        "del-city",
        "transit-center",
        "transit-center-south",
        "broadway-avenue",
        "innovation-district",
        "century-center",
        "arena",
    ):
        nodes[sid]["kind"] = "ring"

    # Continuation arrows at regional sheet edges
    for sid in (
        "wichita-and-newton",
        "pauls-valley-ardmore-and-fort-worth",
        "enid-and-wichita",
        "duncan-and-fort-worth",
        "sapulpa-and-tulsa",
        "lawton-and-snyder",
        "shawnee",
    ):
        nodes[sid]["kind"] = "arrow"

    # Proposed / conditional station & limited special-event station
    nodes["transit-center-south"]["name"] = ""
    nodes["moore"]["proposed"] = True
    nodes["ou-campus-event"]["limited"] = True
    nodes["ou-campus-event"]["name"] = "OU Campus (Game Day)"
    nodes["oakwood-depot"]["name"] = "Oakwood Depot (Rail Museum)"
    nodes["wheatland"]["name"] = "Wheatland (Will Rogers Airport)"
    nodes["wheatland"]["badges"] = ["airport"]

    # Explicit collision-free label placements tuned for Landscape A3 clarity
    label_overrides: dict[str, str] = {
        # North–South BNSF / Amtrak / RTA spine
        "wichita-and-newton": "E",
        "guthrie": "E",
        "edmond": "E",
        "edmond-15th-st": "W",
        "britton": "W",
        "ne-50th": "W",
        "nowers-yard": "W",
        "santa-fe-depot": "NW",
        "santa-fe-hub": "SW",
        "sw-59th": "W",
        "flynn-yard": "W",
        "moore": "W",
        "north-norman": "W",
        "norman": "W",
        "norman-transit-center": "S",
        "w-main-24th-nw": "W",
        "ou-campus-event": "W",
        "noble": "E",
        "purcell": "E",
        "pauls-valley-ardmore-and-fort-worth": "E",
        # Western UP & SW SLWC
        "enid-and-wichita": "E",
        "okarche": "E",
        "el-reno": "W",
        "minco": "W",
        "chickasha": "W",
        "duncan-and-fort-worth": "E",
        "lawton-and-snyder": "E",
        "yukon": "N",
        "bethany": "N",
        "stockyards-union-station": "N",
        "wheatland": "N",
        "mustang": "NW",
        "tuttle": "NW",
        # Eastern SLWC, AOK & ORM
        "sapulpa-and-tulsa": "W",
        "luther": "NW",
        "jones": "NW",
        "spencer": "NW",
        "harter-yard": "N",
        "del-city": "NE",
        "midwest-city": "N",
        "tinker-afb": "N",
        "choctaw": "N",
        "harrah": "S",
        "shawnee": "N",
        "oakwood-depot": "E",
        "ne-23rd-heritage": "E",
        "ne-16th-ex-katy": "E",
        # Expanded Downtown & Bricktown OKC Streetcar (22 stops!)
        "east-bricktown": "E",
        "ballpark": "S",
        "arena": "S",
        "scissortail-park": "N",
        "myriad-gardens": "E",
        "library": "E",
        "transit-center": "NW",
        "federal-courthouse": "S",
        "broadway-avenue": "S",
        "automobile-alley": "E",
        "art-park": "E",
        "north-hudson": "N",
        "dewey-avenue": "N",
        "midtown": "S",
        "nw-10th-street": "NE",
        "law-school": "E",
        "memorial-museum": "W",
        "business-district": "E",
        "century-center": "NW",
        "bricktown": "N",
        "mickey-mantle": "N",
        # BRT Corridors
        "meridian-expressway": "E",
        "nw-63rd-meridian": "E",
        "nw-56th-portland": "E",
        "penn-square": "E",
        "classen-curve": "E",
        "uptown-23rd": "W",
        "classen-nw-13th": "W",
        "adventure-district-zoo": "NW",
        "metro-tech": "NW",
        "innovation-district": "SE",
        "capitol-hill": "E",
        "integris-southwest": "E",
        "occc": "SE",
        "sw-89th-portland": "SE",
    }
    for sid, side in label_overrides.items():
        if sid in nodes:
            nodes[sid]["label"] = side

    # =========================================================================
    # 9. SCHEMATIC WATER RIBBONS (Oklahoma River & Canadian River)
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
                {"text": "Oklahoma River (North Canadian)", "x": 1685, "y": 1145, "angle": 0, "size": 12},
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
                [910, 1690],
                [1700, 1690],
            ],
            "labels": [
                {"text": "Canadian River", "x": 1150, "y": 1690, "angle": 0, "size": 12},
            ],
        },
    ]

    # =========================================================================
    # 10. SIMPLIFIED SCHEMATIC COUNTY BOUNDARIES
    # =========================================================================
    boundaries = [
        {
            "id": "logan-oklahoma",
            "points": [[120, 165], [1640, 165], [1820, 345], [2480, 345]],
            "labels": [
                {"text": "LOGAN COUNTY", "x": 1180, "y": 135},
                {"text": "OKLAHOMA COUNTY", "x": 2085, "y": 310},
            ],
        },
        {
            "id": "canadian-oklahoma",
            "points": [[565, 165], [565, 1165], [460, 1270], [460, 1410]],
            "labels": [
                {"text": "CANADIAN COUNTY", "x": 360, "y": 560},
            ],
        },
        {
            "id": "oklahoma-cleveland",
            "points": [[600, 1300], [1760, 1300]],
            "labels": [
                {"text": "CLEVELAND COUNTY", "x": 1175, "y": 1525},
            ],
        },
        {
            "id": "grady-mcclain",
            "points": [[80, 1280], [460, 1280], [660, 1480], [660, 1740]],
            "labels": [
                {"text": "GRADY COUNTY", "x": 365, "y": 1620},
                {"text": "McCLAIN COUNTY", "x": 1150, "y": 1755},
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
            "title": "OKC – Norman Rail, Transit & Freight",
            "subtitle": "Present network & active proposals (2026)  ·  Freight, Amtrak, Streetcar & BRT  ·  Not to scale",
            "orientation": "landscape",
            "metroLabel": "OKC Streetcar (22-stop loop)",
            "brtLabel": "Bus Rapid Transit (EMBARK / MAPS 4 / RTA)",
            "freightLabel": "Active freight railroad (muted owner scheme)",
            "proposalLabel": "Active proposal / corridor in design or FRA ID",
            "limitedNote": "Peak commuter express bus, seasonal heritage or game-day stop",
            "stations": nodes,
            "lines": lines,
            "routes": routes,
            "links": links,
            "water": water,
            "boundaries": boundaries,
            "sources": SOURCES,
            "notes": (
                "Present-day Central Oklahoma rail, streetcar, BRT, and freight schematic with active funded or "
                "locally-preferred proposals (MAPS 4 NE–South BRT, ONE Transit/RTA North–South Commuter Rail & East "
                "BRT, and FRA Corridor ID Heartland Flyer Northern Extension). Downtown OKC is expanded schematically "
                "to display all 22 OKC Streetcar stops. Active Class I (BNSF, UP) and short-line (SLWC, AOK) freight "
                "railroads appear as equal citizens in a muted mineral palette."
            ),
        }
    )

    write_json(ROOT / "web/okc-norman.json", project)
    unpack(project, ROOT / "examples/okc-norman")
    print(f"Built OKC-Norman Present example: {len(project['stations'])} nodes, {len(project['routes'])} sections, synced examples/okc-norman/.")
    return project


if __name__ == "__main__":
    build_okc_norman()
