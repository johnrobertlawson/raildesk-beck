#!/usr/bin/env python3
"""Compile the curated Tyne-Wear-Tees regional schematic into web/tyne-wear-tees.json and examples/tyne-wear-tees/.

Conventions:
  - Name@x,y anchors a station on the schematic coordinate grid.
  - +x,y places an invisible octilinear bend point (kind='via').
  - ~Name indicates a route runs through without a depicted call.
  - Every segment between consecutive anchors must be strictly horizontal, vertical, or 45 degrees.
"""
from __future__ import annotations

import re
import unicodedata
from pathlib import Path
from typing import Any

from railmap import ROOT, normalize_project, unpack, write_json

SOURCES = [
    ["Tyne and Wear Metro network & stations", "https://www.nexus.org.uk/metro"],
    ["Northumberland Line stations & timetable", "https://www.northumberlandline.uk/"],
    ["Northern Rail North East & Tees Valley routes", "https://www.northernrailway.co.uk/travel/timetables"],
    ["East Coast Main Line regional stations", "https://www.lner.co.uk/the-east-coast-experience/our-route/"],
    ["Grand Central Sunderland–London route (incl. Seaham calls)", "https://www.grandcentralrail.com/"],
    ["TransPennine Express Redcar / Saltburn – York – Manchester Airport", "https://www.tpexpress.co.uk/timetables"],
    ["Esk Valley Railway (Middlesbrough–Whitby & all 14 stations)", "https://www.eskvalleyrailway.co.uk/"],
    ["North Yorkshire Moors Railway (Pickering–Grosmont–Whitby)", "https://www.nymr.co.uk/"],
    ["Wensleydale Railway (Northallerton–Leeming Bar–Leyburn–Redmire)", "https://wensleydale-railway.co.uk/"],
    ["Washington Metro Loop & Leamside Line proposals", "https://www.northeast-ca.gov.uk/"],
    ["Design touchstone: February 2000 London Underground pocket map", "https://foi.tfl.gov.uk/FOI-3352-2425/Pocket%20Tube%20Map%20-%20February%202000.pdf"],
]

# Tuple format: (display_name, hex_color, line_style)
# line_style: "solid" (heavy rail) or "double" (Metro / DLR parallel track)
# High-contrast Beck palette with every adjacent operator/corridor in a distinct hue family
PALETTE = {
    "EC": ("East Coast Main Line", "#c8102e", "solid"),
    "TV": ("Tyne Valley", "#1d4ed8", "solid"),
    "NL": ("Northumberland Line", "#e85d04", "solid"),
    "SD": ("Hartlepool – Darlington (Sundays)", "#9a4b12", "solid"),
    "DC": ("Durham Coast, Tyne Valley & Esk Valley", "#7b2cbf", "solid"),
    "TS": ("Tees Valley & Bishop Line", "#9a4b12", "solid"),
    "GC": ("Grand Central · Sunderland – London", "#1f2937", "solid"),
    "NY": ("TransPennine Express · Redcar / Saltburn – York", "#0095d9", "solid"),
    "MG": ("Metro · Green Line", "#009a44", "double"),
    "MY": ("Metro · Yellow Line", "#e6a100", "double"),
    "NYMR": ("North Yorkshire Moors Railway", "#4d7c0f", "solid"),
    "WR": ("Wensleydale Railway", "#0f766e", "solid"),
    "WM": ("Washington Metro Loop (proposed)", "#db2777", "double"),
    "LR": ("Leamside Line (proposed)", "#64748b", "solid"),
}


def slug_id(name: str) -> str:
    norm = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", norm).strip("-")


def build_tyne_wear_tees() -> dict[str, Any]:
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

    # 1. East Coast Main Line (ECML) Spine & Northumberland Coast Local
    section(
        "EC",
        "York and London@765,1825|Northallerton@765,1700|Darlington@765,1370|"
        "Durham@765,1030|Chester-le-Street@765,935|Newcastle@765,735|"
        "Manors Rail@805,695|+805,605|Cramlington@805,470|Morpeth@805,270|"
        "~Pegswood@805,225|~Widdrington@805,180|~Acklington@805,135|Alnmouth@805,90|"
        "Berwick and Edinburgh@805,30",
    )
    section(
        "EC",
        "Morpeth|Pegswood|Widdrington|Acklington|Alnmouth|Chathill@850,45",
        "limited",
    )

    # 2. Northumberland Line (reopened corridor diverging 45° NE at Benton North Jct)
    #    plus Phase 2 proposed extension (Woodhorn & Newbiggin-by-the-Sea)
    section(
        "NL",
        "Newcastle|Manors Rail|+805,605|Northumberland Park Rail@1005,405|"
        "Seaton Delaval@1075,335|Newsham@1145,265|Blyth Bebside@1215,265|"
        "Bedlington@1285,265|Ashington@1355,265",
    )
    section(
        "NL",
        "Ashington|Woodhorn@1435,265|Newbiggin-by-the-Sea@1515,265",
        "proposal",
    )

    # 3. Tyne Valley Line (Carlisle - Hexham - Metrocentre - Newcastle)
    #    Fast Carlisle services skip Dunston (served by hourly DC Hexham-Sunderland stopper)
    section(
        "TV",
        "Carlisle@10,1045|Wetheral@45,1010|Brampton@80,975|Haltwhistle@115,940|"
        "Bardon Mill@150,905|Haydon Bridge@185,870|Hexham@220,835|Corbridge@270,835|"
        "Riding Mill@320,835|Stocksfield@370,835|Prudhoe@420,835|Wylam@470,835|"
        "Blaydon@520,835|Metrocentre@570,835|~Dunston@620,835|+665,835|Newcastle Tyne@730,770",
    )

    # 4. Durham Coast, Tyne Valley & Esk Valley Northern line:
    #    Uniform Woodford-style semi-termini (solid -> O -> piped) at BOTH Hexham and Nunthorpe;
    #    runs straight east through Thornaby and Middlesbrough O-O hubs before peeling SE at Guisborough Jct.
    section(
        "DC",
        "Carlisle|Wetheral|Brampton|Haltwhistle|Bardon Mill|Haydon Bridge|Hexham",
        "limited",
    )
    section(
        "DC",
        "Hexham|Corbridge|Riding Mill|Stocksfield|Prudhoe|Wylam|Blaydon|Metrocentre|Dunston|"
        "+665,835|Newcastle Tyne|+765,770|+810,815|Heworth Rail@950,815|~Pelaw@1000,865|"
        "~Fellgate@1050,915|~Brockley Whins@1110,915|~East Boldon@1175,915|~Seaburn@1235,915|"
        "+1350,915|~Stadium of Light@1350,942|~St Peter's@1350,972|Sunderland@1350,1010|"
        "+1350,1075|Seaham@1350,1110|Horden@1350,1148|Hartlepool@1350,1186|"
        "Seaton Carew@1350,1228|+1350,1280|Billingham@1260,1280|Stockton@1185,1280|"
        "+1275,1370|Thornaby@1318,1370|Middlesbrough@1395,1370|+1435,1370|+1475,1410|"
        "James Cook@1475,1455|Marton@1475,1500|Gypsy Lane@1475,1545|Nunthorpe@1475,1590",
    )
    section(
        "DC",
        "Nunthorpe|Great Ayton@1475,1635|Battersby@1475,1680|+1475,1730|"
        "Kildale@1525,1730|Commondale@1575,1730|Castleton Moor@1625,1730|"
        "Danby@1675,1730|Lealholm@1725,1730|Glaisdale@1775,1730|"
        "Egton@1825,1730|Grosmont@1875,1730|Sleights@1938,1730|"
        "Ruswarp@2006,1730|Whitby@2058,1730",
        "limited",
    )

    # 5. Bishop Line & Tees Valley Line (Darlington 2-O hub -> Teesside Airport closed -> Saltburn)
    section(
        "TS",
        "Bishop Auckland@515,1120|Shildon@565,1170|Newton Aycliffe@615,1220|"
        "Heighington@665,1270|North Road@715,1320|Darlington|Darlington East@805,1370|"
        "Dinsdale@860,1370|~Teesside Airport@920,1370|Allens West@988,1370|"
        "Eaglescliffe@1055,1370|~Eaglescliffe South@1095,1370|+1275,1370|"
        "Thornaby|Middlesbrough|+1435,1370|South Bank@1525,1370|"
        "Redcar Central@1600,1370|Redcar East@1680,1370|Longbeck@1765,1370|"
        "Marske@1850,1370|Saltburn@1920,1370",
    )

    # Rare Sunday through trains: Hartlepool - Stockton - Eaglescliffe - Darlington
    section(
        "SD",
        "Hartlepool|Seaton Carew|+1350,1280|Billingham|Stockton|+1145,1280|"
        "Eaglescliffe|Allens West|~Teesside Airport|Dinsdale|Darlington East",
        "limited",
    )

    # 6. Grand Central (Sunderland GC dedicated O-O -> Seaham -> Hartlepool -> Eaglescliffe -> Northallerton -> London)
    #    & TransPennine Express (Woodford semi-terminus: solid hourly to Redcar Central, piped limited to Saltburn)
    section(
        "GC",
        "Sunderland GC@1395,1010|+1395,1030|+1350,1075|Seaham|~Horden|Hartlepool|"
        "~Seaton Carew|+1350,1280|~Billingham|~Stockton|Eaglescliffe South|"
        "~Yarm@995,1470|Northallerton|York and London",
    )
    section(
        "NY",
        "Redcar Central|~South Bank|+1435,1370|Middlesbrough|Thornaby|+1275,1370|"
        "Eaglescliffe South|Yarm|Northallerton|York and London",
    )
    section(
        "NY",
        "Redcar Central|~Redcar East|~Longbeck|~Marske|Saltburn",
        "limited",
    )

    # 7. Heritage Railways: North Yorkshire Moors Railway (Pickering - Grosmont - Whitby)
    #    & Wensleydale Railway (45° NE terminus at Northallerton West with perpendicular 45° SE walk link)
    section(
        "NYMR",
        "Pickering@1875,1890|Levisham@1875,1850|Newtondale Halt@1875,1810|"
        "Goathland@1875,1770|Grosmont|~Sleights|~Ruswarp|Whitby",
        "limited",
    )
    section(
        "WR",
        "Northallerton West@715,1650|+675,1690|Scruton@630,1690|Leeming Bar@565,1690|"
        "Bedale@500,1690|Finghall Lane@435,1690|Leyburn@370,1690|Redmire@305,1690",
        "limited",
    )

    # 8. Tyne & Wear Metro — Green Line (double-line Metro style)
    section(
        "MG",
        "Newcastle Airport@305,360|Callerton Parkway@360,360|Bank Foot@415,360|"
        "Kingston Park@470,360|Fawdon@525,360|Wansbeck Road@580,360|"
        "+635,360|Regent Centre@665,390|South Gosforth@695,420|"
        "Ilford Road@695,460|West Jesmond@695,500|Jesmond@695,540|"
        "Haymarket@695,578|Monument@695,615|Central Station@695,735|"
        "Gateshead@695,865|Gateshead Stadium@840,865|Felling@895,865|"
        "Heworth Metro@950,865|Pelaw|"
        "Fellgate|Brockley Whins|East Boldon|Seaburn|+1350,915|"
        "Stadium of Light|St Peter's|Sunderland|"
        "Park Lane@1300,1060|University@1235,1060|Millfield@1170,1060|"
        "Pallion@1105,1060|South Hylton@1040,1060",
    )

    # 9. Tyne & Wear Metro — Yellow Line (Monument offset 45° 2-O; compact equispaced coast; due-east South Shields)
    section(
        "MY",
        "St James@605,650|Monument EW@730,650|Manors Metro@868,650|Byker@913,650|"
        "Chillingham Road@958,650|Walkergate@1003,650|Wallsend@1048,650|"
        "Hadrian Road@1093,650|Howdon@1138,650|Percy Main@1184,650|"
        "Meadow Well@1230,650|North Shields@1275,650|Tynemouth@1335,590|"
        "Cullercoats@1335,512|Whitley Bay@1335,435|Monkseaton@1275,375|"
        "West Monkseaton@1190,375|Shiremoor@1105,375|Northumberland Park Metro@1005,375|"
        "Palmersville@958,375|Benton@910,375|Four Lane Ends@858,375|"
        "Longbenton@760,375|+740,375|South Gosforth",
    )
    section(
        "MY",
        "South Gosforth|Ilford Road|West Jesmond|Jesmond|Haymarket|Monument|Central Station|"
        "Gateshead|Gateshead Stadium|Felling|Heworth Metro|Pelaw|"
        "Hebburn@1050,815|Jarrow@1105,815|Bede@1160,815|Simonside@1215,815|"
        "Tyne Dock@1270,815|Chichester@1325,815|South Shields@1380,815",
    )

    # 10. Proposed Corridors (Washington Metro Loop dashed double-line; Leamside 45° SW into Darlington East O)
    section(
        "WM",
        "Pelaw|Follingsby@915,950|Washington North@915,990|Washington South@915,1030|"
        "+945,1060|South Hylton",
        "proposal",
    )
    section(
        "LR",
        "Pelaw|Follingsby|Washington North|Washington South|Fencehouses@915,1125|"
        "Durham Leamside@915,1215|+915,1260|Darlington East",
        "proposal",
    )

    def update(key: str, **kwargs: Any) -> None:
        nodes[slug_id(key)].update(**kwargs)

    # Continuation arrows at negotiable regional limits
    for name in ("York and London", "Berwick and Edinburgh", "Carlisle"):
        update(name, kind="arrow")

    # Interchange, junction, Woodford semi-terminus, and shared-terminus rings ONLY
    for name in (
        "Newcastle",
        "Newcastle Tyne",
        "Central Station",
        "Monument",
        "Monument EW",
        "South Gosforth",
        "Manors Rail",
        "Manors Metro",
        "Alnmouth",
        "Northumberland Park Rail",
        "Northumberland Park Metro",
        "Hexham",
        "Heworth Rail",
        "Heworth Metro",
        "Pelaw",
        "Sunderland",
        "Sunderland GC",
        "South Hylton",
        "Hartlepool",
        "Stockton",
        "Eaglescliffe",
        "Eaglescliffe South",
        "Thornaby",
        "Middlesbrough",
        "Redcar Central",
        "Saltburn",
        "Darlington",
        "Darlington East",
        "Northallerton",
        "Northallerton West",
        "Nunthorpe",
        "Grosmont",
        "Whitby",
        "Washington South",
    ):
        update(name, kind="ring")

    # Temporarily closed station (classic Tube red X + strikethrough)
    update("Teesside Airport", closed=True)

    # Restricted / infrequent / seasonal heritage service calls (†)
    for name in (
        "Pegswood",
        "Widdrington",
        "Acklington",
        "Chathill",
        "Wetheral",
        "Brampton",
        "Bardon Mill",
        "South Bank",
        "Great Ayton",
        "Battersby",
        "Kildale",
        "Commondale",
        "Castleton Moor",
        "Danby",
        "Lealholm",
        "Glaisdale",
        "Egton",
        "Grosmont",
        "Sleights",
        "Ruswarp",
        "Whitby",
        "Goathland",
        "Newtondale Halt",
        "Levisham",
        "Pickering",
        "Northallerton West",
        "Scruton",
        "Leeming Bar",
        "Bedale",
        "Finghall Lane",
        "Leyburn",
        "Redmire",
    ):
        update(name, limited=True)

    # External off-map transport mode badges only (rail & Metro are drawn explicitly on the map)
    update("Newcastle Airport", badges=["airport"])
    update("North Shields", badges=["ferry"])
    update("South Shields", badges=["ferry"])

    # Clean complex port names for fused white O-O stadiums & walk complexes
    update("Newcastle Tyne", name="")
    update("Monument EW", name="")
    update("Manors Rail", name="Manors")
    update("Manors Metro", name="Manors (Metro)")
    update("Heworth Rail", name="Heworth")
    update("Heworth Metro", name="")
    update("Northumberland Park Rail", name="Northumberland Park")
    update("Northumberland Park Metro", name="")
    update("Sunderland", name="")
    update("Sunderland GC", name="Sunderland")
    update("Darlington East", name="")
    update("Eaglescliffe", name="Eaglescliffe")
    update("Eaglescliffe South", name="")
    update("Durham Leamside", name="Durham (Leamside)")

    # Curated label placements (strictly honoring calling-side parity on all partial-stop bundles)
    label_sides = {
        "York and London": "S",
        "Northallerton": "E",
        "Northallerton West": "NW",
        "Darlington": "W",
        "Durham": "W",
        "Chester-le-Street": "W",
        "Newcastle": "E",
        "Central Station": "W",
        "Monument": "W",
        "St James": "W",
        "Manors Rail": "E",
        "Manors Metro": "N",
        "Cramlington": "W",
        "Morpeth": "W",
        "Pegswood": "W",
        "Widdrington": "W",
        "Acklington": "W",
        "Alnmouth": "W",
        "Chathill": "E",
        "Berwick and Edinburgh": "N",
        "Northumberland Park Rail": "SE",
        "Seaton Delaval": "NW",
        "Newsham": "NW",
        "Blyth Bebside": "N",
        "Bedlington": "S",
        "Ashington": "N",
        "Woodhorn": "S",
        "Newbiggin-by-the-Sea": "E",
        "Carlisle": "SW",
        "Wetheral": "NW",
        "Brampton": "SE",
        "Haltwhistle": "NW",
        "Bardon Mill": "SE",
        "Haydon Bridge": "NW",
        "Hexham": "N",
        "Corbridge": "S",
        "Riding Mill": "N",
        "Stocksfield": "S",
        "Prudhoe": "N",
        "Wylam": "S",
        "Blaydon": "N",
        "Metrocentre": "S",
        "Dunston": "S",
        "Newcastle Airport": "W",
        "Callerton Parkway": "N",
        "Bank Foot": "S",
        "Kingston Park": "N",
        "Fawdon": "S",
        "Wansbeck Road": "N",
        "Regent Centre": "SW",
        "South Gosforth": "W",
        "Ilford Road": "W",
        "West Jesmond": "W",
        "Jesmond": "W",
        "Haymarket": "W",
        "Gateshead": "SW",
        "Gateshead Stadium": "S",
        "Felling": "S",
        "Heworth Rail": "NW",
        "Pelaw": "S",
        "Byker": "S",
        "Chillingham Road": "N",
        "Walkergate": "S",
        "Wallsend": "N",
        "Hadrian Road": "S",
        "Howdon": "N",
        "Percy Main": "S",
        "Meadow Well": "N",
        "North Shields": "S",
        "Tynemouth": "E",
        "Cullercoats": "E",
        "Whitley Bay": "E",
        "Monkseaton": "N",
        "West Monkseaton": "S",
        "Shiremoor": "N",
        "Palmersville": "N",
        "Benton": "S",
        "Four Lane Ends": "N",
        "Longbenton": "NW",
        "Hebburn": "N",
        "Jarrow": "S",
        "Bede": "N",
        "Simonside": "S",
        "Tyne Dock": "N",
        "Chichester": "S",
        "South Shields": "E",
        "Fellgate": "SW",
        "Brockley Whins": "S",
        "East Boldon": "S",
        "Seaburn": "S",
        "Stadium of Light": "W",
        "St Peter's": "W",
        "Sunderland GC": "E",
        "Park Lane": "S",
        "University": "N",
        "Millfield": "S",
        "Pallion": "N",
        "South Hylton": "N",
        "Seaham": "E",
        "Horden": "E",
        "Hartlepool": "E",
        "Seaton Carew": "W",
        "Billingham": "N",
        "Stockton": "N",
        "Thornaby": "S",
        "Middlesbrough": "N",
        "South Bank": "N",
        "Redcar Central": "S",
        "Redcar East": "N",
        "Longbeck": "N",
        "Marske": "N",
        "Saltburn": "E",
        "Bishop Auckland": "W",
        "Shildon": "SW",
        "Newton Aycliffe": "SW",
        "Heighington": "SW",
        "North Road": "SW",
        "Dinsdale": "S",
        "Teesside Airport": "N",
        "Allens West": "S",
        "Eaglescliffe": "NW",
        "Yarm": "SE",
        "James Cook": "W",
        "Marton": "W",
        "Gypsy Lane": "W",
        "Nunthorpe": "E",
        "Great Ayton": "W",
        "Battersby": "W",
        "Kildale": "S",
        "Commondale": "N",
        "Castleton Moor": "S",
        "Danby": "N",
        "Lealholm": "S",
        "Glaisdale": "N",
        "Egton": "S",
        "Grosmont": "N",
        "Sleights": "N",
        "Ruswarp": "N",
        "Whitby": "E",
        "Goathland": "E",
        "Newtondale Halt": "E",
        "Levisham": "E",
        "Pickering": "E",
        "Scruton": "S",
        "Leeming Bar": "N",
        "Bedale": "S",
        "Finghall Lane": "N",
        "Leyburn": "S",
        "Redmire": "W",
        "Follingsby": "W",
        "Washington North": "W",
        "Washington South": "W",
        "Fencehouses": "W",
        "Durham Leamside": "E",
    }
    for name, side in label_sides.items():
        update(name, label=side)

    links = [
        [slug_id(a), slug_id(b), kind]
        for a, b, kind in [
            ("Central Station", "Newcastle Tyne", "internal"),
            ("Newcastle Tyne", "Newcastle", "internal"),
            ("Monument", "Monument EW", "internal"),
            ("Heworth Rail", "Heworth Metro", "internal"),
            ("Northumberland Park Rail", "Northumberland Park Metro", "internal"),
            ("Sunderland", "Sunderland GC", "internal"),
            ("Darlington", "Darlington East", "internal"),
            ("Eaglescliffe", "Eaglescliffe South", "internal"),
            ("Manors Rail", "Manors Metro", "walk"),
            ("Northallerton", "Northallerton West", "walk"),
        ]
    ]

    # Schematic River Tyne, River Wear & River Tees ribbons
    water = [
        {
            "id": "river-tyne",
            "name": "River Tyne",
            "kind": "river",
            "width": 16,
            "radius": 38,
            "points": [
                [130, 792],
                [775, 792],
                [832, 735],
                [1365, 735],
                [1425, 675],
            ],
            "label": {"text": "River Tyne", "x": 420, "y": 792, "angle": 0, "size": 12.5},
        },
        {
            "id": "river-wear",
            "name": "River Wear",
            "kind": "river",
            "width": 13,
            "radius": 35,
            "points": [
                [650, 995],
                [700, 1045],
                [840, 1045],
                [900, 985],
                [1450, 985],
            ],
            "label": {"text": "River Wear", "x": 1150, "y": 985, "angle": 0, "size": 11.5},
        },
        {
            "id": "river-tees",
            "name": "River Tees",
            "kind": "river",
            "width": 14,
            "radius": 38,
            "points": [
                [650, 1445],
                [1120, 1445],
                [1240, 1325],
                [1485, 1325],
                [1535, 1275],
            ],
            "label": {"text": "River Tees", "x": 850, "y": 1445, "angle": 0, "size": 12},
        },
    ]

    notes = [
        "Scope: Tyne-Wear-Tees regional rail, Tyne & Wear Metro, Grand Central (incl. Seaham calls), TransPennine Express, Tees/Esk Valley corridors, and connecting heritage lines (North Yorkshire Moors Railway; Wensleydale Railway), composed on a balanced square sheet.",
        "Line styles: solid strokes show heavy rail; double parallel lines show Tyne & Wear Metro (hollow white cores preserved through stations); piped chequered strokes mark limited/heritage schedules; dashed strokes show proposed corridors.",
        "Interchanges & semi-termini: uniform Beck O-rings (~3x track width), explicit linked complexes at Newcastle/Central Station (3-O), Monument (offset 45° 2-O showing separate N–S and E–W Yellow platforms), Darlington (2-O with 45° Leamside arrival), Sunderland (2-O), and Eaglescliffe (2-O); consistent Woodford-style solid→O→piped semi-termini at Hexham, Nunthorpe, and Redcar Central.",
        "Closed & restricted stations: Teesside Airport carries the classic Tube red × and struck-through label (temporarily closed since May 2022); South Bank† marks restricted calls (eastbound Platform 2 closure); Wensleydale Railway terminates at 45° NE into Northallerton West† with a perpendicular 45° SE walking interchange to Northallerton.",
    ]

    lines_dict = {}
    for k, (name, color, style) in PALETTE.items():
        entry: dict[str, str] = {"name": name, "color": color}
        if style == "double":
            entry["style"] = "double"
        lines_dict[k] = entry

    project = {
        "version": 1,
        "title": "Tyne-Wear-Tees Rail",
        "subtitle": "Regional rail, Tyne & Wear Metro & heritage connections  ·  Beck schematic edition",
        "orientation": "square",
        "stations": nodes,
        "lines": lines_dict,
        "routes": routes,
        "links": links,
        "water": water,
        "sources": SOURCES,
        "notes": notes,
    }
    return normalize_project(project)


if __name__ == "__main__":
    compiled = build_tyne_wear_tees()
    write_json(ROOT / "web" / "tyne-wear-tees.json", compiled)
    unpack(compiled, ROOT / "examples" / "tyne-wear-tees")
    print(
        f"Built Tyne-Wear-Tees example: {len(compiled['stations'])} nodes, "
        f"{len(compiled['routes'])} sections, synced examples/tyne-wear-tees/."
    )
