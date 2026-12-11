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
    ["Esk Valley Railway (Middlesbrough–Whitby & Sunday through trains)", "https://www.eskvalleyrailway.co.uk/"],
    ["Stillington Branch (ECML Ferryhill–Norton/Stockton diversions)", "https://www.railfuture.org.uk/"],
    ["Washington Metro Loop & Leamside Line proposals", "https://www.northeast-ca.gov.uk/"],
    ["Design touchstone: February 2000 London Underground pocket map", "https://foi.tfl.gov.uk/FOI-3352-2425/Pocket%20Tube%20Map%20-%20February%202000.pdf"],
]

PALETTE = {
    "EC": ("East Coast Main Line", "#c8102e"),
    "ST": ("Stillington · ECML Diversion", "#c8102e"),
    "GC": ("Grand Central · Sunderland – London", "#334155"),
    "TV": ("Tyne Valley", "#1665ab"),
    "NL": ("Northumberland Line", "#0e7490"),
    "DC": ("Durham Coast & Tyne Valley", "#674495"),
    "TS": ("Tees Valley & Bishop Line", "#994409"),
    "SD": ("Hartlepool – Darlington (Sundays)", "#994409"),
    "NY": ("Teesside – Northallerton & York", "#4260a3"),
    "EW": ("Esk Valley · Whitby & Sun Newcastle", "#587a20"),
    "MG": ("Metro · Green Line", "#009a44"),
    "MY": ("Metro · Yellow Line", "#e6a100"),
    "WM": ("Washington Metro Loop (proposed)", "#d2691e"),
    "LR": ("Leamside Line (proposed)", "#7b5aa6"),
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
        "York and London@1320,1760|Northallerton@1320,1660|Darlington@1320,1320|"
        "+1320,1130|Durham@1320,960|Chester-le-Street@1320,860|Newcastle@1320,620|"
        "Manors Rail@1360,580|+1360,440|Cramlington@1360,340|Morpeth@1360,165|"
        "~Pegswood@1360,115|~Widdrington@1360,65|~Acklington@1360,15|Alnmouth@1360,-35|"
        "Berwick and Edinburgh@1360,-105",
    )
    section(
        "EC",
        "Morpeth|Pegswood|Widdrington|Acklington|Alnmouth|Chathill@1410,-85",
        "limited",
    )

    # Stillington Branch (ECML diversionary route: merges directly onto ECML north of Darlington without a station)
    section(
        "ST",
        "Durham|+1320,1130|+1395,1205|+1705,1205|~Stockton@1740,1240|~Eaglescliffe@1660,1320|"
        "~Yarm@1580,1400|+1460,1520|Northallerton",
        "limited",
    )

    # 2. Northumberland Line (reopened 2024-2026 corridor diverging 45° NE at Benton North Jct)
    section(
        "NL",
        "Newcastle|Manors Rail|+1360,440|Northumberland Park Rail@1570,230|"
        "Seaton Delaval@1630,170|Newsham@1690,110|Blyth Bebside@1750,110|"
        "Bedlington@1810,110|Ashington@1870,110",
    )

    # 3. Tyne Valley Line (Carlisle - Hexham - Metrocentre - Newcastle)
    section(
        "TV",
        "Carlisle@200,725|Brampton@285,725|Haltwhistle@370,725|Bardon Mill@455,725|"
        "Haydon Bridge@540,725|Hexham@630,725|Corbridge@720,725|Riding Mill@800,725|"
        "Stocksfield@880,725|Prudhoe@960,725|Wylam@1040,725|Blaydon@1100,725|"
        "Metrocentre@1160,725|Dunston@1215,725|Newcastle",
    )

    # 4. Durham Coast Line (extends west along Tyne Valley to Hexham/Carlisle; terminates south at Nunthorpe semi-terminus)
    section(
        "DC",
        "Carlisle|Brampton|Haltwhistle|Bardon Mill|Haydon Bridge|Hexham",
        "limited",
    )
    section(
        "DC",
        "Hexham|Corbridge|Riding Mill|Stocksfield|Prudhoe|Wylam|Blaydon|Metrocentre|Dunston|"
        "Newcastle|+1425,725|Heworth Rail@1510,725|~Pelaw@1560,775|~Fellgate@1610,825|"
        "~Brockley Whins@1675,825|~East Boldon@1740,825|~Seaburn@1805,825|"
        "+1870,825|~Stadium of Light@1870,855|~St Peter's@1870,890|Sunderland@1870,935|"
        "Seaham@1870,1010|Horden@1870,1075|Hartlepool@1870,1140|Seaton Carew@1870,1195|"
        "Billingham@1825,1240|Stockton|Thornaby@1740,1320|Middlesbrough@1850,1320|"
        "James Cook@1905,1375|Marton@1955,1425|Gypsy Lane@2005,1475|Nunthorpe@2055,1525",
    )

    # 5. Bishop Line & Tees Valley Line (45° NW sweep through Darlington toward Saltburn)
    section(
        "TS",
        "Bishop Auckland@1080,1080|Shildon@1130,1130|Newton Aycliffe@1180,1180|"
        "Heighington@1230,1230|North Road@1275,1275|Darlington|"
        "Dinsdale@1420,1320|Allens West@1540,1320|Eaglescliffe|"
        "Thornaby|Middlesbrough|South Bank@1930,1320|Redcar Central@2010,1320|"
        "Redcar East@2090,1320|Longbeck@2165,1320|Marske@2235,1320|Saltburn@2305,1320",
    )

    # Rare Sunday through trains: Hartlepool - Stockton - Eaglescliffe - Darlington
    section(
        "SD",
        "Hartlepool|Seaton Carew|Billingham|Stockton|Eaglescliffe|Allens West|Dinsdale|Darlington",
        "limited",
    )

    # 6. Grand Central (Sunderland - Hartlepool - Eaglescliffe - Northallerton - London) & Teesside-York
    section(
        "GC",
        "Sunderland|Seaham|~Horden|Hartlepool|~Seaton Carew|~Billingham|~Stockton|Eaglescliffe|~Yarm|+1460,1520|Northallerton|York and London",
    )
    section(
        "NY",
        "Saltburn|~Marske|~Longbeck|~Redcar East|Redcar Central|~South Bank|Middlesbrough|Thornaby|Eaglescliffe|Yarm|+1460,1520|Northallerton|York and London",
    )
    # Rare northbound diversionary chord completing the Northallerton Wye toward Darlington
    section("NY", "Yarm|+1460,1520|+1320,1380|Darlington", "limited")

    # 7. Esk Valley: piped/dashed Whitby through & Sunday Whitby-Newcastle service
    #    passing through the second port of the Nunthorpe O-O semi-terminus
    section(
        "EW",
        "Newcastle|+1425,725|Heworth Rail|~Pelaw|~Fellgate|~Brockley Whins|~East Boldon|~Seaburn|+1870,825|"
        "~Stadium of Light|~St Peter's|Sunderland|Seaham|Horden|Hartlepool|Seaton Carew|Billingham|Stockton|Thornaby|"
        "Middlesbrough|James Cook|Marton|Gypsy Lane|+2005,1515|Nunthorpe Through@2055,1565|"
        "Great Ayton@2055,1615|Battersby@2055,1665|"
        "Kildale@2115,1665|Danby@2175,1665|Grosmont@2235,1665|Whitby@2300,1665",
        "limited",
    )

    # 8. Tyne & Wear Metro — Green Line (Airport <-> South Gosforth <-> Central <-> Pelaw <-> South Hylton)
    section(
        "MG",
        "Newcastle Airport@900,140|Callerton Parkway@960,140|Bank Foot@1020,140|"
        "Kingston Park@1080,140|Fawdon@1140,140|Wansbeck Road@1185,185|"
        "Regent Centre@1225,225|South Gosforth@1265,265|"
        "Ilford Road@1265,315|West Jesmond@1265,365|Jesmond@1265,415|"
        "Haymarket@1265,470|Monument@1265,540|Central Station@1265,620|"
        "Gateshead@1265,775|Gateshead Stadium@1385,775|Felling@1445,775|"
        "Heworth Metro@1510,775|Pelaw|"
        "Fellgate|Brockley Whins|East Boldon|Seaburn|+1870,825|"
        "Stadium of Light@1870,855|St Peter's@1870,890|Sunderland|"
        "Park Lane@1830,975|University@1765,975|Millfield@1705,975|Pallion@1645,975|South Hylton@1585,975",
    )

    # 9. Tyne & Wear Metro — Yellow Line (St James <-> Coast Loop <-> South Gosforth <-> Pelaw <-> South Shields)
    section(
        "MY",
        "St James@1180,540|Monument|Manors Metro@1405,540|Byker@1465,540|"
        "Chillingham Road@1510,540|Walkergate@1555,540|Wallsend@1610,595|"
        "Hadrian Road@1660,595|Howdon@1720,595|Percy Main@1780,595|Meadow Well@1840,595|"
        "North Shields@1900,595|Tynemouth@1960,535|Cullercoats@1960,365|Whitley Bay@1960,295|"
        "Monkseaton@1885,220|West Monkseaton@1805,220|Shiremoor@1725,220|"
        "Northumberland Park Metro@1570,220|Palmersville@1515,220|Benton@1465,220|"
        "Four Lane Ends@1415,220|Longbenton@1310,220|South Gosforth",
    )
    section(
        "MY",
        "South Gosforth|Ilford Road|West Jesmond|Jesmond|Haymarket|Monument|Central Station|"
        "Gateshead|Gateshead Stadium|Felling|Heworth Metro|Pelaw|"
        "Hebburn@1610,725|Jarrow@1670,725|Bede@1730,725|Simonside@1790,725|"
        "Tyne Dock@1850,725|Chichester@1915,725|South Shields@1915,695",
    )

    # 10. Proposed Corridors (Washington Metro Loop & Leamside Heavy Rail)
    section(
        "WM",
        "Pelaw|Follingsby@1480,855|Washington North@1480,900|Washington South@1480,945|+1510,975|South Hylton",
        "proposal",
    )
    section(
        "LR",
        "Pelaw|Follingsby|Washington North|Washington South|Fencehouses@1480,1010|"
        "Durham Leamside@1480,1060|+1410,1130|+1320,1130|Darlington",
        "proposal",
    )

    def update(key: str, **kwargs: Any) -> None:
        nodes[slug_id(key)].update(**kwargs)

    # Continuation arrows at negotiable regional limits
    for name in ("York and London", "Berwick and Edinburgh", "Carlisle"):
        update(name, kind="arrow")

    # Interchange & junction rings
    for name in (
        "Newcastle",
        "Central Station",
        "Monument",
        "South Gosforth",
        "Manors Rail",
        "Manors Metro",
        "Morpeth",
        "Alnmouth",
        "Northumberland Park Rail",
        "Northumberland Park Metro",
        "Metrocentre",
        "Hexham",
        "Dunston",
        "Heworth Rail",
        "Heworth Metro",
        "Pelaw",
        "Sunderland",
        "Seaham",
        "South Hylton",
        "Hartlepool",
        "Billingham",
        "Stockton",
        "Eaglescliffe",
        "Yarm",
        "Thornaby",
        "Middlesbrough",
        "Redcar Central",
        "Saltburn",
        "Darlington",
        "Northallerton",
        "Nunthorpe",
        "Nunthorpe Through",
        "Washington South",
    ):
        update(name, kind="ring")

    # Restricted / infrequent service calls (†)
    for name in (
        "Pegswood",
        "Widdrington",
        "Acklington",
        "Chathill",
        "Brampton",
        "Bardon Mill",
        "Kildale",
        "Danby",
        "Grosmont",
        "Whitby",
    ):
        update(name, limited=True)

    # Transport mode badges
    update("Newcastle Airport", badges=["airport"])
    update("North Shields", badges=["ferry"])
    update("South Shields", badges=["ferry"])
    update("Newcastle", badges=["rail", "subway"])
    update("Sunderland", badges=["rail", "subway"])
    update("Heworth Rail", badges=["rail", "subway"])
    update("Northumberland Park Rail", badges=["rail", "subway"])
    update("Durham", badges=["rail"])
    update("Darlington", badges=["rail"])
    update("Middlesbrough", badges=["rail"])
    update("Northallerton", badges=["rail"])
    update("Hartlepool", badges=["rail"])
    update("Carlisle", badges=["rail"])

    # Clean complex port names for fused white O-O stadiums & walk complexes
    update("Manors Rail", name="Manors")
    update("Manors Metro", name="Manors (Metro)")
    update("Heworth Rail", name="Heworth")
    update("Heworth Metro", name="")
    update("Northumberland Park Rail", name="Northumberland Park")
    update("Northumberland Park Metro", name="")
    update("Nunthorpe Through", name="")
    update("Durham Leamside", name="Durham (Leamside)")

    # Curated label placements
    label_sides = {
        "York and London": "S",
        "Northallerton": "W",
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
        "Ashington": "E",
        "Carlisle": "W",
        "Brampton": "S",
        "Haltwhistle": "N",
        "Bardon Mill": "S",
        "Haydon Bridge": "N",
        "Hexham": "S",
        "Corbridge": "N",
        "Riding Mill": "S",
        "Stocksfield": "N",
        "Prudhoe": "S",
        "Wylam": "N",
        "Blaydon": "S",
        "Metrocentre": "N",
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
        "Sunderland": "E",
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
        "Thornaby": "SE",
        "Middlesbrough": "N",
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
        "Eaglescliffe": "SE",
        "Yarm": "SE",
        "James Cook": "SW",
        "Marton": "NE",
        "Gypsy Lane": "NE",
        "Nunthorpe": "E",
        "Great Ayton": "W",
        "Battersby": "W",
        "Kildale": "N",
        "Danby": "S",
        "Grosmont": "N",
        "Whitby": "E",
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
            ("Newcastle", "Central Station", "internal"),
            ("Heworth Rail", "Heworth Metro", "internal"),
            ("Northumberland Park Rail", "Northumberland Park Metro", "internal"),
            ("Nunthorpe", "Nunthorpe Through", "internal"),
            ("Manors Rail", "Manors Metro", "walk"),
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
                [350, 668],
                [1240, 668],
                [1280, 668],
                [1960, 668],
                [2020, 608],
            ],
            "label": {"text": "River Tyne", "x": 860, "y": 668, "angle": 0, "size": 12.5},
        },
        {
            "id": "river-wear",
            "name": "River Wear",
            "kind": "river",
            "width": 13,
            "radius": 35,
            "points": [
                [1190, 930],
                [1250, 990],
                [1390, 990],
                [1468, 912],
                [1980, 912],
            ],
            "label": {"text": "River Wear", "x": 1690, "y": 912, "angle": 0, "size": 11.5},
        },
        {
            "id": "river-tees",
            "name": "River Tees",
            "kind": "river",
            "width": 14,
            "radius": 38,
            "points": [
                [1180, 1365],
                [1535, 1365],
                [1632, 1268],
                [1960, 1268],
                [2010, 1218],
            ],
            "label": {"text": "River Tees", "x": 1445, "y": 1365, "angle": 0, "size": 12},
        },
    ]

    notes = [
        "Scope: Tyne-Wear-Tees regional rail, Tyne & Wear Metro, Grand Central, and Tees/Esk Valley corridors, with negotiable limits (Berwick/Edinburgh, Carlisle, York/London, Saltburn, and Whitby).",
        "Junction conventions: T-like junctions sweep at 45° in the primary direction of travel (Benton North Jct, Darlington, Pelaw, South Gosforth, Middlesbrough); two-way triangles form wye junctions in Teesside (Stockton–Eaglescliffe–Thornaby) and at Northallerton (with rare/diversionary chords piped).",
        "Nunthorpe O–O semi-terminus: regular hourly Durham Coast services terminate at the main ring while lower-frequency piped/dashed Esk Valley services (including Whitby–Newcastle Sunday trains) pass through the linked port.",
        "Limited & diversionary services: piped (chequered) tracks mark Chathill locals north of Morpeth, occasional Carlisle–Durham Coast through trains west of Hexham, Esk Valley through & Sunday Whitby–Newcastle trains, Sunday Hartlepool–Darlington services via Stockton, the Stillington ECML diversionary branch (merging onto the ECML south of Durham without a stop), and rare wye chords.",
        "Proposed corridors: hollow strokes show the Washington Metro Loop (Pelaw–Washington–South Hylton) and wider Leamside Line heavy-rail corridor.",
    ]

    project = {
        "version": 1,
        "title": "Tyne-Wear-Tees Rail",
        "subtitle": "Regional rail, Tyne & Wear Metro & indicative corridors  ·  Beck schematic edition",
        "stations": nodes,
        "lines": {k: {"name": v[0], "color": v[1]} for k, v in PALETTE.items()},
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
