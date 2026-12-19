#!/usr/bin/env python3
"""Compile the OKC–Norman '2060 Vision' regional schematic into web/okc-norman-2060.json and examples/okc-norman-2060/.

Sourced proposals only (minimal wishcasting), explicitly tiered by 2060 likelihood:
  - Open solid / double / BRT: operating today (2026).
  - Vision (pastel-tinted core): moderate–high likelihood build-out (FRA Corridor ID, RTA/ONE Transit LPAs, MAPS 4).
  - Proposal (Garbutt pecked hollow rails): lower / conditional likelihood sourced studies (ODOT/FRA Long-Distance
    OKC–Tulsa Sooner Sub rail, ACOG/RTA Phase 2–3 East/West/Airport rail conversions).
  - Freight (muted mineral palette): active Class I & short-line freight railroads as equal citizens.
"""
from __future__ import annotations

import re
import unicodedata
from typing import Any

from railmap import ROOT, normalize_project, unpack, write_json

SOURCES = [
    ["FRA Corridor ID Program — Heartland Flyer Extension (OKC–Wichita–Newton) & 3x daily DFW", "https://railroads.dot.gov/corridor-ID-program"],
    ["FRA Amtrak Daily Long-Distance Service Study (2024–25) — Dallas/Fort Worth–OKC–Tulsa–St. Louis–NYC", "https://fralongdistancerailstudy.org/"],
    ["ONE Transit / RTA of Central Oklahoma — North–South Commuter Rail, East/West/Airport Corridors", "https://www.onetransit.org/"],
    ["ACOG Central Oklahoma Long-Range Transit Plan (COLRTP) — Fixed Guideway & Streetcar Extensions", "https://www.acogok.org/"],
    ["EMBARK OKC Streetcar, RAPID NW BRT & City of OKC MAPS 4 NE–South BRT (2024 LPA)", "https://www.embarkok.com/"],
    ["City of Norman — Go Norman Transit Plan (2021) & Dedicated Transit Sales Tax Network", "https://www.normanok.gov/residents-visitors/public-transit"],
    ["Oklahoma Department of Transportation (ODOT) Freight & Passenger Rail Plan (Sooner Sub)", "https://oklahoma.gov/odot.html"],
    ["Oklahoma Railway Museum — Historic ex-MKT (Katy) Excursion Line, Oakwood Depot", "https://www.oklahomarailwaymuseum.org/"],
    ["Design touchstone: February 2000 London Underground pocket map & Garbutt pecked-rail extensions", "https://foi.tfl.gov.uk/FOI-3352-2425/Pocket%20Tube%20Map%20-%20February%202000.pdf"],
]

# Tuple format: (display_name, hex_color, line_style, optional_legend_note, optional_note_color)
# 15 line families arranged cleanly across 5 balanced 3-column rows in the Landscape A3 Key Cartouche.
PALETTE: dict[str, tuple[str, str, str, str | None, str | None]] = {
    "HF": ("Amtrak · Heartland Flyer", "#1d4ed8", "solid", "Mod–High: Newton/Wichita ext. (FRA Corridor ID)", "#1d4ed8"),
    "RTA": ("ONE Transit · N–S Commuter Rail", "#c8102e", "solid", "Moderate: 39-mi RTA LPA (Edmond–Moore–Norman)", "#1d4ed8"),
    "TL": ("OKC – Tulsa Intercity Rail (Study)", "#0f766e", "solid", "Low–Mod: Sooner Sub (ODOT / FRA Long-Dist.)", "#64748b"),
    "SD": ("OKC Streetcar · Downtown & Ext.", "#0077c8", "double", "Mod: Innovation Dist. & MAPS 4 Stadium ext.", "#1d4ed8"),
    "SB": ("OKC Streetcar · Bricktown Loop", "#009a76", "double", None, None),
    "RTAE": ("RTA Phase 2/3 Rail Conversions", "#b45309", "solid", "Low–Mod: East, West & Airport rail studies", "#64748b"),
    "BNW": ("EMBARK · RAPID NW BRT", "#0284c7", "brt", None, None),
    "BNS": ("MAPS 4 · NE–South BRT", "#e85d04", "brt", "High: Approved 17-mi LPA (Zoo–SW 89th)", "#1d4ed8"),
    "BE": ("ONE Transit · East Regional BRT", "#16a34a", "brt", "Mod–High: Downtown–Midwest City–Tinker AFB", "#1d4ed8"),
    "BW": ("ONE Transit · West Regional BRT", "#9333ea", "brt", "Moderate: Downtown–Bethany–Yukon", "#1d4ed8"),
    "BA": ("ONE Transit · Airport Rapid BRT", "#db2777", "brt", "Moderate: Downtown–Will Rogers Airport", "#1d4ed8"),
    "NEX": ("EMBARK · Norman Express (Rt 024)", "#c27803", "brt", "Mon–Fri peak express (ex-Sooner Express)", "#1d4ed8"),
    "NBRT": ("EMBARK Norman · Main–Campus Rapid", "#4f46e5", "brt", "Mod–High: Go Norman Plan (Westheimer–OU)", "#1d4ed8"),
    "ORM": ("Oklahoma Railway Museum", "#881337", "solid", "Heritage: 1st & 3rd Saturdays Apr–Aug & specials", "#1d4ed8"),
    "BNSF": ("BNSF · Red Rock Sub (Freight)", "#64748b", "freight", None, None),
    "UP": ("Union Pacific · Duncan & OKC Subs", "#9c8252", "freight", None, None),
    "SLWC": ("Stillwater Central · Sooner & Chickasha", "#5c7d6e", "freight", None, None),
    "AOK": ("Arkansas–Oklahoma · Choctaw Line", "#8c6d73", "freight", None, None),
}


def slug_id(name: str) -> str:
    norm = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", norm).strip("-")


def build_okc_norman_2060() -> dict[str, Any]:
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
    # 1. NORTH–SOUTH SPINE (x = 1480): BNSF Freight, Amtrak Heartland Flyer
    #    (existing south + 2060 vision north to Wichita/Newton), and built-out
    #    ONE Transit N–S Commuter Rail (including Moore!).
    # =========================================================================
    section(
        "BNSF",
        "Wichita and Newton@1480,45|~Guthrie@1480,120|~Edmond@1480,215|"
        "~Edmond 15th St@1480,290|~Britton@1480,365|~NE 50th@1480,440|"
        "Nowers Yard@1480,490|~Santa Fe Depot@1480,954|+1480,1095|"
        "~SW 59th@1480,1185|+1480,1255|Flynn Yard@1480,1295|~Moore@1480,1350|"
        "~North Norman@1480,1405|~Norman@1480,1485|~OU Campus Event@1480,1555|"
        "Noble@1480,1625|~Purcell@1480,1720|"
        "Pauls Valley, Ardmore and Fort Worth@1480,1790",
    )

    section(
        "HF",
        "Santa Fe Depot|+1480,1095|~SW 59th|+1480,1255|~Flynn Yard|~Moore|~North Norman|Norman|"
        "~OU Campus Event|~Noble|Purcell|Pauls Valley, Ardmore and Fort Worth",
        "open",
    )
    section(
        "HF",
        "Wichita and Newton|Guthrie|Edmond|~Edmond 15th St|~Britton|~NE 50th|~Nowers Yard|Santa Fe Depot",
        "vision",
    )

    section(
        "RTA",
        "Edmond|Edmond 15th St|Britton|NE 50th|~Nowers Yard|Santa Fe Depot|+1480,1095|"
        "SW 59th|+1480,1255|~Flynn Yard|Moore|North Norman|Norman|OU Campus Event",
        "vision",
    )

    # =========================================================================
    # 2. UNION PACIFIC FREIGHT + SOURCED WEST RAIL STUDY (UP OKC Sub)
    # =========================================================================
    section(
        "UP",
        "Enid and Wichita@190,195|Okarche@190,445|El Reno@190,760|"
        "Minco@190,1135|Chickasha@190,1485|Duncan and Fort Worth@190,1680",
    )
    section(
        "UP",
        "El Reno|+355,925|~Yukon@465,925|~Bethany@615,925|+695,925|+865,1095|"
        "~Stockyards / Union Station@905,1095|+1426,1095|+1480,1095|Harter Yard@1770,1095",
    )

    # =========================================================================
    # 3. STILLWATER CENTRAL (SLWC) FREIGHT + OKC–TULSA INTERCITY RAIL STUDY
    #    (Sooner Sub — ODOT / FRA Long-Distance Study) & AIRPORT RAIL STUDY
    # =========================================================================
    section(
        "SLWC",
        "Sapulpa and Tulsa@2420,305|~Luther@2285,440|~Jones@2150,575|"
        "+1905,820|Del City@1905,1095|+1905,1125|+1775,1255|+1480,1255|"
        "~Will Rogers World Airport@990,1255|~Wheatland@845,1255|+825,1255|"
        "~Mustang@725,1355|Tuttle@625,1455|+595,1485|Chickasha|+135,1540|Lawton and Snyder@80,1595",
    )

    # Sourced OKC–Tulsa Intercity Rail (Sooner Sub — FRA DFW–OKC–Tulsa–St. Louis–NYC Long-Distance Study)
    section(
        "TL",
        "Santa Fe Depot|+1480,1095|Harter Yard|Del City|+1905,820|Jones|Luther|Sapulpa and Tulsa",
        "proposal",
    )

    # =========================================================================
    # 4. ARKANSAS–OKLAHOMA RAILROAD (AOK — Choctaw Line)
    # =========================================================================
    section(
        "AOK",
        "Harter Yard|Del City|~Midwest City@2045,1095|~Tinker AFB@2190,1095|"
        "~Choctaw@2315,1095|Shawnee@2505,1095",
    )

    # Sourced RTA Phase 2/3 Regional Rail Conversion Studies (East AOK, West UP, Airport SLWC)
    section(
        "RTAE",
        "El Reno|+355,925|Yukon|Bethany|+695,925|+865,1095|Stockyards / Union Station|"
        "+1426,1095|+1480,1095|Harter Yard|Del City|Midwest City|Tinker AFB|Choctaw",
        "proposal",
    )
    section(
        "RTAE",
        "Santa Fe Depot|+1480,1095|~SW 59th|+1480,1255|Will Rogers World Airport|Wheatland|+825,1255|Mustang",
        "proposal",
    )

    # =========================================================================
    # 5. OKLAHOMA RAILWAY MUSEUM (Heritage Excursion Line — ex-MKT / Katy)
    # =========================================================================
    section(
        "ORM",
        "Oakwood Depot@1805,540|NE 23rd Heritage@1805,610|NE 16th (ex-Katy)@1805,680",
        "limited",
    )

    # =========================================================================
    # 6. OKC STREETCAR — ALL 22 EXISTING STOPS + 2060 VISION EXTENSIONS
    #    (Innovation District / OU Health & MAPS 4 Multipurpose Stadium)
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
        "open",
    )
    section(
        "SB",
        "Century Center|Bricktown|Mickey Mantle|+1765,898|East Bricktown|+1765,1008|"
        "Ballpark|Santa Fe Hub|Arena|+1225,1008|+1215,998|Century Center",
        "open",
    )
    # 2060 Vision Streetcar Extensions (ACOG / City Long-Range Plans)
    section(
        "SD",
        "Art Park|+1490,635|Innovation District@1575,550",
        "vision",
    )
    section(
        "SD",
        "Ballpark|+1645,1008|MAPS 4 Stadium@1680,1043",
        "vision",
    )

    # =========================================================================
    # 7. BUS RAPID TRANSIT (BRT) NETWORK — BUILT-OUT 2060 CORRIDORS
    # =========================================================================
    # Active today: EMBARK RAPID NW
    section(
        "BNW",
        "Meridian & Expressway@435,120|NW 63rd & Meridian@515,200|"
        "NW 56th & Portland@595,280|Penn Square@675,360|"
        "Classen Curve@755,440|Uptown 23rd@755,525|Classen & NW 13th@755,615|"
        "+755,755|+795,755|Transit Center@1045,755",
        "open",
    )

    # Built-out MAPS 4 NE–South BRT
    section(
        "BNS",
        "Adventure District / Zoo@1745,380|Metro Tech@1665,460|"
        "Innovation District|+1525,600|+1525,715|+1445,795|"
        "+1345,795|Broadway Avenue|~Federal Courthouse|Transit Center South|+995,795|"
        "+930,860|+930,985|+1125,1180|Capitol Hill@1125,1215|"
        "INTEGRIS Southwest@1125,1320|OCCC@1045,1400|SW 89th & Portland@965,1480",
        "vision",
    )

    # Built-out ONE Transit East Regional BRT
    section(
        "BE",
        "Santa Fe Hub|+1426,1095|+1480,1095|Harter Yard|Del City|Midwest City|Tinker AFB",
        "vision",
    )

    # Built-out ONE Transit West Regional BRT (Downtown -> Council/NW 10th -> Bethany -> Yukon)
    section(
        "BW",
        "Transit Center|+795,755|+755,755|Council & NW 10th@655,755|+615,795|Bethany|Yukon",
        "vision",
    )

    # Built-out ONE Transit Airport Rapid BRT (Downtown -> Capitol Hill -> Will Rogers World Airport)
    section(
        "BA",
        "Transit Center South|+995,795|+930,860|+930,985|+1125,1180|Capitol Hill|+1085,1255|"
        "Will Rogers World Airport",
        "vision",
    )

    # EMBARK Route 024 — Norman Express (peak OU Health / Innovation District commuter link via W. Main & 24th NW)
    section(
        "NEX",
        "Norman Transit Center@1540,1485|+1540,1445|W. Main & 24th NW@1315,1445|"
        "+1315,1220|+1540,1220|+1540,585|Innovation District|+1540,515|+795,515|+795,755|Transit Center",
        "limited",
    )

    # Go Norman Transit Plan — High-Frequency Main–Campus Rapid Transit (Westheimer Airport -> W. Main -> Norman TC -> OU Campus -> OU Research Campus)
    section(
        "NBRT",
        "Max Westheimer Airport@1315,1375|W. Main & 24th NW|+1540,1445|"
        "Norman Transit Center|+1540,1555|OU Campus Event|OU Campus / Campus Corner@1395,1555|"
        "+1345,1555|OU Research Campus@1345,1625",
        "vision",
    )

    # =========================================================================
    # 8. INTERCHANGE COMPLEXES & STATION METADATA
    # =========================================================================
    links: list[list[str]] = [
        ["santa-fe-depot", "santa-fe-hub", "internal"],
        ["transit-center", "transit-center-south", "internal"],
        ["norman", "norman-transit-center", "walk"],
    ]

    for sid in (
        "edmond",
        "santa-fe-depot",
        "santa-fe-hub",
        "norman",
        "norman-transit-center",
        "w-main-24th-nw",
        "ou-campus-event",
        "purcell",
        "el-reno",
        "chickasha",
        "harter-yard",
        "del-city",
        "tinker-afb",
        "yukon",
        "bethany",
        "transit-center",
        "transit-center-south",
        "broadway-avenue",
        "art-park",
        "innovation-district",
        "ballpark",
        "century-center",
        "arena",
        "capitol-hill",
        "will-rogers-world-airport",
    ):
        nodes[sid]["kind"] = "ring"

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

    nodes["transit-center-south"]["name"] = ""
    nodes["ou-campus-event"]["limited"] = True
    nodes["ou-campus-event"]["name"] = "OU Campus (Game Day)"
    nodes["oakwood-depot"]["name"] = "Oakwood Depot (Rail Museum)"
    nodes["will-rogers-world-airport"]["badges"] = ["airport"]

    label_overrides: dict[str, str] = {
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
        "norman-transit-center": "E",
        "w-main-24th-nw": "W",
        "max-westheimer-airport": "W",
        "ou-campus-event": "SE",
        "ou-campus-campus-corner": "N",
        "ou-research-campus": "W",
        "noble": "E",
        "purcell": "E",
        "pauls-valley-ardmore-and-fort-worth": "E",
        # West & SW
        "enid-and-wichita": "E",
        "okarche": "E",
        "el-reno": "W",
        "minco": "W",
        "chickasha": "W",
        "duncan-and-fort-worth": "E",
        "lawton-and-snyder": "E",
        "yukon": "N",
        "bethany": "SW",
        "council-nw-10th": "N",
        "stockyards-union-station": "N",
        "will-rogers-world-airport": "N",
        "wheatland": "NW",
        "mustang": "NW",
        "tuttle": "NW",
        # East & NE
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
        # Streetcar (22 existing + 2 vision)
        "east-bricktown": "E",
        "ballpark": "N",
        "maps-4-stadium": "W",
        "arena": "S",
        "scissortail-park": "N",
        "myriad-gardens": "E",
        "library": "E",
        "transit-center": "NW",
        "federal-courthouse": "S",
        "broadway-avenue": "S",
        "automobile-alley": "E",
        "art-park": "SE",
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
        # BRT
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
                {"text": "CLEVELAND COUNTY", "x": 1150, "y": 1525},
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
            "title": "OKC – Norman 2060 Vision",
            "subtitle": "Sourced regional rail, streetcar, BRT & freight build-out  ·  Tiered by 2060 likelihood  ·  Not to scale",
            "orientation": "landscape",
            "metroLabel": "OKC Streetcar & vision extensions",
            "brtLabel": "Bus Rapid Transit (EMBARK / MAPS 4 / RTA)",
            "freightLabel": "Active freight railroad (muted owner scheme)",
            "visionLabel": "2060 built-out (moderate–high likelihood)",
            "proposalLabel": "Sourced study (lower / conditional likelihood)",
            "limitedNote": "Peak commuter express bus, seasonal heritage or game-day stop",
            "stations": nodes,
            "lines": lines,
            "routes": routes,
            "links": links,
            "water": water,
            "boundaries": boundaries,
            "sources": SOURCES,
            "notes": (
                "Sourced 2060 Central Oklahoma rail, streetcar, BRT, and freight build-out with minimal wishcasting. "
                "Pastel-core 'vision' corridors denote moderate–high likelihood projects in active federal/regional "
                "pipelines (FRA Corridor ID Heartland Flyer to Wichita/Newton, ONE Transit N–S Commuter Rail, MAPS 4 "
                "NE–South BRT, RTA East/West/Airport BRT, and Innovation District/MAPS 4 Stadium streetcar extensions). "
                "Pecked hollow-rail 'proposal' corridors denote sourced lower/conditional likelihood studies (ODOT/FRA "
                "Long-Distance OKC–Tulsa Sooner Sub rail and ACOG/RTA Phase 2–3 East/West/Airport rail conversions)."
            ),
        }
    )

    write_json(ROOT / "web/okc-norman-2060.json", project)
    unpack(project, ROOT / "examples/okc-norman-2060")
    print(f"Built OKC-Norman 2060 Vision example: {len(project['stations'])} nodes, {len(project['routes'])} sections, synced examples/okc-norman-2060/.")
    return project


if __name__ == "__main__":
    build_okc_norman_2060()
