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
    ["LNER East Coast Main Line & direct Middlesbrough–London service", "https://www.lner.co.uk/the-east-coast-experience/our-route/"],
    ["Grand Central Sunderland–London route (incl. Seaham calls)", "https://www.grandcentralrail.com/"],
    ["TransPennine Express Redcar / Saltburn – York – Manchester Airport", "https://www.tpexpress.co.uk/timetables"],
    ["Esk Valley Railway (Middlesbrough–Whitby & all 14 stations)", "https://www.eskvalleyrailway.co.uk/"],
    ["North Yorkshire Moors Railway (Pickering–Grosmont–Whitby)", "https://www.nymr.co.uk/"],
    ["Wensleydale Railway (Northallerton–Leeming Bar–Leyburn–Redmire & Upper Wensleydale proposal)", "https://wensleydale-railway.co.uk/"],
    ["Weardale Railway (Bishop Auckland West–Wolsingham–Stanhope & Eastgate extension)", "https://www.weardale-railway.org.uk/"],
    ["Washington Metro Loop, Leamside South & Teesside Park station proposals", "https://www.northeast-ca.gov.uk/"],
    ["Design touchstone: February 2000 London Underground pocket map", "https://foi.tfl.gov.uk/FOI-3352-2425/Pocket%20Tube%20Map%20-%20February%202000.pdf"],
]

# Tuple format: (display_name, hex_color, line_style, optional_legend_note, optional_note_color)
# Grouped so the 3 heritage railways sit together cleanly on one 3-column Key row with blue italic operating notes.
PALETTE: dict[str, tuple[str, str, str, str | None, str | None]] = {
    "EC": ("East Coast Main Line", "#c8102e", "solid", None, None),
    "TV": ("Tyne Valley", "#1d4ed8", "solid", None, None),
    "NL": ("Northumberland Line", "#e85d04", "solid", None, None),
    "GC": ("Grand Central · Sunderland – London", "#1f2937", "solid", None, None),
    "TS": ("Tees Valley & Bishop Line", "#9a4b12", "solid", None, None),
    "DC": ("Durham Coast, Tyne Valley & Esk Valley", "#7b2cbf", "solid", None, None),
    "NY": ("TransPennine Express · Redcar / Saltburn – York", "#0095d9", "solid", None, None),
    "MG": ("Metro · Green Line", "#009a44", "double", None, None),
    "MY": ("Metro · Yellow Line", "#e6a100", "double", None, None),
    "NYMR": ("North Yorkshire Moors Railway", "#4d7c0f", "solid", "Heritage: open Mar–Nov & winter specials", "#1d4ed8"),
    "WR": ("Wensleydale Railway", "#0f766e", "solid", "Heritage: open weekends & school holidays", "#1d4ed8"),
    "WD": ("Weardale Railway", "#881337", "solid", "Heritage: open seasonal & weekends", "#1d4ed8"),
    "WM": ("Washington Metro Loop (proposed)", "#db2777", "double", None, None),
    "LR": ("Leamside Line (proposed)", "#64748b", "solid", None, None),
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

    # 1. East Coast Main Line (ECML) — dead-straight vertical spine at x=1005 from York to Berwick
    #    - Chathill limited spur peels off cleanly NORTH of Alnmouth (+1005,68) with a true Beck rounded corner.
    #    - LNER 1x/day weekday direct Middlesbrough–Thornaby–York–London piped spur branches at Northallerton,
    #      gliding south of DC into Thornaby DC and terminating in Middlesbrough's dedicated 3rd O.
    section(
        "EC",
        "York and London@1005,2045|Northallerton@1005,1970|Darlington@1005,1625|"
        "Durham@1005,1320|Chester-le-Street@1005,1140|Newcastle@1005,875|"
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
        "~York and London|~Northallerton|~Yarm@1225,1750|+1316,1659|+1466,1659|"
        "Thornaby DC@1580,1659|+1695,1659|+1729,1693|Middlesbrough LNER@1775,1693",
        "limited",
    )

    # 2. Northumberland Line (peels 45° NE off ECML at Benton North Jct +1005,697)
    #    plus Phase 2 proposed extension (Woodhorn & Newbiggin-by-the-Sea)
    section(
        "NL",
        "Newcastle|Manors Rail|+1005,697|Northumberland Park Rail@1207,495|"
        "Seaton Delaval@1442,260|Newsham@1517,185|Blyth Bebside@1615,185|"
        "Bedlington@1710,185|Ashington@1805,185",
    )
    section(
        "NL",
        "Ashington|Woodhorn@1905,185|Newbiggin-by-the-Sea@2005,185",
        "proposal",
    )

    # 3. Tyne Valley Line (Carlisle - Hexham - Metrocentre - Newcastle Tyne)
    section(
        "TV",
        "Carlisle@25,1250|Wetheral@65,1210|Brampton@105,1170|Haltwhistle@145,1130|"
        "Bardon Mill@185,1090|Haydon Bridge@225,1050|Hexham@265,1010|Corbridge@320,1010|"
        "Riding Mill@375,1010|Stocksfield@430,1010|Prudhoe@485,1010|Wylam@540,1010|"
        "Blaydon@595,1010|Metrocentre@650,1010|~Dunston@705,1010|+750,1010|+825,935|"
        "Newcastle Tyne@945,935",
    )

    # 4. Durham Coast, Tyne Valley & Esk Valley Northern line:
    #    - Uniform Woodford semi-termini (solid -> O -> piped) at Hexham and Nunthorpe
    #    - Symmetric 90° X-crossing between Heworth and Pelaw; dead-straight vertical pass through Sunderland 3-O
    #    - Graceful Stockton south sweep across River Tees & TS+NY onto the south side of Thornaby & Middlesbrough
    section(
        "DC",
        "Carlisle|Wetheral|Brampton|Haltwhistle|Bardon Mill|Haydon Bridge|Hexham",
        "limited",
    )
    section(
        "DC",
        "Hexham|Corbridge|Riding Mill|Stocksfield|Prudhoe|Wylam|Blaydon|Metrocentre|Dunston|"
        "+750,1010|+825,935|Newcastle Tyne|+1055,935|+1117,997|Heworth Rail@1175,997|"
        "+1225,997|+1263,1035|Pelaw@1335,1035|~Fellgate@1485,1035|~Brockley Whins@1600,1035|"
        "~East Boldon@1715,1035|~Seaburn@1830,1035|+1945,1035|~Stadium of Light@1945,1095|"
        "~St Peter's@1945,1148|+1945,1198|Sunderland@1945,1258|+1945,1318|Seaham@1945,1344|"
        "Horden@1945,1372|Hartlepool@1945,1404|+1945,1436|+1907,1474|Seaton Carew@1882,1499|"
        "+1857,1524|Billingham@1675,1524|Stockton@1510,1524|+1466,1568|+1466,1659|"
        "Thornaby DC|+1695,1659|Middlesbrough DC@1775,1659|+1875,1659|"
        "James Cook@1875,1720|Marton@1875,1757|Gypsy Lane@1875,1794|Nunthorpe@1875,1831",
    )
    section(
        "DC",
        "Nunthorpe|Great Ayton@1875,1871|Battersby@1875,1911|+1875,1949|"
        "Kildale@1930,1949|Commondale@1985,1949|Castleton Moor@2040,1949|"
        "Danby@2095,1949|Lealholm@2150,1949|Glaisdale@2205,1949|"
        "Egton@2260,1949|Grosmont@2315,1949|Sleights@2400,1949|"
        "Ruswarp@2470,1949|Whitby@2535,1949",
        "limited",
    )

    # 5. Bishop Line & Tees Valley Line (unified TS brown):
    #    - Proposed Teesside Park station (hollow opening-soon tick) between Thornaby & Middlesbrough
    #    - Piped Sunday Hartlepool service starts tangent from ~Allens West -> +1290,1625 (true Beck rounded corner!)
    #      through Eaglescliffe North onto the north/NW lane of GC, terminating in dedicated Hartlepool TS O
    #    - Occasional express Middlesbrough–Darlington–Durham–Newcastle piped service continues straight north from Darlington
    section(
        "TS",
        "Bishop Auckland@695,1357|Shildon@745,1407|Newton Aycliffe@800,1462|"
        "Heighington@855,1517|North Road@910,1572|+963,1625|Darlington|"
        "Dinsdale@1085,1625|~Teesside Airport@1155,1625|Allens West@1225,1625|"
        "+1290,1625|Eaglescliffe@1350,1625|Thornaby@1580,1625|Teesside Park@1660,1625|"
        "Middlesbrough@1775,1625|South Bank@1875,1625|~British Steel Redcar@1965,1625|"
        "Redcar Central@2075,1625|Redcar East@2165,1625|Longbeck@2255,1625|"
        "Marske@2345,1625|Saltburn@2435,1625",
    )
    section(
        "TS",
        "~Allens West|+1290,1625|Eaglescliffe North@1320,1595|+1391,1524|+1451,1524|Stockton|"
        "Billingham|+1857,1524|Seaton Carew|+1907,1474|Hartlepool TS@1907,1404",
        "limited",
    )
    section(
        "TS",
        "Darlington|Durham|Chester-le-Street|Newcastle",
        "limited",
    )

    # 6. Grand Central (Sunderland GC 3rd O -> perpendicular 45° SE merge) & TransPennine Express
    section(
        "GC",
        "Sunderland GC@1915,1288|+1945,1318|Seaham|~Horden|Hartlepool|+1945,1436|+1907,1474|"
        "~Seaton Carew|+1857,1524|~Billingham|~Stockton|+1451,1524|Eaglescliffe|"
        "+1316,1659|~Yarm|Northallerton|York and London",
    )
    section(
        "NY",
        "Redcar Central|~British Steel Redcar|~South Bank|Middlesbrough|~Teesside Park|Thornaby|"
        "Eaglescliffe|+1316,1659|Yarm|Northallerton|York and London",
    )
    section(
        "NY",
        "Redcar Central|~Redcar East|~Longbeck|~Marske|Saltburn",
        "limited",
    )

    # 7. Heritage Railways (piped operational heritage + dashed proposed heritage extensions;
    #    regular heritage stations omit †, while published request-stop halts retain †):
    #    - North Yorkshire Moors Railway (Newtondale Halt† retains †)
    #    - Wensleydale Railway (Finghall Lane† retains †; proposed Redmire -> Aysgarth -> Hawes -> Garsdale)
    #    - Weardale Railway (Kingfisher Halt† retains †; Bishop Auckland <-> Bishop Auckland West footpath;
    #      proposed Stanhope -> Eastgate)
    section(
        "NYMR",
        "Pickering@2315,2089|Levisham@2315,2054|Newtondale Halt@2315,2019|"
        "Goathland@2315,1984|Grosmont|~Sleights|~Ruswarp|Whitby",
        "limited",
    )
    section(
        "WR",
        "Northallerton West@955,1920|+910,1965|Scruton@845,1965|Leeming Bar@760,1965|"
        "Bedale@675,1965|Finghall Lane@590,1965|Leyburn@505,1965|Redmire@420,1965",
        "limited",
    )
    section(
        "WR",
        "Redmire|Aysgarth@320,1965|Hawes@220,1965|Garsdale@120,1965",
        "proposal",
    )
    section(
        "WD",
        "Bishop Auckland West@650,1357|Witton-le-Wear@560,1357|Wolsingham@470,1357|"
        "Kingfisher Halt@380,1357|Frosterley@290,1357|Stanhope@200,1357",
        "limited",
    )
    section(
        "WD",
        "Stanhope|Eastgate@105,1357",
        "proposal",
    )

    # 8. Tyne & Wear Metro — Green Line (extended west Airport branch, spacious vertical central spine,
    #    Gateshead Stadium west of ECML, and dedicated Sunderland Metro O catching the Green Line!)
    section(
        "MG",
        "Newcastle Airport@165,445|Callerton Parkway@258,445|Bank Foot@351,445|"
        "Kingston Park@444,445|Fawdon@537,445|Wansbeck Road@630,445|"
        "+795,445|Regent Centre@840,490|South Gosforth@885,535|"
        "Ilford Road@885,579|West Jesmond@885,623|Jesmond@885,667|"
        "Haymarket@885,711|Monument@885,755|Central Station@885,875|"
        "Gateshead@885,985|+885,1035|Gateshead Stadium@945,1035|Felling@1085,1035|"
        "Heworth Metro@1175,1035|+1221,1035|+1263,1035|Pelaw|"
        "Fellgate|Brockley Whins|East Boldon|Seaburn|+1945,1035|"
        "Stadium of Light|St Peter's|+1945,1198|Sunderland Metro@1915,1228|"
        "Park Lane@1835,1228|University@1745,1228|Millfield@1655,1228|"
        "Pallion@1565,1228|South Hylton@1475,1228",
    )

    # 9. Tyne & Wear Metro — Yellow Line (spacious constant-radius coastal chamfers & vertical coast)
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

    # 10. Proposed Corridors (Nexus 2026 Metro-to-Washington & NECA Leamside South)
    section(
        "WM",
        "Pelaw Proposed@1298,1072|+1345,1072|Follingsby@1345,1106|Washington North@1345,1144|"
        "Washington South@1345,1182|+1345,1228|South Hylton",
        "proposal",
    )
    section(
        "LR",
        "Pelaw Proposed|+1345,1072|Follingsby|Washington North|Washington South|"
        "+1345,1228|Fencehouses@1278,1295|Durham Belmont@1198,1375|Ferryhill@1118,1455|"
        "+1048,1525|Darlington East@1048,1582",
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
        "Pelaw Yellow",
        "Pelaw Proposed",
        "Sunderland",
        "Sunderland Metro",
        "Sunderland GC",
        "South Hylton",
        "Hartlepool",
        "Hartlepool TS",
        "Stockton",
        "Eaglescliffe",
        "Eaglescliffe North",
        "Thornaby",
        "Thornaby DC",
        "Middlesbrough",
        "Middlesbrough DC",
        "Middlesbrough LNER",
        "Redcar Central",
        "Saltburn",
        "Darlington",
        "Darlington East",
        "Bishop Auckland",
        "Bishop Auckland West",
        "Stanhope",
        "Northallerton",
        "Northallerton West",
        "Redmire",
        "Nunthorpe",
        "Grosmont",
        "Whitby",
    ):
        update(name, kind="ring")

    # Temporarily closed / disused stations (red X + strikethrough) & Proposed opening-soon station (hollow tick)
    update("Teesside Airport", closed=True)
    update("British Steel Redcar", closed=True)
    update("Teesside Park", proposed=True)

    # Restricted / infrequent National Rail calls & published heritage request-stop halts (†)
    # Regular heritage stops omit †; request halts (Finghall Lane†, Kingfisher Halt†, Newtondale Halt†) retain †.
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

    # External off-map transport mode badges only
    update("Newcastle Airport", badges=["airport"])
    update("North Shields", badges=["ferry"])
    update("South Shields", badges=["ferry"])

    # Clean complex port names for fused white O-O / 3-O stadiums & walk complexes
    update("Newcastle Tyne", name="")
    update("Monument EW", name="")
    update("Manors Rail", name="Manors")
    update("Manors Metro", name="Manors (Metro)")
    update("Heworth Rail", name="")
    update("Heworth Metro", name="Heworth")
    update("Pelaw", name="")
    update("Pelaw Yellow", name="Pelaw")
    update("Pelaw Proposed", name="")
    update("Northumberland Park Rail", name="Northumberland Park")
    update("Northumberland Park Metro", name="")
    update("Sunderland", name="Sunderland")
    update("Sunderland Metro", name="")
    update("Sunderland GC", name="")
    update("Hartlepool", name="Hartlepool")
    update("Hartlepool TS", name="")
    update("Eaglescliffe", name="")
    update("Eaglescliffe North", name="Eaglescliffe")
    update("Thornaby", name="")
    update("Thornaby DC", name="Thornaby")
    update("Middlesbrough", name="Middlesbrough")
    update("Middlesbrough DC", name="")
    update("Middlesbrough LNER", name="")
    update("Darlington East", name="")
    update("Durham Belmont", name="Durham (Belmont)")

    # Curated label placements
    label_sides = {
        "York and London": "S",
        "Northallerton": "E",
        "Northallerton West": "NW",
        "Darlington": "SW",
        "Durham": "W",
        "Chester-le-Street": "W",
        "Newcastle": "E",
        "Central Station": "W",
        "Monument": "W",
        "St James": "W",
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
        "Dunston": "N",
        "Newcastle Airport": "W",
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
        "Gateshead": "W",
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
        "Horden": "E",
        "Hartlepool": "E",
        "Seaton Carew": "SE",
        "Billingham": "N",
        "Stockton": "N",
        "Thornaby DC": "S",
        "Teesside Park": "N",
        "Middlesbrough": "N",
        "South Bank": "N",
        "British Steel Redcar": "S",
        "Redcar Central": "S",
        "Redcar East": "N",
        "Longbeck": "N",
        "Marske": "N",
        "Saltburn": "E",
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
        "Redmire": "N",
        "Aysgarth": "S",
        "Hawes": "N",
        "Garsdale": "W",
        "Follingsby": "W",
        "Washington North": "W",
        "Washington South": "W",
        "Fencehouses": "NW",
        "Durham Belmont": "NW",
        "Ferryhill": "NW",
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
            ("Pelaw Yellow", "Pelaw", "internal"),
            ("Pelaw", "Pelaw Proposed", "internal"),
            ("Northumberland Park Rail", "Northumberland Park Metro", "internal"),
            ("Sunderland Metro", "Sunderland", "internal"),
            ("Sunderland", "Sunderland GC", "internal"),
            ("Hartlepool", "Hartlepool TS", "internal"),
            ("Eaglescliffe", "Eaglescliffe North", "internal"),
            ("Thornaby", "Thornaby DC", "internal"),
            ("Middlesbrough", "Middlesbrough DC", "internal"),
            ("Middlesbrough DC", "Middlesbrough LNER", "internal"),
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
                [2085, 1470],
                [2145, 1530],
                [2515, 1530],
                [2645, 1660],
                [2645, 2055],
            ],
            "labels": [
                {"text": "North Sea", "x": 2120, "y": 175, "angle": 90, "size": 13.0},
                {"text": "Durham Coast", "x": 2085, "y": 1300, "angle": 90, "size": 12.5},
                {"text": "Tees Bay", "x": 2305, "y": 1530, "angle": 0, "size": 12.0},
                {"text": "North Sea", "x": 2645, "y": 1820, "angle": 90, "size": 13.0},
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
            "label": {"text": "River Tyne", "x": 450, "y": 940, "angle": 0, "size": 12.0},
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
                [1225, 1195],
                [2085, 1195],
            ],
            "label": {"text": "River Wear", "x": 1645, "y": 1195, "angle": 0, "size": 11.2},
        },
        {
            "id": "river-tees",
            "name": "River Tees",
            "kind": "river",
            "width": 14,
            "radius": 38,
            "points": [
                [835, 1695],
                [1285, 1695],
                [1416, 1564],
                [2051, 1564],
                [2085, 1530],
                [2145, 1530],
            ],
            "label": {"text": "River Tees", "x": 1075, "y": 1695, "angle": 0, "size": 11.8},
        },
    ]

    # Simplified schematic county / combined-authority boundaries
    boundaries = [
        {
            "id": "cumbria-northumberland",
            "points": [
                [115, 910],
                [115, 1100],
                [168, 1153],
                [168, 1275],
            ],
            "radius": 36,
            "labels": [
                {"text": "CUMBRIA", "x": 58, "y": 1055, "angle": 0, "size": 11.0},
            ],
        },
        {
            "id": "northumberland-tyne-wear",
            "points": [
                [565, 1105],
                [565, 910],
                [115, 460],
                [115, 415],
                [145, 385],
                [960, 385],
                [980, 365],
                [2080, 365],
            ],
            "radius": 38,
            "labels": [
                {"text": "NORTHUMBERLAND", "x": 1245, "y": 120, "angle": 0, "size": 12.4},
                {"text": "TYNE AND WEAR", "x": 1575, "y": 595, "angle": 0, "size": 12.4},
            ],
        },
        {
            "id": "tyne-wear-county-durham",
            "points": [
                [565, 1105],
                [1135, 1105],
                [1280, 1250],
                [1280, 1280],
                [1315, 1315],
                [2085, 1315],
            ],
            "radius": 36,
            "labels": [
                {"text": "COUNTY DURHAM", "x": 460, "y": 1205, "angle": 0, "size": 12.2},
            ],
        },
        {
            "id": "county-durham-tees-valley",
            "points": [
                [565, 1495],
                [1055, 1495],
                [1080, 1520],
                [1182, 1520],
                [1314, 1388],
                [2085, 1388],
            ],
            "radius": 36,
            "labels": [
                {"text": "TEES VALLEY", "x": 2155, "y": 1745, "angle": 0, "size": 12.2},
            ],
        },
        {
            "id": "tees-valley-north-yorkshire",
            "points": [
                [120, 1810],
                [1185, 1810],
                [1225, 1850],
                [2645, 1850],
            ],
            "radius": 38,
            "labels": [
                {"text": "NORTH YORKSHIRE", "x": 1495, "y": 1925, "angle": 0, "size": 12.4},
            ],
        },
    ]

    notes = [
        "Scope: Tyne-Wear-Tees regional rail, Tyne & Wear Metro, LNER (incl. weekday Middlesbrough–London direct), Grand Central (incl. Seaham), TransPennine Express, Northern (incl. express Middlesbrough–Darlington–Durham–Newcastle & Sunday Tees Valley Hartlepool), and connecting heritage railways (NYMR, Wensleydale, and Weardale + proposed extensions).",
        "Line styles, ticks & junctions: solid strokes show heavy rail; double parallel lines show Tyne & Wear Metro; piped strokes show limited/heritage services; dashed strokes show proposed corridors. Rounded tangent junctions branch cleanly at Alnmouth (+1005,70) and west of Eaglescliffe (+1290,1625); Teesside Park uses the classic Tube hollow proposed-station tick; Teesside Airport and British Steel Redcar carry the closed red ×.",
        "Interchanges: centered O-rings ensure terminating lines (Tyne Valley, Northumberland Line, Middlesbrough LNER, Hartlepool Sunday TS) end strictly inside their O symbols. 3-O complexes at Newcastle/Central Station, Pelaw, Sunderland (catching Green, DC & GC), and Middlesbrough (TS+NY, DC, and LNER London terminus); 2-O complexes at Monument, Heworth, Hartlepool, Eaglescliffe, Thornaby, and Darlington.",
        "Heritage railways & daggers: NYMR, Wensleydale Railway, and Weardale Railway carry blue italic seasonal operating notes in the Key; regular heritage stations omit † while published request-stop halts (Newtondale Halt†, Finghall Lane†, Kingfisher Halt†) retain †.",
    ]

    lines_dict: dict[str, dict[str, str]] = {}
    for k, (name, color, style, note, note_color) in PALETTE.items():
        entry: dict[str, str] = {"name": name, "color": color}
        if style == "double":
            entry["style"] = "double"
        if note:
            entry["note"] = note
        if note_color:
            entry["noteColor"] = note_color
        lines_dict[k] = entry

    project = {
        "version": 1,
        "title": "Tyne-Wear-Tees Rail",
        "subtitle": "Regional rail, Tyne & Wear Metro & heritage connections  ·  Beck schematic edition",
        "limitedNote": "e.g. Sunday only, weekday direct or seasonal",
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
    compiled = build_tyne_wear_tees()
    write_json(ROOT / "web" / "tyne-wear-tees.json", compiled)
    unpack(compiled, ROOT / "examples" / "tyne-wear-tees")
    print(
        f"Built Tyne-Wear-Tees example: {len(compiled['stations'])} nodes, "
        f"{len(compiled['routes'])} sections, synced examples/tyne-wear-tees/."
    )
