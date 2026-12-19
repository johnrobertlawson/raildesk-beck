#!/usr/bin/env python3
"""Compile the Tyne-Wear-Tees '2050 Vision' regional schematic into web/tyne-wear-tees-2050.json and examples/tyne-wear-tees-2050/.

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
    ["Nexus Metro & Local Rail Strategy / MetroFutures (Washington, Cobalt & West End)", "https://www.nexus.org.uk/metro"],
    ["Newcastle West End tram / light-rail campaign & Project Orpheus legacy", "https://www.bylinesnetwork.org/north-east/plea-to-revive-plan-for-metro-or-trams-to-newcastle-west-end/"],
    ["North East Combined Authority — Leamside Line, Washington Metro Loop & Northumberland Line Ph. 2", "https://www.northeast-ca.gov.uk/"],
    ["Tees Valley Combined Authority — Teesside Park, Nunthorpe Parkway & Teesworks connectivity", "https://teesvalley-ca.gov.uk/"],
    ["Railfuture North East — Stillington Line, Ferryhill, West Cornforth & Gilsland campaigns", "https://www.railfuture.org.uk/North-East"],
    ["East Cleveland / Boulby line passenger reopening campaign (Saltburn–Loftus–Boulby)", "https://www.eskvalleyrailway.co.uk/"],
    ["North Yorkshire Moors, Wensleydale (to Garsdale) & Weardale (to Eastgate) heritage railways", "https://www.nymr.co.uk/"],
    ["Design touchstone: February 2000 London Underground pocket map", "https://foi.tfl.gov.uk/FOI-3352-2425/Pocket%20Tube%20Map%20-%20February%202000.pdf"],
]

# Tuple format: (display_name, hex_color, line_style, optional_legend_note, optional_note_color)
# 15 line families arranged cleanly across 5 balanced 3-column rows in the 2000-style Key Cartouche.
PALETTE: dict[str, tuple[str, str, str, str | None, str | None]] = {
    "EC": ("East Coast Main Line", "#c8102e", "solid", None, None),
    "TV": ("Tyne Valley", "#1d4ed8", "solid", None, None),
    "NL": ("Northumberland Line", "#e85d04", "solid", None, None),
    "GC": ("Grand Central · Sunderland – London", "#1f2937", "solid", None, None),
    "TS": ("Tees Valley & East Cleveland", "#9a4b12", "solid", None, None),
    "DC": ("Durham Coast, Tyne Valley & Esk Valley", "#7b2cbf", "solid", None, None),
    "NY": ("TransPennine Express · Redcar / Saltburn – York", "#0095d9", "solid", None, None),
    "LR": ("Leamside & Stillington Line (2050)", "#475569", "solid", None, None),
    "MG": ("Metro · Green Line", "#009a44", "double", None, None),
    "MY": ("Metro · Yellow Line", "#e6a100", "double", None, None),
    "WM": ("Metro · Pink Line (Washington & Cobalt)", "#db2777", "double", None, None),
    "TT": ("Tram-Train · West End, Team Valley & Middlehaven", "#00a4a7", "triple", None, None),
    "NYMR": ("North Yorkshire Moors Railway", "#4d7c0f", "solid", "Heritage: open Mar–Nov & winter specials", "#1d4ed8"),
    "WR": ("Wensleydale Railway", "#0f766e", "solid", "Heritage: open weekends & school holidays", "#1d4ed8"),
    "WD": ("Weardale Railway", "#881337", "solid", "Heritage: open seasonal & weekends", "#1d4ed8"),
}


def slug_id(name: str) -> str:
    norm = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", norm).strip("-")


def build_tyne_wear_tees_2050() -> dict[str, Any]:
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

    # 1. East Coast Main Line (ECML) — dead-straight vertical spine at x=1005 with reopened Ferryhill interchange
    section(
        "EC",
        "York and London@1005,2083|Northallerton@1005,2007|Darlington@1005,1712|"
        "Ferryhill@1005,1475|Durham@1005,1320|Chester-le-Street@1005,1140|Newcastle@1005,875|"
        "Manors Rail@1005,829|+1005,697|Cramlington@1005,304|Morpeth@1005,252|"
        "~Pegswood@1005,218|~Widdrington@1005,184|~Acklington@1005,150|Alnmouth@1005,114|"
        "+1005,70|Berwick and Edinburgh@1005,20",
    )
    section(
        "EC",
        "Morpeth|Pegswood|Widdrington|Acklington|Alnmouth|+1005,70|Chathill@1055,20",
        "limited",
    )
    section(
        "EC",
        "~York and London|~Northallerton|~Yarm@1175,1837|+1232,1780|+1488,1780|"
        "Thornaby South@1595,1780|Middlesbrough LNER@1775,1780",
        "limited",
    )

    # 2. Northumberland Line — Phase 1 baseline + Phase 2 2050 built-out extension (Woodhorn & Newbiggin-by-the-Sea)
    section(
        "NL",
        "Newcastle|Manors Rail|+1005,697|Northumberland Park Rail@1207,495|"
        "Seaton Delaval@1442,260|Newsham@1517,185|Blyth Bebside@1615,185|"
        "Bedlington@1710,185|Ashington@1805,185",
    )
    section(
        "NL",
        "Ashington|Woodhorn@1905,185|Newbiggin-by-the-Sea@2005,185",
        "vision",
    )

    # 3. Tyne Valley Line (with reopened Gilsland station for Hadrian's Wall)
    section(
        "TV",
        "Carlisle@20,1255|Wetheral@55,1220|Brampton@90,1185|Gilsland@125,1150|"
        "Haltwhistle@160,1115|Bardon Mill@195,1080|Haydon Bridge@230,1045|"
        "Hexham@265,1010|Corbridge@320,1010|Riding Mill@375,1010|Stocksfield@430,1010|"
        "Prudhoe@485,1010|Wylam@540,1010|Blaydon@595,1010|Metrocentre@650,1010|"
        "~Dunston@705,1010|+750,1010|+825,935|Newcastle Tyne@945,935",
    )

    # 4. Durham Coast, Tyne Valley & Esk Valley (Easington, Horden & Peterlee, and Nunthorpe Parkway 2050 turnback)
    section(
        "DC",
        "Carlisle|Wetheral|Brampton|Gilsland|Haltwhistle|Bardon Mill|Haydon Bridge|Hexham",
        "limited",
    )
    section(
        "DC",
        "Hexham|Corbridge|Riding Mill|Stocksfield|Prudhoe|Wylam|Blaydon|Metrocentre|Dunston|"
        "+750,1010|+825,935|Newcastle Tyne|+1055,935|+1117,997|Heworth Rail@1175,997|"
        "+1225,997|+1263,1035|Pelaw@1335,1035|~Fellgate@1485,1035|~Brockley Whins@1600,1035|"
        "~East Boldon@1715,1035|~Seaburn@1830,1035|+1945,1035|~Stadium of Light@1945,1092|"
        "~St Peter's@1945,1142|+1945,1192|Sunderland@1945,1252|+1945,1306|"
        "Seaham@1945,1328|Easington@1945,1354|Horden and Peterlee@1945,1384|Hartlepool@1945,1414|"
        "+1945,1446|+1907,1484|Seaton Carew@1882,1509|+1857,1534|Billingham@1705,1534|"
        "Stockton@1525,1534|+1525,1746|Thornaby DC@1595,1746|Middlesbrough DC@1775,1746|"
        "+1875,1746|James Cook@1875,1796|Marton@1875,1833|Gypsy Lane@1875,1870|Nunthorpe@1875,1907",
    )
    section(
        "DC",
        "Nunthorpe|Nunthorpe Parkway@1875,1947",
        "vision",
    )
    section(
        "DC",
        "Nunthorpe Parkway|Great Ayton@1875,1987|Battersby@1875,2027|+1875,2065|"
        "Kildale@1930,2065|Commondale@1985,2065|Castleton Moor@2040,2065|"
        "Danby@2095,2065|Lealholm@2150,2065|Glaisdale@2205,2065|"
        "Egton@2260,2065|Grosmont@2315,2065|Sleights@2400,2065|"
        "Ruswarp@2470,2065|Whitby@2535,2065",
        "limited",
    )

    # 5. Bishop Line, Tees Valley, East Cleveland (Saltburn–Boulby) & Seal Sands Nature Reserve eco-branch
    section(
        "TS",
        "Bishop Auckland@695,1444|Shildon@745,1494|Newton Aycliffe@800,1549|"
        "Heighington@855,1604|North Road@910,1659|+963,1712|Darlington|"
        "Dinsdale@1060,1712|Teesside Airport@1118,1712|Allens West@1198,1712|"
        "+1246,1712|Eaglescliffe@1300,1712|Thornaby@1595,1712|Teesside Park@1685,1712|"
        "Middlesbrough@1775,1712|South Bank@1895,1712|Teesport Parkway@1998,1712|"
        "Redcar Central@2088,1712|Redcar East@2178,1712|Longbeck@2268,1712|"
        "Marske@2358,1712|Saltburn@2445,1712",
    )
    section(
        "TS",
        "Saltburn|+2495,1712|+2535,1752|Brotton@2535,1794|Skinningrove@2535,1836|"
        "Loftus@2535,1878|Boulby@2535,1920",
        "vision",
    )
    section(
        "TS",
        "~Allens West|+1246,1712|Eaglescliffe North@1273,1685|+1424,1534|+1478,1534|Stockton|"
        "Billingham|+1857,1534|Seaton Carew|+1907,1484|Hartlepool TS@1907,1414",
        "limited",
    )
    section(
        "TS",
        "Darlington|~Ferryhill|Durham|Chester-le-Street|Newcastle",
        "limited",
    )
    section(
        "TS",
        "Billingham Port@1705,1566|Port Clarence@1815,1566|Seal Sands Nature Reserve@1930,1566",
        "limited",
    )

    # 6. Grand Central & TransPennine Express
    section(
        "GC",
        "Sunderland GC@1919,1280|+1945,1306|Seaham|~Easington|~Horden and Peterlee|Hartlepool|"
        "+1945,1446|+1907,1484|~Seaton Carew|+1857,1534|~Billingham|~Stockton|+1478,1534|"
        "Eaglescliffe|+1232,1780|~Yarm|Northallerton|York and London",
    )
    section(
        "NY",
        "Redcar Central|~Teesport Parkway|~South Bank|Middlesbrough|~Teesside Park|Thornaby|"
        "Eaglescliffe|+1232,1780|Yarm|Northallerton|York and London",
    )
    section(
        "NY",
        "Redcar Central|~Redcar East|~Longbeck|~Marske|Saltburn",
        "limited",
    )

    # 7. Leamside & Stillington 2050 Heavy-Rail Network (Jubilee slate with 2050 tinted core)
    #    - Pelaw -> Washington -> Penshaw (O) -> Fencehouses -> Durham (Belmont) -> Shincliffe -> Ferryhill -> Darlington
    #    - Stillington branch: Ferryhill -> West Cornforth -> Sedgefield Parkway -> Stillington -> Stockton -> Thornaby -> Middlesbrough
    section(
        "LR",
        "Pelaw Proposed@1295,1075|Follingsby@1295,1108|Washington North@1295,1144|"
        "Washington South@1295,1180|Penshaw@1295,1222|Fencehouses@1235,1282|"
        "Durham Belmont@1175,1342|Shincliffe@1115,1402|Ferryhill East@1042,1475|"
        "Darlington East@1042,1675",
        "vision",
    )
    section(
        "LR",
        "Ferryhill East|+1064,1497|West Cornforth@1155,1497|Sedgefield Parkway@1265,1497|"
        "Stillington@1375,1497|Stockton Stillington@1488,1497|+1488,1780|"
        "Thornaby South|Middlesbrough LNER",
        "vision",
    )

    # 8. Heritage Railways (all three operational as piped seasonal heritage lines, built out to Garsdale & Eastgate)
    section(
        "NYMR",
        "Pickering@2315,2205|Levisham@2315,2170|Newtondale Halt@2315,2135|"
        "Goathland@2315,2100|Grosmont|~Sleights|~Ruswarp|Whitby",
        "limited",
    )
    section(
        "WR",
        "Northallerton West@955,1952|+910,1997|Scruton@845,1997|Leeming Bar@760,1997|"
        "Bedale@675,1997|Finghall Lane@590,1997|Leyburn@505,1997|Redmire@420,1997|"
        "Aysgarth@320,1997|Hawes@220,1997|Garsdale@120,1997",
        "limited",
    )
    section(
        "WD",
        "Bishop Auckland West@650,1444|Witton-le-Wear@560,1444|Wolsingham@470,1444|"
        "Kingfisher Halt@380,1444|Frosterley@290,1444|Stanhope@200,1444|Eastgate@105,1444",
        "limited",
    )

    # 9. Tyne & Wear Metro — Green Line (plus 1-stop 2050 Ponteland extension west of Newcastle Airport)
    section(
        "MG",
        "Ponteland@85,445|Newcastle Airport@175,445",
        "vision",
    )
    section(
        "MG",
        "Newcastle Airport|Callerton Parkway@265,445|Bank Foot@355,445|"
        "Kingston Park@445,445|Fawdon@537,445|Wansbeck Road@630,445|"
        "+795,445|Regent Centre@840,490|South Gosforth@885,535|"
        "Ilford Road@885,579|West Jesmond@885,623|Jesmond@885,667|"
        "Haymarket@885,711|Monument@885,755|Central Station@885,875|"
        "Gateshead@885,985|+885,1035|Gateshead Stadium@945,1035|Felling@1085,1035|"
        "Heworth Metro@1175,1035|+1221,1035|+1263,1035|Pelaw|"
        "Fellgate|Brockley Whins|East Boldon|Seaburn|+1945,1035|"
        "Stadium of Light|St Peter's|+1945,1192|Sunderland Metro@1915,1222|"
        "Park Lane@1835,1222|University@1745,1222|Millfield@1655,1222|"
        "Pallion@1565,1222|South Hylton@1475,1222",
    )

    # 10. Tyne & Wear Metro — Yellow Line
    section(
        "MY",
        "St James@790,791|Monument EW@921,791|Manors Metro@1048,791|Byker@1140,791|"
        "Chillingham Road@1220,791|Walkergate@1300,791|Wallsend@1380,791|"
        "Hadrian Road@1460,791|Howdon@1540,791|Percy Main@1620,791|"
        "Meadow Well@1700,791|North Shields@1785,791|+1865,791|+1915,741|"
        "Tynemouth@1915,660|Cullercoats@1915,600|Whitley Bay@1915,540|"
        "+1915,495|+1865,445|Monkseaton@1655,445|West Monkseaton@1505,445|"
        "Shiremoor@1355,445|Northumberland Park Metro@1207,445|"
        "Palmersville@1162,445|Benton@1115,445|Four Lane Ends@1065,445|"
        "+975,445|Longbenton@945,475|South Gosforth",
    )
    section(
        "MY",
        "South Gosforth|Ilford Road|West Jesmond|Jesmond|Haymarket|Monument|Central Station|"
        "Gateshead|+885,1035|Gateshead Stadium|Felling|Heworth Metro|+1221,1035|+1267,989|"
        "Pelaw Yellow@1335,989|Hebburn@1435,989|Jarrow@1525,989|Bede@1615,989|"
        "Simonside@1705,989|Tyne Dock@1795,989|Chichester@1885,989|South Shields@1975,989",
    )

    # 11. Tyne & Wear Metro — Pink Line (2050 Washington Metro Loop via Penshaw & Cobalt / Silverlink Inner Loop)
    section(
        "WM",
        "Pelaw Proposed|Follingsby|Washington North|Washington South|Penshaw|South Hylton",
        "vision",
    )
    section(
        "WM",
        "Northumberland Park Cobalt@1245,483|+1532,483|+1582,533|"
        "Cobalt@1582,585|Silverlink@1582,660|Percy Main Cobalt@1582,753",
        "vision",
    )

    # 12. 2050 Tram-Train & Street-Running Corridors (TfL triple-line motif in DLR turquoise)
    #     - Tyneside: Newcastle West End (St James – Westgate – Benwell – Scotswood) -> Metrocentre -> Team Valley -> Lamesley -> Gateshead
    #     - Teesside: Dockside chord (Thornaby – Teesside Park – Middlesbrough – street-running Middlehaven – Teesport Parkway)
    section(
        "TT",
        "St James|Westgate@710,791|Benwell@630,791|+585,791|Scotswood@585,855|"
        "+585,905|+650,970|Metrocentre|+650,1095|Team Valley@725,1095|"
        "Lamesley@800,1095|+847,1095|Gateshead Tram@847,985",
    )
    section(
        "TT",
        "Thornaby Tram@1595,1664|Teesside Park Tram@1685,1664|Middlesbrough Tram@1775,1664|"
        "Middlehaven@1875,1664|Teesport Parkway Tram@1998,1664",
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
        "St James",
        "Newcastle Airport",
        "South Gosforth",
        "Manors Rail",
        "Manors Metro",
        "Alnmouth",
        "Northumberland Park Rail",
        "Northumberland Park Metro",
        "Northumberland Park Cobalt",
        "Ashington",
        "Percy Main",
        "Percy Main Cobalt",
        "Hexham",
        "Metrocentre",
        "Gateshead",
        "Gateshead Tram",
        "Heworth Rail",
        "Heworth Metro",
        "Pelaw",
        "Pelaw Yellow",
        "Pelaw Proposed",
        "Penshaw",
        "Sunderland",
        "Sunderland Metro",
        "Sunderland GC",
        "South Hylton",
        "Ferryhill",
        "Ferryhill East",
        "Hartlepool",
        "Hartlepool TS",
        "Billingham",
        "Billingham Port",
        "Stockton",
        "Stockton Stillington",
        "Eaglescliffe",
        "Eaglescliffe North",
        "Thornaby Tram",
        "Thornaby",
        "Thornaby DC",
        "Thornaby South",
        "Teesside Park Tram",
        "Teesside Park",
        "Middlesbrough Tram",
        "Middlesbrough",
        "Middlesbrough DC",
        "Middlesbrough LNER",
        "Teesport Parkway Tram",
        "Teesport Parkway",
        "Redcar Central",
        "Saltburn",
        "Darlington",
        "Darlington East",
        "Bishop Auckland",
        "Bishop Auckland West",
        "Northallerton",
        "Northallerton West",
        "Nunthorpe Parkway",
        "Grosmont",
        "Whitby",
    ):
        update(name, kind="ring")

    # Restricted / infrequent National Rail calls & published heritage request-stop halts (†)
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
        "Newtondale Halt",
        "Finghall Lane",
        "Kingfisher Halt",
    ):
        update(name, limited=True)

    # External off-map transport mode badges only (including reopened Teesside Airport!)
    update("Newcastle Airport", badges=["airport"])
    update("Teesside Airport", badges=["airport"])
    update("North Shields", badges=["ferry"])
    update("South Shields", badges=["ferry"])

    # Clean complex port names for fused white O-O / multi-O stadiums & walk complexes
    update("Newcastle Tyne", name="")
    update("Monument EW", name="")
    update("Manors Rail", name="Manors")
    update("Manors Metro", name="Manors (Metro)")
    update("Gateshead", name="Gateshead")
    update("Gateshead Tram", name="")
    update("Heworth Rail", name="")
    update("Heworth Metro", name="Heworth")
    update("Pelaw", name="")
    update("Pelaw Yellow", name="Pelaw")
    update("Pelaw Proposed", name="")
    update("Northumberland Park Rail", name="Northumberland Park")
    update("Northumberland Park Metro", name="")
    update("Northumberland Park Cobalt", name="")
    update("Percy Main Cobalt", name="")
    update("Sunderland", name="Sunderland")
    update("Sunderland Metro", name="")
    update("Sunderland GC", name="")
    update("Horden and Peterlee", name="Horden & Peterlee")
    update("Ferryhill", name="Ferryhill")
    update("Ferryhill East", name="")
    update("Hartlepool", name="Hartlepool")
    update("Hartlepool TS", name="")
    update("Billingham", name="Billingham")
    update("Billingham Port", name="")
    update("Stockton", name="Stockton")
    update("Stockton Stillington", name="")
    update("Eaglescliffe", name="")
    update("Eaglescliffe North", name="Eaglescliffe")
    update("Thornaby Tram", name="")
    update("Thornaby", name="")
    update("Thornaby DC", name="")
    update("Thornaby South", name="Thornaby")
    update("Teesside Park Tram", name="Teesside Park")
    update("Teesside Park", name="")
    update("Middlesbrough Tram", name="Middlesbrough")
    update("Middlesbrough", name="")
    update("Middlesbrough DC", name="")
    update("Middlesbrough LNER", name="")
    update("Teesport Parkway Tram", name="Teesport Parkway")
    update("Teesport Parkway", name="")
    update("Darlington East", name="")
    update("Durham Belmont", name="Durham (Belmont)")

    # Curated label placements
    label_sides = {
        "York and London": "S",
        "Northallerton": "E",
        "Northallerton West": "NW",
        "Darlington": "SW",
        "Ferryhill": "W",
        "Durham": "W",
        "Chester-le-Street": "W",
        "Newcastle": "E",
        "Central Station": "W",
        "Monument": "W",
        "St James": "S",
        "Westgate": "N",
        "Benwell": "N",
        "Scotswood": "W",
        "Manors Rail": "W",
        "Manors Metro": "NE",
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
        "Newbiggin-by-the-Sea": "N",
        "Carlisle": "SW",
        "Wetheral": "NW",
        "Brampton": "SE",
        "Gilsland": "NW",
        "Haltwhistle": "SE",
        "Bardon Mill": "NW",
        "Haydon Bridge": "SE",
        "Hexham": "N",
        "Corbridge": "S",
        "Riding Mill": "N",
        "Stocksfield": "S",
        "Prudhoe": "N",
        "Wylam": "S",
        "Blaydon": "N",
        "Metrocentre": "SW",
        "Team Valley": "S",
        "Lamesley": "S",
        "Dunston": "N",
        "Ponteland": "S",
        "Newcastle Airport": "S",
        "Callerton Parkway": "S",
        "Bank Foot": "S",
        "Kingston Park": "S",
        "Fawdon": "S",
        "Wansbeck Road": "S",
        "Regent Centre": "W",
        "South Gosforth": "W",
        "Ilford Road": "W",
        "West Jesmond": "W",
        "Jesmond": "W",
        "Haymarket": "W",
        "Gateshead": "E",
        "Gateshead Stadium": "S",
        "Felling": "S",
        "Heworth Metro": "S",
        "Pelaw Yellow": "N",
        "Byker": "S",
        "Chillingham Road": "N",
        "Walkergate": "S",
        "Wallsend": "N",
        "Hadrian Road": "S",
        "Howdon": "N",
        "Percy Main": "S",
        "Cobalt": "E",
        "Silverlink": "E",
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
        "Four Lane Ends": "S",
        "Longbenton": "NW",
        "Hebburn": "N",
        "Jarrow": "N",
        "Bede": "N",
        "Simonside": "N",
        "Tyne Dock": "N",
        "Chichester": "N",
        "South Shields": "E",
        "Fellgate": "S",
        "Brockley Whins": "S",
        "East Boldon": "S",
        "Seaburn": "S",
        "Stadium of Light": "W",
        "St Peter's": "W",
        "Sunderland": "E",
        "Park Lane": "S",
        "University": "S",
        "Millfield": "S",
        "Pallion": "S",
        "South Hylton": "N",
        "Seaham": "E",
        "Easington": "E",
        "Horden and Peterlee": "E",
        "Hartlepool": "E",
        "Seaton Carew": "SE",
        "Billingham": "N",
        "Port Clarence": "S",
        "Seal Sands Nature Reserve": "E",
        "Stockton": "NE",
        "West Cornforth": "N",
        "Sedgefield Parkway": "N",
        "Stillington": "N",
        "Thornaby South": "S",
        "Teesside Park Tram": "N",
        "Middlesbrough Tram": "N",
        "Middlehaven": "N",
        "South Bank": "N",
        "Teesport Parkway Tram": "N",
        "Redcar Central": "S",
        "Redcar East": "N",
        "Longbeck": "N",
        "Marske": "N",
        "Saltburn": "N",
        "Brotton": "W",
        "Skinningrove": "W",
        "Loftus": "W",
        "Boulby": "W",
        "Bishop Auckland": "NE",
        "Bishop Auckland West": "SW",
        "Witton-le-Wear": "N",
        "Wolsingham": "S",
        "Kingfisher Halt": "N",
        "Frosterley": "S",
        "Stanhope": "N",
        "Eastgate": "W",
        "Shildon": "SW",
        "Newton Aycliffe": "SW",
        "Heighington": "SW",
        "North Road": "SW",
        "Dinsdale": "S",
        "Teesside Airport": "N",
        "Allens West": "S",
        "Eaglescliffe North": "NW",
        "Yarm": "SE",
        "James Cook": "W",
        "Marton": "W",
        "Gypsy Lane": "W",
        "Nunthorpe": "W",
        "Nunthorpe Parkway": "E",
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
        "Redmire": "N",
        "Aysgarth": "S",
        "Hawes": "N",
        "Garsdale": "W",
        "Follingsby": "W",
        "Washington North": "W",
        "Washington South": "W",
        "Penshaw": "W",
        "Fencehouses": "NW",
        "Durham Belmont": "NW",
        "Shincliffe": "NW",
    }
    for name, side in label_sides.items():
        update(name, label=side)

    links = [
        [slug_id(a), slug_id(b), kind]
        for a, b, kind in [
            ("Central Station", "Newcastle Tyne", "internal"),
            ("Newcastle Tyne", "Newcastle", "internal"),
            ("Monument", "Monument EW", "internal"),
            ("Gateshead Tram", "Gateshead", "internal"),
            ("Heworth Rail", "Heworth Metro", "internal"),
            ("Pelaw Yellow", "Pelaw", "internal"),
            ("Pelaw", "Pelaw Proposed", "internal"),
            ("Northumberland Park Rail", "Northumberland Park Metro", "internal"),
            ("Northumberland Park Metro", "Northumberland Park Cobalt", "internal"),
            ("Percy Main", "Percy Main Cobalt", "internal"),
            ("Sunderland Metro", "Sunderland", "internal"),
            ("Sunderland", "Sunderland GC", "internal"),
            ("Ferryhill", "Ferryhill East", "internal"),
            ("Hartlepool", "Hartlepool TS", "internal"),
            ("Billingham", "Billingham Port", "internal"),
            ("Stockton Stillington", "Stockton", "internal"),
            ("Eaglescliffe", "Eaglescliffe North", "internal"),
            ("Thornaby Tram", "Thornaby", "internal"),
            ("Thornaby", "Thornaby DC", "internal"),
            ("Thornaby DC", "Thornaby South", "internal"),
            ("Teesside Park Tram", "Teesside Park", "internal"),
            ("Middlesbrough Tram", "Middlesbrough", "internal"),
            ("Middlesbrough", "Middlesbrough DC", "internal"),
            ("Middlesbrough DC", "Middlesbrough LNER", "internal"),
            ("Teesport Parkway Tram", "Teesport Parkway", "internal"),
            ("Darlington", "Darlington East", "internal"),
            ("Manors Rail", "Manors Metro", "walk"),
            ("Bishop Auckland", "Bishop Auckland West", "walk"),
            ("Northallerton", "Northallerton West", "walk"),
        ]
    ]

    # Schematic North Sea / Durham Coast motif seamlessly fused with River Tyne, River Wear & River Tees
    water = [
        {
            "id": "north-sea-durham-coast",
            "name": "North Sea & Durham Coast",
            "kind": "river",
            "width": 32,
            "radius": 44,
            "points": [
                [2120, 45],
                [2120, 325],
                [2080, 365],
                [2080, 790],
                [2155, 865],
                [2155, 1025],
                [2085, 1095],
                [2085, 1508],
                [2145, 1568],
                [2545, 1568],
                [2675, 1698],
                [2675, 2170],
            ],
            "labels": [
                {"text": "North Sea", "x": 2120, "y": 175, "angle": 90, "size": 13.0},
                {"text": "Durham Coast", "x": 2085, "y": 1295, "angle": 90, "size": 12.5},
                {"text": "Tees Bay", "x": 2335, "y": 1568, "angle": 0, "size": 12.0},
                {"text": "North Sea", "x": 2675, "y": 1915, "angle": 90, "size": 13.0},
            ],
        },
        {
            "id": "river-tyne",
            "name": "River Tyne",
            "kind": "river",
            "width": 16,
            "radius": 38,
            "points": [
                [150, 940],
                [740, 940],
                [765, 965],
                [1145, 965],
                [1220, 890],
                [2155, 890],
            ],
            "label": {"text": "River Tyne", "x": 420, "y": 940, "angle": 0, "size": 12.0},
        },
        {
            "id": "river-wear",
            "name": "River Wear",
            "kind": "river",
            "width": 13,
            "radius": 35,
            "points": [
                [835, 1280],
                [895, 1340],
                [1080, 1340],
                [1219, 1201],
                [2085, 1201],
            ],
            "label": {"text": "River Wear", "x": 1645, "y": 1201, "angle": 0, "size": 11.2},
        },
        {
            "id": "river-tees",
            "name": "River Tees",
            "kind": "river",
            "width": 14,
            "radius": 38,
            "points": [
                [835, 1765],
                [1195, 1765],
                [1358, 1602],
                [2051, 1602],
                [2085, 1568],
                [2145, 1568],
            ],
            "label": {"text": "River Tees", "x": 1085, "y": 1765, "angle": 0, "size": 11.8},
        },
    ]

    # Simplified schematic county / combined-authority boundaries (updated for Ponteland, Gilsland, Team Valley, Penshaw, Stillington & Boulby)
    boundaries = [
        {
            "id": "cumbria-northumberland",
            "points": [
                [95, 910],
                [95, 1125],
                [135, 1165],
                [135, 1280],
            ],
            "radius": 36,
            "labels": [
                {"text": "CUMBRIA", "x": 48, "y": 1055, "angle": 0, "size": 11.0},
            ],
        },
        {
            "id": "northumberland-tyne-wear",
            "points": [
                [567, 1162],
                [567, 932],
                [130, 495],
                [130, 415],
                [160, 385],
                [960, 385],
                [980, 365],
                [2080, 365],
            ],
            "radius": 38,
            "labels": [
                {"text": "NORTHUMBERLAND", "x": 1245, "y": 120, "angle": 0, "size": 12.4},
                {"text": "TYNE AND WEAR", "x": 1390, "y": 615, "angle": 0, "size": 12.4},
            ],
        },
        {
            "id": "tyne-wear-county-durham",
            "points": [
                [567, 1162],
                [936, 1162],
                [976, 1122],
                [1175, 1122],
                [1295, 1242],
                [1295, 1290],
                [1312, 1307],
                [2085, 1307],
            ],
            "radius": 36,
            "labels": [
                {"text": "COUNTY DURHAM", "x": 450, "y": 1245, "angle": 0, "size": 12.2},
            ],
        },
        {
            "id": "county-durham-tees-valley",
            "points": [
                [565, 1632],
                [1166, 1632],
                [1320, 1478],
                [1320, 1400],
                [2085, 1400],
            ],
            "radius": 36,
            "labels": [
                {"text": "TEES VALLEY", "x": 2180, "y": 1820, "angle": 0, "size": 12.2},
            ],
        },
        {
            "id": "tees-valley-north-yorkshire",
            "points": [
                [120, 1915],
                [1185, 1915],
                [1237, 1967],
                [2675, 1967],
            ],
            "radius": 38,
            "labels": [
                {"text": "NORTH YORKSHIRE", "x": 1495, "y": 2030, "angle": 0, "size": 12.4},
            ],
        },
    ]

    notes = [
        "2050 Full Build-Out Vision: today's network stays in classic solid heavy-rail and hollow-double Metro strokes, while 2050 built-out heavy-rail & Metro additions carry a pastel-tinted core ('vision') and new street-running / hybrid Tram-Train corridors use TfL's three-rail triple line ('triple') in DLR turquoise (#00a4a7).",
        "Heavy-rail reopenings & infills: Leamside & Stillington (Jubilee slate #475569) links Pelaw, Follingsby, Washington, Penshaw, Fencehouses, Durham (Belmont), Shincliffe, and reopened Ferryhill (ECML interchange) with branches to Darlington and via West Cornforth, Sedgefield Parkway, and Stillington into Stockton, Thornaby, and Middlesbrough. East Cleveland extends TS brown from Saltburn through Brotton, Skinningrove, and Loftus to Boulby; Nunthorpe Parkway becomes the new Middlesbrough suburban turnback; Teesside Airport (+ airport badge), Teesside Park, Teesport Parkway (former British Steel Redcar), Gilsland, and Easington (+ Horden & Peterlee) are open; Billingham gains a piped eco-shuttle to Port Clarence & Seal Sands Nature Reserve.",
        "Metro, Tram-Train & Heritage: Metro Pink Line (#db2777) delivers the Washington Metro Loop (interchanging with Leamside at Penshaw over Victoria Viaduct) and the Cobalt & Silverlink North Tyneside Inner Loop; Metro Green extends west to Ponteland. Tram-Train (#00a4a7 triple-line) serves Newcastle's West End (St James – Westgate – Benwell – Scotswood) across to Metrocentre, Team Valley, Lamesley, and Gateshead, plus Teesside's Dockside chord (Thornaby – Teesside Park – Middlesbrough – street-running Middlehaven – Teesport Parkway). NYMR, Wensleydale (built out to Garsdale), and Weardale (built out to Eastgate) remain piped seasonal heritage railways.",
    ]

    lines_dict: dict[str, dict[str, str]] = {}
    for k, (name, color, style, note, note_color) in PALETTE.items():
        entry: dict[str, str] = {"name": name, "color": color}
        if style in ("double", "triple"):
            entry["style"] = style
        if note:
            entry["note"] = note
        if note_color:
            entry["noteColor"] = note_color
        lines_dict[k] = entry

    project = {
        "version": 1,
        "title": "Tyne-Wear-Tees 2050 Vision",
        "subtitle": "Full 2050 regional rail, Metro, Tram-Train & heritage network  ·  2000s Beck schematic edition",
        "limitedNote": "e.g. Sunday only, eco-shuttle or seasonal",
        "orientation": "landscape",
        "stations": nodes,
        "lines": lines_dict,
        "routes": routes,
        "links": links,
        "water": water,
        "boundaries": boundaries,
        "sources": SOURCES,
        "notes": notes,
    }
    return normalize_project(project)


if __name__ == "__main__":
    compiled = build_tyne_wear_tees_2050()
    write_json(ROOT / "web" / "tyne-wear-tees-2050.json", compiled)
    unpack(compiled, ROOT / "examples" / "tyne-wear-tees-2050")
    print(
        f"Built Tyne-Wear-Tees 2050 Vision example: {len(compiled['stations'])} nodes, "
        f"{len(compiled['routes'])} sections, synced examples/tyne-wear-tees-2050/."
    )
