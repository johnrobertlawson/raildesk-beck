#!/usr/bin/env python3
"""Compile the curated Strathclyde regional schematic into web/strathclyde.json and examples/strathclyde/.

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
    ["Regional topology", "https://www.scotrail.co.uk/plan-your-journey/our-routes"],
    ["Operating timetables (2026)", "https://www.scotrail.co.uk/plan-your-journey/timetables"],
    ["Ayrshire, Inverclyde and Stranraer timetable", "https://www.scotrail.co.uk/media/108626/download"],
    ["Edinburgh via Shotts or Carstairs stopping patterns", "https://www.scotrail.co.uk/media/86909/download"],
    ["Glasgow Subway stations and connections", "https://www.spt.co.uk/travel-with-spt/subway/maps-stations/"],
    ["Balgray station project (Neilston line)", "https://scotlandsrailway.com/projects/balgray-station"],
    ["December timetable improvements", "https://www.scotrail.co.uk/about-scotrail/news/scotrails-december-timetable-improves-connections-across-scotland"],
    ["Clyde Metro stakeholder engagement (SPT, 2025), Option C schematic", "https://www.spt.co.uk/media/u52hrta3/clydemetro_stakeholderengagement.pdf"],
    ["Clyde Metro emerging findings, City Region Cabinet, 17 Nov 2026, section 3.13", "https://onlineservices.glasgow.gov.uk/councillorsandcommittees/viewSelectedDocument.asp?c=P62AFQDNUT81NTZL0G"],
    ["Design touchstone: February 2000 London Underground pocket map", "https://foi.tfl.gov.uk/FOI-3352-2425/Pocket%20Tube%20Map%20-%20February%202000.pdf"],
]

PALETTE = {
    "NC": ("North Clyde", "#1665ab"),
    "AR": ("Argyle", "#078669"),
    "SU": ("Glasgow Subway", "#ee841c"),
    "IC": ("Inverclyde", "#674495"),
    "AC": ("Ayrshire Coast & Stranraer", "#bf3d62"),
    "CA": ("Cathcart, Newton & Neilston", "#994409"),
    "SW": ("Barrhead, Kilmarnock & South West", "#587a20"),
    "EK": ("East Kilbride", "#05869c"),
    "PC": ("Paisley Canal", "#c83d42"),
    "MA": ("Maryhill", "#71634d"),
    "CU": ("Cumbernauld", "#935b84"),
    "LA": ("Lanark & Shotts", "#4260a3"),
    "EG": ("Falkirk & Stirling corridors", "#556472"),
    "WH": ("West Highland", "#2c7873"),
    "XA": ("Clyde Metro · airport LRT corridor", "#7b5aa6"),
    "XR": ("Clyde Metro · riverside corridor", "#d2691e"),
    "XN": ("Clyde Metro · north-east corridor", "#a0522d"),
}


def slug_id(name: str) -> str:
    norm = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", norm).strip("-")


def build_strathclyde() -> dict[str, Any]:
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

    # 1. North Clyde, Loch Lomond & West Highland (North Bank)
    section("NC", "Helensburgh Central@200,380|Craigendoran@280,380|+340,380|Cardross@395,380|Dalreoch@460,380")
    section("NC", "Balloch@400,200|Alexandria@400,260|Renton@400,320|Dalreoch|Dumbarton Central@520,380|Dumbarton East|Bowling|Kilpatrick|Dalmuir@760,380")

    for lid in ("NC", "AR"):
        section(lid, "Dalmuir|Singer|Drumry@880,380|Drumchapel@940,380|Westerton@1000,380|Anniesland@1060,440|Hyndland@1120,500|Partick@1180,560")
        section(lid, "Dalmuir|Clydebank@820,440|+880,500|Yoker@940,500|Garscadden@1000,500|Scotstounhill@1040,500|Jordanhill@1080,500|Hyndland")
        section(lid, "Milngavie@1000,200|Hillfoot|Bearsden|Westerton")

    section(
        "NC",
        "Partick|Charing Cross@1340,560|Queen Street LL@1620,560|High Street@1755,560|Bellgrove@1840,560|"
        "Carntyne@1920,560|Shettleston@1985,560|Garrowhill@2050,560|Easterhouse@2120,560|Blairhill@2205,560|"
        "Coatbridge Sunnyside@2380,560|Coatdyke@2445,560|Airdrie@2510,560|Drumgelloch@2575,560|"
        "Caldercruix@2645,560|Edinburgh via Bathgate@2755,560",
    )
    section("NC", "High Street|Bellgrove|Duke Street@1880,520|Alexandra Parade@1880,450|Barnhill@1880,380|Springburn@1920,340")

    # Maryhill, West Highland, Cumbernauld & Falkirk/Stirling High-Level Corridors
    section("MA", "Anniesland|Kelvindale|+1150,350|Maryhill@1210,350|Summerston|Gilshochill|Possilpark & Parkhouse|Ashfield@1450,350|+1470,350|Queen Street HL@1620,500")
    section(
        "WH",
        "Queen Street HL|+1470,350|~Ashfield|~Possilpark & Parkhouse|~Gilshochill|~Summerston|~Maryhill|+1150,350|+1120,380|"
        "Westerton|~Drumchapel|~Drumry|~Singer|Dalmuir|~Kilpatrick|~Bowling|~Dumbarton East|Dumbarton Central|"
        "~Dalreoch|~Cardross|+340,380|Helensburgh Upper@280,320|+220,260|Garelochhead@220,205|"
        "Arrochar & Tarbet@220,150|Ardlui@220,95|Oban, Fort William & Mallaig@220,40",
    )
    section("CU", "Queen Street HL|+1720,400|+1780,340|Springburn|Robroyston@1990,340|Stepps@2070,340|Gartcosh@2160,340|Greenfaulds@2400,340|Cumbernauld@2480,340|Falkirk Grahamston@2560,260")
    section("EG", "Queen Street HL|+1720,400|Bishopbriggs@1720,300|Lenzie@1720,230|Croy@1800,150|Edinburgh via Falkirk High@1960,150")
    section("EG", "Croy|Stirling and the north@1800,70")

    # 2. Argyle Low-Level Tunnel & Lanarkshire Web (including Whifflet - Coatbridge Central - Greenfaulds - Cumbernauld)
    section("AR", "Partick|Exhibition Centre@1270,650|Anderston@1360,740|+1420,800|Central LL@1560,800|Argyle Street@1635,800|Bridgeton@1760,800|Dalmarnock@1840,800|Rutherglen@1920,800")
    section("AR", "Rutherglen|+1990,870|Cambuslang@2040,870|+2120,950|Newton@2120,1150|Blantyre|Hamilton West|Hamilton Central@2120,1330|+2150,1360|Airbles@2190,1360|Motherwell@2340,1210")
    section("AR", "Hamilton Central|Chatelherault|Merryton|Larkhall@2120,1510")
    section("AR", "Rutherglen|+2000,720|Carmyle@2060,720|Mount Vernon@2120,720|Baillieston@2180,720|Bargeddie@2240,720|Kirkwood@2290,720|Whifflet@2340,770|+2340,1030|Motherwell")
    section("AR", "Whifflet|Coatbridge Central@2340,640|+2340,400|Greenfaulds")
    section("CU", "Motherwell|+2340,1030|Whifflet|Coatbridge Central|+2340,400|Greenfaulds|Cumbernauld")

    # Lanark, Carstairs (piped limited service) & Shotts
    section("LA", "Central HL@1560,855|+1685,855|+1700,870|+1990,870|Cambuslang|Uddingston@2110,870|Bellshill@2180,870|+2340,1030|Motherwell")
    section("LA", "Motherwell|Shieldmuir|Wishaw|Carluke@2460,1330|Lanark@2550,1420")
    section("LA", "Carluke|Carstairs@2570,1330|Edinburgh via Carstairs@2690,1330", "limited")
    section("LA", "Bellshill|Holytown@2400,870|Carfin|Cleland|Hartwood|Shotts@2640,870|Edinburgh via Shotts@2755,870")

    # 3. Glasgow Subway Circle (crossing the River Clyde between Partick/Govan and St Enoch/Bridge Street)
    section(
        "SU",
        "Partick|Kelvinhall@1240,500|+1300,440|Hillhead@1360,440|Kelvinbridge@1430,440|St George's Cross@1500,440|"
        "Cowcaddens@1600,440|+1640,440|+1680,480|Buchanan Street@1680,510|St Enoch@1680,720|+1680,930|+1650,960|"
        "Bridge Street@1500,960|West Street@1410,960|Shields Road@1320,960|Kinning Park@1220,960|+1160,960|+1120,920|"
        "Cessnock@1120,820|Ibrox@1120,740|Govan@1120,660|+1120,620|Partick",
    )

    # 4. Inverclyde, Ayrshire Coast & Stranraer
    for lid in ("IC", "AC"):
        prefix = "~" if lid == "AC" else ""
        section(
            lid,
            f"Central HL|+1545,870|+1080,870|{prefix}Cardonald@1030,870|{prefix}Hillington East@965,870|{prefix}Hillington West@900,870|Paisley Gilmour Street@820,870",
        )
    section(
        "IC",
        "Paisley Gilmour Street|Paisley St James@755,805|+690,740|Bishopton@640,740|Langbank|Woodhall|"
        "Port Glasgow@480,740|Bogston|Cartsdyke|Greenock Central|Greenock West|Fort Matilda|Gourock@125,740",
    )
    section("IC", "Port Glasgow|Whinhill|Drumfrochar|+360,860|Branchton|Inverkip|Wemyss Bay@140,860")

    section("AC", "Paisley Gilmour Street|Johnstone|Milliken Park|Howwood|Lochwinnoch|Glengarnock|Dalry|Kilwinning@480,1210")
    section("AC", "Kilwinning|+440,1250|Stevenston@390,1250|Saltcoats@330,1250|Ardrossan South Beach@275,1250|Ardrossan Town@195,1250|Ardrossan Harbour@120,1250")
    section("AC", "Saltcoats|Ardrossan South Beach|+235,1210|West Kilbride@235,1160|Fairlie@235,1110|Largs@235,1055")
    section("AC", "Kilwinning|Irvine@480,1275|Barassie@480,1340|Troon@480,1405|Prestwick International Airport@480,1470|Prestwick Town@480,1530|Newton-on-Ayr@480,1590|Ayr@480,1650|Maybole@480,1715|Girvan@480,1780")
    section("AC", "Girvan|Barrhill@480,1840|Stranraer@480,1900", "limited")

    # 5. Paisley Canal, East Kilbride, Barrhead/Kilmarnock & Cathcart/Neilston
    section("PC", "Central HL|+1545,870|+1120,870|Dumbreck@1080,910|Corkerhill@1080,980|+1080,1050|Mosspark@1015,1050|Crookston@950,1050|Hawkhead@885,1050|Paisley Canal@810,1050")

    for lid in ("EK", "SW"):
        section(lid, "Central HL|+1560,1000|Crossmyloof@1500,1060|Pollokshaws West@1440,1120")

    section("EK", "Pollokshaws West|Thornliebank@1440,1180|Giffnock@1440,1240|Clarkston@1440,1300|Busby@1440,1360|Thorntonhall@1440,1420|Hairmyres@1440,1485|East Kilbride@1440,1555")
    section("SW", "Pollokshaws West|Kennishead@1385,1175|Priesthill & Darnley@1330,1230|Nitshill@1275,1285|Barrhead@1220,1340|Dunlop|Stewarton|Kilmaurs|Kilmarnock@1020,1540|Auchinleck@960,1600|New Cumnock@900,1660|Dumfries and Carlisle@830,1730")
    section("SW", "Kilmarnock|+780,1300|+520,1300|Barassie|Troon", "limited")

    section(
        "CA",
        "Central HL|+1685,855|+1700,870|Pollokshields East@1765,935|+1800,970|Queens Park@1800,1030|Crosshill@1800,1090|"
        "Mount Florida@1800,1150|+1800,1290|Cathcart@1720,1290|Langside@1640,1290|+1560,1290|"
        "Pollokshaws East@1560,1230|Shawlands@1560,1170|Maxwell Park@1560,1110|Pollokshields West@1560,1050|+1560,1000|Central HL",
    )
    section("CA", "Crosshill|Mount Florida|+1840,1190|Kings Park@1900,1190|Croftfoot|Burnside|Kirkhill@2040,1190|+2080,1190|Newton")
    section("CA", "Mount Florida|+1800,1290|Cathcart|+1670,1340|Muirend@1670,1390|Williamwood|Whitecraigs|Patterton|Balgray|Neilston@1670,1660")

    # 6. Clyde Metro Indicative Corridors (SPT Option C / STPR2)
    section("XA", "Glenburn@820,1000|Royal Alexandra Hospital@820,940|Paisley Gilmour Street|Glasgow Airport@820,795|GAIA@880,735|Renfrew Riverside@940,675|Yoker|Old Drumchapel@940,425|Drumchapel", "proposal")
    section("XR", "Park Mains@885,620|Renfrew Riverside|Braehead@1005,675|QEUH@1065,675|+1190,675|Plantation@1240,725|+1435,725|+1510,800|Central LL", "proposal")
    section("XN", "Kirkintilloch North@2060,110|Kirkintilloch@2060,170|Stobhill Hospital@2060,250|Barmulloch North@2060,410|Barmulloch South@2060,470", "proposal")

    def update(key: str, **kwargs: Any) -> None:
        nodes[slug_id(key)].update(**kwargs)

    # Continuation arrows beyond SPT / Strathclyde diagram boundary
    continuation_arrows = [
        "Edinburgh via Carstairs",
        "Edinburgh via Bathgate",
        "Oban, Fort William & Mallaig",
        "Edinburgh via Shotts",
        "Edinburgh via Falkirk High",
        "Falkirk Grahamston",
        "Stirling and the north",
        "Stranraer",
        "Dumfries and Carlisle",
    ]
    for name in continuation_arrows:
        update(name, kind="arrow")

    # Interchange & junction rings
    interchange_rings = [
        "Partick",
        "Queen Street HL",
        "Queen Street LL",
        "Central HL",
        "Central LL",
        "Buchanan Street",
        "St Enoch",
        "Hyndland",
        "Dalmuir",
        "Westerton",
        "Anniesland",
        "Springburn",
        "Bellgrove",
        "Dalreoch",
        "Port Glasgow",
        "Paisley Gilmour Street",
        "Kilwinning",
        "Ardrossan South Beach",
        "Barassie",
        "Troon",
        "Girvan",
        "Rutherglen",
        "Newton",
        "Motherwell",
        "Bellshill",
        "Mount Florida",
        "Pollokshaws West",
        "Hamilton Central",
        "Dumbarton Central",
        "Croy",
        "Kilmarnock",
        "Cambuslang",
        "Whifflet",
        "Greenfaulds",
        "Cumbernauld",
        "Cathcart",
        "Carluke",
        "Yoker",
        "Drumchapel",
        "Renfrew Riverside",
        "QEUH",
        "Govan",
    ]
    for name in interchange_rings:
        update(name, kind="ring")

    # Stations with restricted / infrequent service († cross superscript)
    limited_stations = [
        "Carstairs",
        "Barrhill",
        "Helensburgh Upper",
        "Garelochhead",
        "Arrochar & Tarbet",
        "Ardlui",
        "Thorntonhall",
    ]
    for name in limited_stations:
        update(name, limited=True)

    # Transport mode badges (2000s Tube style)
    update("Prestwick International Airport", badges=["airport"])
    update("Glasgow Airport", badges=["airport"])
    update("Gourock", badges=["ferry"])
    update("Wemyss Bay", badges=["ferry"])
    update("Largs", badges=["ferry"])
    update("Ardrossan Harbour", badges=["ferry"])
    update("Partick", badges=["subway"])
    update("Buchanan Street", badges=["subway"])
    update("St Enoch", badges=["subway"])
    update("Govan", badges=["subway"])
    update("Central HL", badges=["rail"])
    update("Queen Street HL", badges=["rail"])

    # Curated label placements for clean, zero-collision typography
    label_sides = {
        "Helensburgh Central": "W",
        "Craigendoran": "S",
        "Cardross": "S",
        "Dalreoch": "NW",
        "Balloch": "N",
        "Alexandria": "E",
        "Renton": "E",
        "Dumbarton Central": "S",
        "Dumbarton East": "N",
        "Bowling": "S",
        "Kilpatrick": "N",
        "Dalmuir": "N",
        "Singer": "N",
        "Drumry": "S",
        "Drumchapel": "N",
        "Westerton": "NE",
        "Milngavie": "N",
        "Hillfoot": "E",
        "Bearsden": "E",
        "Clydebank": "SW",
        "Yoker": "SW",
        "Garscadden": "S",
        "Scotstounhill": "N",
        "Jordanhill": "S",
        "Anniesland": "E",
        "Hyndland": "NE",
        "Partick": "W",
        "Kelvinhall": "E",
        "Charing Cross": "S",
        "Exhibition Centre": "NE",
        "Anderston": "NE",
        "Queen Street LL": "SW",
        "Queen Street HL": "W",
        "High Street": "N",
        "Bellgrove": "S",
        "Duke Street": "E",
        "Alexandra Parade": "E",
        "Barnhill": "W",
        "Buchanan Street": "E",
        "St Enoch": "E",
        "Cowcaddens": "N",
        "Hillhead": "S",
        "Kelvinbridge": "N",
        "St George's Cross": "S",
        "Bridge Street": "S",
        "West Street": "S",
        "Shields Road": "S",
        "Kinning Park": "S",
        "Cessnock": "W",
        "Ibrox": "W",
        "Govan": "E",
        "Cardonald": "N",
        "Hillington East": "S",
        "Hillington West": "N",
        "Paisley Gilmour Street": "W",
        "Central LL": "NW",
        "Central HL": "W",
        "Argyle Street": "S",
        "Bridgeton": "S",
        "Dalmarnock": "N",
        "Rutherglen": "SW",
        "Maryhill": "N",
        "Summerston": "S",
        "Gilshochill": "N",
        "Possilpark & Parkhouse": "N",
        "Ashfield": "S",
        "Kelvindale": "E",
        "Pollokshields East": "E",
        "Langside": "S",
        "Cathcart": "NW",
        "Pollokshaws East": "E",
        "Shawlands": "E",
        "Maxwell Park": "E",
        "Pollokshields West": "E",
        "Crossmyloof": "W",
        "Pollokshaws West": "W",
        "Thornliebank": "E",
        "Giffnock": "E",
        "Clarkston": "E",
        "Busby": "E",
        "Thorntonhall": "E",
        "Hairmyres": "E",
        "East Kilbride": "E",
        "Kennishead": "NW",
        "Priesthill & Darnley": "NW",
        "Nitshill": "NW",
        "Barrhead": "NW",
        "Dunlop": "NW",
        "Stewarton": "NW",
        "Kilmaurs": "NW",
        "Kilmarnock": "SE",
        "Auchinleck": "SE",
        "New Cumnock": "SE",
        "Dumfries and Carlisle": "SE",
        "Dumbreck": "E",
        "Corkerhill": "E",
        "Mosspark": "S",
        "Crookston": "N",
        "Hawkhead": "S",
        "Paisley Canal": "S",
        "Mount Florida": "W",
        "Queens Park": "E",
        "Crosshill": "E",
        "Kings Park": "S",
        "Croftfoot": "N",
        "Burnside": "S",
        "Kirkhill": "N",
        "Newton": "E",
        "Blantyre": "W",
        "Hamilton West": "W",
        "Hamilton Central": "W",
        "Chatelherault": "E",
        "Merryton": "E",
        "Larkhall": "E",
        "Muirend": "E",
        "Williamwood": "E",
        "Whitecraigs": "E",
        "Patterton": "E",
        "Balgray": "E",
        "Neilston": "E",
        "Cambuslang": "N",
        "Uddingston": "N",
        "Bellshill": "N",
        "Carmyle": "S",
        "Mount Vernon": "N",
        "Baillieston": "S",
        "Bargeddie": "N",
        "Kirkwood": "S",
        "Whifflet": "E",
        "Coatbridge Central": "E",
        "Greenfaulds": "NW",
        "Gartcosh": "N",
        "Stepps": "S",
        "Robroyston": "N",
        "Springburn": "N",
        "Cumbernauld": "NE",
        "Falkirk Grahamston": "NE",
        "Bishopbriggs": "W",
        "Lenzie": "W",
        "Croy": "W",
        "Stirling and the north": "N",
        "Edinburgh via Falkirk High": "E",
        "Blairhill": "N",
        "Easterhouse": "S",
        "Garrowhill": "N",
        "Shettleston": "S",
        "Carntyne": "N",
        "Coatbridge Sunnyside": "N",
        "Coatdyke": "S",
        "Airdrie": "N",
        "Drumgelloch": "S",
        "Caldercruix": "N",
        "Edinburgh via Bathgate": "E",
        "Holytown": "N",
        "Carfin": "S",
        "Cleland": "N",
        "Hartwood": "S",
        "Shotts": "N",
        "Edinburgh via Shotts": "E",
        "Motherwell": "E",
        "Airbles": "NE",
        "Shieldmuir": "SW",
        "Wishaw": "SW",
        "Carluke": "SW",
        "Carstairs": "N",
        "Edinburgh via Carstairs": "E",
        "Lanark": "SE",
        "Glasgow Airport": "E",
        "GAIA": "SE",
        "Renfrew Riverside": "SE",
        "Park Mains": "W",
        "Braehead": "N",
        "QEUH": "N",
        "Plantation": "SW",
        "Old Drumchapel": "W",
        "Royal Alexandra Hospital": "E",
        "Glenburn": "E",
        "Kirkintilloch North": "E",
        "Kirkintilloch": "E",
        "Stobhill Hospital": "E",
        "Barmulloch North": "E",
        "Barmulloch South": "E",
        "Johnstone": "NW",
        "Milliken Park": "NW",
        "Howwood": "NW",
        "Lochwinnoch": "NW",
        "Glengarnock": "NW",
        "Dalry": "NW",
        "Kilwinning": "SE",
        "Stevenston": "S",
        "Saltcoats": "N",
        "Ardrossan South Beach": "S",
        "Ardrossan Town": "N",
        "Ardrossan Harbour": "S",
        "West Kilbride": "E",
        "Fairlie": "E",
        "Largs": "E",
        "Irvine": "W",
        "Barassie": "W",
        "Troon": "W",
        "Prestwick International Airport": "W",
        "Prestwick Town": "W",
        "Newton-on-Ayr": "W",
        "Ayr": "W",
        "Maybole": "W",
        "Girvan": "W",
        "Barrhill": "W",
        "Stranraer": "E",
        "Port Glasgow": "N",
        "Bishopton": "N",
        "Langbank": "S",
        "Woodhall": "N",
        "Bogston": "S",
        "Cartsdyke": "N",
        "Greenock Central": "S",
        "Greenock West": "N",
        "Fort Matilda": "S",
        "Gourock": "N",
        "Paisley St James": "SW",
        "Whinhill": "E",
        "Drumfrochar": "E",
        "Branchton": "S",
        "Inverkip": "N",
        "Wemyss Bay": "S",
        "Helensburgh Upper": "E",
        "Garelochhead": "E",
        "Arrochar & Tarbet": "E",
        "Ardlui": "E",
        "Oban, Fort William & Mallaig": "E",
    }
    for name, side in label_sides.items():
        update(name, label=side)

    links = [
        [slug_id(a), slug_id(b), kind]
        for a, b, kind in [
            ("Central HL", "Central LL", "internal"),
            ("Queen Street HL", "Queen Street LL", "internal"),
            ("Queen Street LL", "Buchanan Street", "walk"),
            ("Central LL", "St Enoch", "walk"),
            ("QEUH", "Govan", "walk"),
        ]
    ]

    # 7. 2000s Tube-style octilinear River Clyde & Firth of Clyde ribbon
    # Threads geographically between North-bank stations (Helensburgh, Dumbarton, Clydebank, Yoker, Partick,
    # Exhibition Centre, Anderston, Central HL/LL, St Enoch, Bridgeton, Dalmarnock) and South-bank stations
    # (Gourock, Port Glasgow, Bishopton, Renfrew, Braehead, QEUH, Govan, Plantation, Bridge St, Rutherglen).
    water = [
        {
            "id": "river-clyde-upper",
            "name": "River Clyde",
            "kind": "river",
            "width": 16,
            "radius": 40,
            "points": [
                [2260, 1025],
                [2180, 945],
                [1955, 945],
                [1860, 850],
                [1800, 910],
                [1470, 910],
                [1150, 590],
                [830, 590],
                [775, 535],
                [560, 535],
            ],
            "label": {"text": "River Clyde", "x": 1626, "y": 910, "angle": 0, "size": 12.5},
        },
        {
            "id": "clyde-estuary",
            "name": "Firth of Clyde",
            "kind": "river",
            "width": 36,
            "radius": 55,
            "points": [
                [580, 535],
                [210, 535],
                [65, 680],
                [65, 1340],
            ],
            "label": {"text": "Firth of Clyde", "x": 385, "y": 535, "angle": 0, "size": 14},
        },
    ]

    notes = [
        "Scope: principal SPT / Strathclyde suburban and regional corridors, interchanges, and ferry/airport gateways, drawn in early-2000s Beck octilinear conventions.",
        "Service motifs: solid lines denote regular corridors; piped (chequered) lines denote limited or restricted services (Carstairs, Kilmarnock-Troon, and south of Girvan to Stranraer); hollow lines denote SPT Option C indicative Clyde Metro corridors.",
        "Station dagger (†): denotes restricted or infrequent service calls (West Highland stops north of Helensburgh Upper, Carstairs, Thorntonhall, and Barrhill). Consult live ScotRail timetables before travel.",
        "Balgray (Neilston branch) and relocated Hairmyres (East Kilbride corridor) reflect 2025-2026 network updates.",
    ]

    project = {
        "version": 1,
        "title": "Strathclyde Rail",
        "subtitle": "Regional rail, Subway & indicative metro  ·  Beck schematic edition",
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
    compiled = build_strathclyde()
    write_json(ROOT / "web" / "strathclyde.json", compiled)
    unpack(compiled, ROOT / "examples" / "strathclyde")
    print(
        f"Built Strathclyde starter: {len(compiled['stations'])} nodes, "
        f"{len(compiled['routes'])} sections, synced examples/strathclyde/."
    )
