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
    ["Grand Central Sunderland–London route", "https://www.grandcentralrail.com/"],
    ["Esk Valley Railway (Middlesbrough–Whitby & all 14 stations)", "https://www.eskvalleyrailway.co.uk/"],
    ["North Yorkshire Moors Railway (Pickering–Grosmont–Whitby)", "https://www.nymr.co.uk/"],
    ["Wensleydale Railway (Northallerton–Leeming Bar–Leyburn–Redmire)", "https://wensleydale-railway.co.uk/"],
    ["Washington Metro Loop & Leamside Line proposals", "https://www.northeast-ca.gov.uk/"],
    ["Design touchstone: February 2000 London Underground pocket map", "https://foi.tfl.gov.uk/FOI-3352-2425/Pocket%20Tube%20Map%20-%20February%202000.pdf"],
]

# Tuple format: (display_name, hex_color, line_style)
# line_style: "solid" (heavy rail) or "double" (Metro / DLR parallel track)
PALETTE = {
    "EC": ("East Coast Main Line", "#c8102e", "solid"),
    "GC": ("Grand Central · Sunderland – London", "#334155", "solid"),
    "TV": ("Tyne Valley", "#1665ab", "solid"),
    "NL": ("Northumberland Line", "#0e7490", "solid"),
    "DC": ("Durham Coast, Tyne Valley & Esk Valley", "#674495", "solid"),
    "TS": ("Tees Valley & Bishop Line", "#994409", "solid"),
    "SD": ("Hartlepool – Darlington (Sundays)", "#994409", "solid"),
    "NY": ("TransPennine Express · Saltburn – York", "#c2185b", "solid"),
    "MG": ("Metro · Green Line", "#009a44", "double"),
    "MY": ("Metro · Yellow Line", "#e6a100", "double"),
    "NYMR": ("North Yorkshire Moors Railway", "#3f6212", "solid"),
    "WR": ("Wensleydale Railway", "#881337", "solid"),
    "WM": ("Washington Metro Loop (proposed)", "#d2691e", "double"),
    "LR": ("Leamside Line (proposed)", "#7b5aa6", "solid"),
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
        "York and London@765,1740|Northallerton@765,1570|Darlington@765,1320|"
        "+765,1130|Durham@765,960|Chester-le-Street@765,860|Newcastle@765,610|"
        "Manors Rail@805,570|+805,445|Cramlington@805,340|Morpeth@805,165|"
        "~Pegswood@805,115|~Widdrington@805,65|~Acklington@805,15|Alnmouth@805,-35|"
        "Berwick and Edinburgh@805,-105",
    )
    section(
        "EC",
        "Morpeth|Pegswood|Widdrington|Acklington|Alnmouth|Chathill@855,-85",
        "limited",
    )

    # 2. Northumberland Line (reopened 2024-2026 corridor diverging 45° NE at Benton North Jct)
    #    plus Phase 2 proposed extension (Woodhorn & Newbiggin-by-the-Sea)
    section(
        "NL",
        "Newcastle|Manors Rail|+805,445|Northumberland Park Rail@1010,240|"
        "Seaton Delaval@1070,180|Newsham@1130,120|Blyth Bebside@1190,120|"
        "Bedlington@1250,120|Ashington@1310,120",
    )
    section(
        "NL",
        "Ashington|Woodhorn@1385,120|Newbiggin-by-the-Sea@1460,120",
        "proposal",
    )

    # 3. Tyne Valley Line (Carlisle - Wetheral - Brampton - Hexham - Metrocentre - Newcastle)
    #    Beck poetic licence: urban/suburban section runs horizontal to Hexham,
    #    then sweeps 45° SW across the rural Pennine gap toward Carlisle.
    section(
        "TV",
        "Carlisle@50,935|Wetheral@85,900|Brampton@120,865|Haltwhistle@155,830|"
        "Bardon Mill@190,795|Haydon Bridge@225,760|Hexham@260,725|Corbridge@305,725|"
        "Riding Mill@350,725|Stocksfield@395,725|Prudhoe@440,725|Wylam@485,725|"
        "Blaydon@530,725|Metrocentre@575,725|Dunston@620,725|+705,640|Newcastle Tyne@735,640",
    )

    # 4. Durham Coast, Tyne Valley & Esk Valley Northern line:
    #    regular service Hexham <-> Newcastle <-> Sunderland <-> Middlesbrough <-> Nunthorpe (horizontal O-O);
    #    piped limited service beyond Hexham to Carlisle and straight through Nunthorpe to Whitby (all 14 stops).
    section(
        "DC",
        "Carlisle|Wetheral|Brampton|Haltwhistle|Bardon Mill|Haydon Bridge|Hexham",
        "limited",
    )
    section(
        "DC",
        "Hexham|Corbridge|Riding Mill|Stocksfield|Prudhoe|Wylam|Blaydon|Metrocentre|Dunston|"
        "+705,640|Newcastle Tyne|+765,640|+850,725|Heworth Rail@950,725|~Pelaw@1000,775|~Fellgate@1050,825|"
        "~Brockley Whins@1115,825|~East Boldon@1180,825|~Seaburn@1245,825|"
        "+1310,825|~Stadium of Light@1310,855|~St Peter's@1310,890|Sunderland@1310,935|"
        "Seaham@1310,1010|Horden@1310,1075|Hartlepool@1310,1140|Seaton Carew@1310,1180|"
        "Billingham@1260,1230|Stockton@1105,1230|Thornaby@1105,1320|+1140,1355|"
        "Middlesbrough Esk@1195,1355|James Cook@1195,1410|Marton@1195,1460|"
        "Gypsy Lane@1195,1510|Nunthorpe@1240,1555",
    )
    section(
        "DC",
        "Gypsy Lane|Nunthorpe Esk@1195,1555|Great Ayton@1195,1615|Battersby@1195,1675|+1195,1735|"
        "Kildale@1235,1735|Commondale@1275,1735|Castleton Moor@1315,1735|"
        "Danby@1355,1735|Lealholm@1395,1735|Glaisdale@1435,1735|"
        "Egton@1475,1735|Grosmont@1515,1735|Sleights@1555,1735|"
        "Ruswarp@1595,1735|Whitby@1635,1735",
        "limited",
    )

    # 5. Bishop Line & Tees Valley Line (45° NW sweep through Darlington toward Saltburn)
    section(
        "TS",
        "Bishop Auckland@525,1080|Shildon@575,1130|Newton Aycliffe@625,1180|"
        "Heighington@675,1230|North Road@720,1275|Darlington|"
        "Dinsdale@835,1320|Allens West@905,1320|Eaglescliffe@980,1320|"
        "~Eaglescliffe South@1015,1320|Thornaby|Middlesbrough@1195,1320|"
        "South Bank@1255,1320|Redcar Central@1315,1320|Redcar East@1375,1320|"
        "Longbeck@1435,1320|Marske@1495,1320|Saltburn@1555,1320",
    )

    # Rare Sunday through trains: Hartlepool - Stockton - Eaglescliffe - Darlington
    section(
        "SD",
        "Hartlepool|Seaton Carew|Billingham|Stockton|+1070,1230|Eaglescliffe|Allens West|Dinsdale|Darlington",
        "limited",
    )

    # 6. Grand Central (dedicated Sunderland GC terminus O-O port -> London) & TransPennine Express
    section(
        "GC",
        "Sunderland GC@1350,935|+1350,970|Seaham|~Horden|Hartlepool|"
        "~Seaton Carew|~Billingham|~Stockton|Eaglescliffe South|~Yarm@940,1395|Northallerton|York and London",
    )
    section(
        "NY",
        "Saltburn|~Marske|~Longbeck|~Redcar East|Redcar Central|~South Bank|Middlesbrough|Thornaby|Eaglescliffe South|Yarm|Northallerton|York and London",
    )

    # 7. Heritage Railways: North Yorkshire Moors Railway (Pickering - Grosmont - Whitby)
    #    & Wensleydale Railway (terminating at Northallerton West with walking interchange to Northallerton)
    section(
        "NYMR",
        "Pickering@1515,1935|Levisham@1515,1885|Newtondale Halt@1515,1835|"
        "Goathland@1515,1785|Grosmont|~Sleights|~Ruswarp|Whitby",
        "limited",
    )
    section(
        "WR",
        "Northallerton West@715,1570|Scruton@655,1570|Leeming Bar@595,1570|Bedale@535,1570|"
        "Finghall Lane@475,1570|Leyburn@415,1570|Redmire@355,1570",
        "limited",
    )

    # 8. Tyne & Wear Metro — Green Line (double-line Metro style)
    section(
        "MG",
        "Newcastle Airport@340,130|Callerton Parkway@400,130|Bank Foot@460,130|"
        "Kingston Park@520,130|Fawdon@580,130|Wansbeck Road@625,175|"
        "Regent Centre@665,215|South Gosforth@705,255|"
        "Ilford Road@705,310|West Jesmond@705,360|Jesmond@705,410|"
        "Haymarket@705,470|Monument@705,540|Central Station@705,610|"
        "Gateshead@705,775|Gateshead Stadium@825,775|Felling@885,775|"
        "Heworth Metro@950,775|Pelaw|"
        "Fellgate|Brockley Whins|East Boldon|Seaburn|+1310,825|"
        "Stadium of Light@1310,855|St Peter's@1310,890|Sunderland|"
        "Park Lane@1270,975|University@1205,975|Millfield@1145,975|Pallion@1085,975|South Hylton@1025,975",
    )

    # 9. Tyne & Wear Metro — Yellow Line (double-line Metro style)
    section(
        "MY",
        "St James@620,540|Monument|Manors Metro@845,540|Byker@905,540|"
        "Chillingham Road@950,540|Walkergate@995,540|Wallsend@1050,595|"
        "Hadrian Road@1100,595|Howdon@1160,595|Percy Main@1220,595|Meadow Well@1280,595|"
        "North Shields@1340,595|Tynemouth@1400,535|Cullercoats@1400,355|Whitley Bay@1400,285|"
        "Monkseaton@1325,210|West Monkseaton@1245,210|Shiremoor@1165,210|"
        "Northumberland Park Metro@1010,210|Palmersville@955,210|Benton@905,210|"
        "Four Lane Ends@855,210|Longbenton@750,210|South Gosforth",
    )
    section(
        "MY",
        "South Gosforth|Ilford Road|West Jesmond|Jesmond|Haymarket|Monument|Central Station|"
        "Gateshead|Gateshead Stadium|Felling|Heworth Metro|Pelaw|"
        "Hebburn@1050,725|Jarrow@1110,725|Bede@1170,725|Simonside@1230,725|"
        "Tyne Dock@1290,725|Chichester@1355,725|South Shields@1355,695",
    )

    # 10. Proposed Corridors (Washington Metro Loop dashed double-line; Leamside Line dashed single-line)
    section(
        "WM",
        "Pelaw|Follingsby@920,855|Washington North@920,900|Washington South@920,945|+950,975|South Hylton",
        "proposal",
    )
    section(
        "LR",
        "Pelaw|Follingsby|Washington North|Washington South|Fencehouses@920,1010|"
        "Durham Leamside@920,1060|+850,1130|+765,1130|Darlington",
        "proposal",
    )

    def update(key: str, **kwargs: Any) -> None:
        nodes[slug_id(key)].update(**kwargs)

    # Continuation arrows at negotiable regional limits
    for name in ("York and London", "Berwick and Edinburgh", "Carlisle"):
        update(name, kind="arrow")

    # Interchange, junction, semi-terminus, and shared-terminus rings ONLY
    # (Straight-through stops like Morpeth, Metrocentre, Dunston, Seaham, Billingham, Yarm, Redcar Central use ticks)
    for name in (
        "Newcastle",
        "Newcastle Tyne",
        "Central Station",
        "Monument",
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
        "Middlesbrough Esk",
        "Saltburn",
        "Darlington",
        "Northallerton",
        "Northallerton West",
        "Nunthorpe",
        "Nunthorpe Esk",
        "Grosmont",
        "Whitby",
        "Washington South",
    ):
        update(name, kind="ring")

    # Restricted / infrequent / seasonal heritage service calls (†)
    for name in (
        "Pegswood",
        "Widdrington",
        "Acklington",
        "Chathill",
        "Wetheral",
        "Brampton",
        "Bardon Mill",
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

    # Transport mode badges
    update("Newcastle Airport", badges=["airport"])
    update("North Shields", badges=["ferry"])
    update("South Shields", badges=["ferry"])
    update("Newcastle", badges=["rail", "subway"])
    update("Sunderland GC", badges=["rail", "subway"])
    update("Heworth Rail", badges=["rail", "subway"])
    update("Northumberland Park Rail", badges=["rail", "subway"])
    update("Durham", badges=["rail"])
    update("Darlington", badges=["rail"])
    update("Middlesbrough", badges=["rail"])
    update("Northallerton", badges=["rail"])
    update("Hartlepool", badges=["rail"])
    update("Carlisle", badges=["rail"])

    # Clean complex port names for fused white O-O stadiums & walk complexes
    update("Newcastle Tyne", name="")
    update("Manors Rail", name="Manors")
    update("Manors Metro", name="Manors (Metro)")
    update("Heworth Rail", name="Heworth")
    update("Heworth Metro", name="")
    update("Northumberland Park Rail", name="Northumberland Park")
    update("Northumberland Park Metro", name="")
    update("Sunderland", name="")
    update("Sunderland GC", name="Sunderland")
    update("Eaglescliffe", name="Eaglescliffe")
    update("Eaglescliffe South", name="")
    update("Middlesbrough Esk", name="")
    update("Nunthorpe Esk", name="")
    update("Durham Leamside", name="Durham (Leamside)")

    # Curated label placements
    label_sides = {
        "York and London": "S",
        "Northallerton": "E",
        "Northallerton West": "N",
        "Darlington": "W",
        "Durham": "W",
        "Chester-le-Street": "W",
        "Newcastle": "E",
        "Central Station": "W",
        "Monument": "NW",
        "St James": "W",
        "Manors Rail": "SE",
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
        "Wansbeck Road": "SW",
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
        "Wallsend": "S",
        "Hadrian Road": "N",
        "Howdon": "S",
        "Percy Main": "N",
        "Meadow Well": "S",
        "North Shields": "S",
        "Tynemouth": "E",
        "Cullercoats": "E",
        "Whitley Bay": "E",
        "Monkseaton": "N",
        "West Monkseaton": "S",
        "Shiremoor": "N",
        "Palmersville": "S",
        "Benton": "N",
        "Four Lane Ends": "S",
        "Longbenton": "N",
        "Hebburn": "N",
        "Jarrow": "S",
        "Bede": "N",
        "Simonside": "S",
        "Tyne Dock": "N",
        "Chichester": "SE",
        "South Shields": "E",
        "Fellgate": "S",
        "Brockley Whins": "S",
        "East Boldon": "S",
        "Seaburn": "N",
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
        "Seaton Carew": "E",
        "Billingham": "SE",
        "Stockton": "NW",
        "Thornaby": "NE",
        "Middlesbrough": "NE",
        "South Bank": "S",
        "Redcar Central": "N",
        "Redcar East": "S",
        "Longbeck": "N",
        "Marske": "S",
        "Saltburn": "E",
        "Bishop Auckland": "W",
        "Shildon": "SW",
        "Newton Aycliffe": "SW",
        "Heighington": "SW",
        "North Road": "SW",
        "Dinsdale": "N",
        "Allens West": "S",
        "Eaglescliffe": "NW",
        "Yarm": "SE",
        "James Cook": "W",
        "Marton": "E",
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
        "Sleights": "S",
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
            ("Heworth Rail", "Heworth Metro", "internal"),
            ("Northumberland Park Rail", "Northumberland Park Metro", "internal"),
            ("Sunderland", "Sunderland GC", "internal"),
            ("Eaglescliffe", "Eaglescliffe South", "internal"),
            ("Middlesbrough", "Middlesbrough Esk", "internal"),
            ("Nunthorpe Esk", "Nunthorpe", "internal"),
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
                [140, 668],
                [680, 668],
                [720, 668],
                [1400, 668],
                [1460, 608],
            ],
            "label": {"text": "River Tyne", "x": 420, "y": 668, "angle": 0, "size": 12.5},
        },
        {
            "id": "river-wear",
            "name": "River Wear",
            "kind": "river",
            "width": 13,
            "radius": 35,
            "points": [
                [630, 930],
                [690, 990],
                [830, 990],
                [908, 912],
                [1420, 912],
            ],
            "label": {"text": "River Wear", "x": 1130, "y": 912, "angle": 0, "size": 11.5},
        },
        {
            "id": "river-tees",
            "name": "River Tees",
            "kind": "river",
            "width": 14,
            "radius": 38,
            "points": [
                [630, 1380],
                [998, 1380],
                [1106, 1272],
                [1380, 1272],
                [1430, 1222],
            ],
            "label": {"text": "River Tees", "x": 850, "y": 1380, "angle": 0, "size": 12},
        },
    ]

    notes = [
        "Scope: Tyne-Wear-Tees regional rail, Tyne & Wear Metro, Grand Central, Tees/Esk Valley corridors, and connecting heritage lines (North Yorkshire Moors Railway at Grosmont/Whitby; Wensleydale Railway from Northallerton), framed in A3 portrait.",
        "Line styles: solid strokes show heavy rail; double parallel lines show Tyne & Wear Metro (DLR/Tube convention); piped chequered strokes mark limited/heritage schedules; dashed strokes show proposed corridors (dashed double-line for Washington Metro Loop, dashed single-line for Leamside and Northumberland Line Phase 2).",
        "Termini & interchanges: single-line termini carry flat T end-bars; shared termini (Saltburn, Whitby) and Grand Central's Sunderland terminus (dedicated linked O–O port) use O-interchange symbols.",
        "Beck geographic poetic licence: the Tyne Valley corridor sweeps 45° SW west of Hexham toward Carlisle (including Wetheral), and the Esk Valley branch runs south to Nunthorpe/Battersby then east across the bottom-right with all 14 operational stops to Whitby.",
        "Heritage connections: North Yorkshire Moors Railway interchanges directly with National Rail at Grosmont and runs through to Whitby (skipping Sleights/Ruswarp); Wensleydale Railway terminates at Northallerton West with an out-of-station walking interchange to main-line Northallerton (seasonal/heritage timetable).",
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
        "orientation": "portrait",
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
