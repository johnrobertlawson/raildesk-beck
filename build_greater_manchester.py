#!/usr/bin/env python3
"""Compile the curated Greater Manchester regional schematic into web/greater-manchester.json and examples/greater-manchester/.

Covers Bee Network / National Rail commuter & regional corridors across Greater Manchester and its
immediate travel-to-work boundary, all 99 operational Manchester Metrolink tram stops across all
city-centre crossings and radial lines, Saturday parliamentary services, and flagship proposed
Bee Network extensions.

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
    ["Transport for Greater Manchester — Bee Network Rail & Metrolink maps", "https://tfgm.com/public-transport/maps"],
    ["Manchester Metrolink network & 99 tram stops guide", "https://tfgm.com/tram"],
    ["Greater Manchester Railzone stations & Bee Network Rail integration", "https://tfgm.com/tickets-and-passes/railzone"],
    ["Northern Trains North West regional timetables", "https://www.northernrailway.co.uk/travel/timetables"],
    ["TransPennine Express North & Scottish corridor routes", "https://www.tpexpress.co.uk/travel-updates/timetables"],
    ["Golborne new railway station & Stockport / Heywood Bee Network pipeline", "https://tfgm.com/projects"],
    ["Design touchstone: February 2000 London Underground pocket map", "https://foi.tfl.gov.uk/FOI-3352-2425/Pocket%20Tube%20Map%20-%20February%202000.pdf"],
]

# 21 line families (exact 7 x 3 matrix in the boxed 2000s Tube Key Cartouche)
PALETTE = {
    "TP": ("TransPennine · Huddersfield", "#0f4c81"),
    "CV": ("Calder Valley · Rochdale", "#8b3a62"),
    "BL": ("Bolton, Preston & Blackburn", "#1665ab"),
    "AT": ("Atherton, Wigan & Southport", "#2c7873"),
    "CM": ("Chat Moss · Liverpool & Wigan", "#c8102e"),
    "CL": ("Warrington & Cheshire Lines", "#6b4c9a"),
    "AP": ("Manchester Airport & Styal", "#05869c"),
    "WC": ("Stockport, Macclesfield & Crewe", "#334155"),
    "MC": ("Mid-Cheshire · Knutsford", "#587a20"),
    "BX": ("Buxton & Peak District", "#994409"),
    "HV": ("Hope Valley, Marple & Rose Hill", "#c26a1b"),
    "GL": ("Glossop & Hadfield", "#4260a3"),
    "PA": ("Stockport – Stalybridge (Sat)", "#71634d"),
    "MB": ("Metrolink · Altrincham – Bury", "#008751"),
    "MA": ("Metrolink · Ashton – Bury", "#0093c9"),
    "MR": ("Metrolink · Rochdale – Didsbury", "#d81b60"),
    "MN": ("Metrolink · Victoria – Airport", "#283593"),
    "MY": ("Metrolink · Eccles & MediaCity", "#e6a100"),
    "MT": ("Metrolink · Trafford Park", "#d9381e"),
    "MS": ("Stockport Metrolink (proposed)", "#7b5aa6"),
    "TT": ("Heywood Tram-Train (proposed)", "#b85d19"),
}


def slug_id(name: str) -> str:
    norm = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", norm).strip("-")


def build_greater_manchester() -> dict[str, Any]:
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
    # A. HEAVY RAIL — CENTRAL SPINE, ORDSALL CHORD & TRANSPENNINE NORTH
    # =========================================================================
    # Castlefield Corridor -> Ordsall Chord -> Manchester Victoria -> Stalybridge -> Huddersfield
    section(
        "TP",
        "Manchester Piccadilly@1605,1170|Manchester Oxford Road@1445,1170|Deansgate@1275,1170|"
        "+1205,1170|+1145,1110|+1145,890|Salford Central@1145,780|+1340,780|"
        "Manchester Victoria@1400,720|Ashton-under-Lyne@2155,720|Stalybridge@2420,720|"
        "Mossley@2525,615|Greenfield@2620,520|Marsden, Huddersfield & Leeds@2760,380",
    )
    # Piccadilly -> Guide Bridge -> Stalybridge TransPennine / Northern chord (sweeps SE of Ashton Metrolink)
    section(
        "TP",
        "Manchester Piccadilly|+1650,1170|+1695,1170|~Ardwick@1755,1110|~Ashburys@1810,1110|"
        "~Gorton@1905,1015|~Fairfield@1995,1015|Guide Bridge@2095,1015|"
        "+2325,785|+2355,785|Stalybridge",
    )

    # =========================================================================
    # B. CALDER VALLEY LINE (INCLUDING TODMORDEN CURVE WYE)
    # =========================================================================
    section(
        "CV",
        "Manchester Victoria|+1475,720|Moston@1565,630|Mills Hill@1630,565|"
        "Castleton@1705,490|Rochdale@1795,400|+1795,335|Smithy Bridge@1865,265|"
        "Littleborough@1935,195|Walsden@2010,195|Todmorden@2085,195|"
        "+2185,195|Hebden Bridge, Halifax & Leeds@2355,195",
    )
    # Todmorden Curve (west-to-north service to Burnley & Blackburn + piped east diversionary wye chord)
    section(
        "CV",
        "Walsden|Todmorden|+2135,145|Burnley Manchester Road@2135,85",
    )
    section(
        "CV",
        "Burnley Manchester Road|+2135,145|+2185,195|Hebden Bridge, Halifax & Leeds",
        "limited",
    )

    # =========================================================================
    # C. BOLTON, CHORLEY/PRESTON, RIBBLE VALLEY & WIGAN CORRIDORS
    # =========================================================================
    # Windsor Link (Piccadilly -> Oxford Rd -> Deansgate -> Salford Crescent) & Victoria -> Salford Crescent
    section(
        "BL",
        "Manchester Piccadilly|Manchester Oxford Road|Deansgate|+1205,1170|+1145,1110|"
        "+1145,890|+1035,780|Salford Crescent@975,780",
    )
    section(
        "BL",
        "Manchester Victoria|+1340,780|Salford Central|+1035,780|Salford Crescent|"
        "Clifton@920,725|Kearsley@870,675|Farnworth@820,625|Moses Gate@770,575|Bolton@715,520",
    )
    # North from Bolton: Ribble Valley Line (Darwen & Blackburn)
    section(
        "BL",
        "Bolton|+715,435|Hall i' th' Wood@715,360|Bromley Cross@715,285|"
        "Entwistle@715,210|Darwen & Blackburn@715,125",
    )
    # North-West from Bolton: Chorley, Preston & Blackpool
    section(
        "BL",
        "Bolton|Lostock@650,455|Horwich Parkway@590,395|Blackrod@530,335|"
        "Chorley, Preston & Blackpool@455,260",
    )
    # West from Bolton: Westhoughton & Hindley into Wigan North Western
    section(
        "BL",
        "Bolton|+665,520|Westhoughton@615,520|Hindley@555,520|+515,520|+455,580|Wigan North Western@290,580",
    )

    # =========================================================================
    # D. ATHERTON LINE, WIGAN WALLGATE, SOUTHPORT & KIRKBY
    # =========================================================================
    section(
        "AT",
        "Manchester Victoria|+1340,780|Salford Central|+1035,780|Salford Crescent|"
        "+925,780|Swinton@865,720|Moorside@810,665|+775,630|Walkden@725,630|"
        "Atherton@675,630|Hag Fold@625,630|Daisy Hill@575,630|+555,610|Hindley|"
        "+515,520|Ince@480,520|Wigan Wallgate@430,520",
    )
    section(
        "AT",
        "Wigan Wallgate|Gathurst@430,455|Appley Bridge@430,395|Parbold & Southport@430,330",
    )
    section(
        "AT",
        "Wigan Wallgate|Pemberton@240,520|Orrell@185,520|Upholland & Kirkby@120,520",
    )

    # =========================================================================
    # E. CHAT MOSS LINE, LIVERPOOL, ST HELENS/BRYN & PROPOSED GOLBORNE
    # =========================================================================
    section(
        "CM",
        "Manchester Piccadilly|Manchester Oxford Road|Deansgate|+1205,1170|+1145,1110|"
        "+1145,890|+1090,835|Eccles@550,835|Patricroft@475,835|+360,835|"
        "Newton-le-Willows@290,835|Earlestown, Liverpool & Chester@155,835",
    )
    section(
        "CM",
        "Manchester Victoria|+1340,780|Salford Central|+1090,835|"
        "~Eccles|~Patricroft|+360,835|Newton-le-Willows|Earlestown, Liverpool & Chester",
    )
    # Liverpool via St Helens & Bryn into Wigan North Western + WCML north continuation
    section(
        "CM",
        "St Helens & Liverpool@150,720|Bryn@220,650|Wigan North Western|"
        "+290,440|Preston, Lancaster & Scotland@225,375",
    )
    # Golborne new station corridor (under construction, linking Wigan NW - Golborne - Chat Moss - Victoria)
    section(
        "CM",
        "Wigan North Western|Golborne@290,765|+360,835|Patricroft",
        "proposal",
    )

    # =========================================================================
    # F. CHESHIRE LINES — URMSTON, IRLAM & WARRINGTON CENTRAL
    # =========================================================================
    section(
        "CL",
        "Manchester Piccadilly|Manchester Oxford Road|Deansgate|+1205,1170|"
        "Trafford Park@920,1170|Humphrey Park@855,1170|Urmston@790,1170|"
        "Chassen Road@725,1170|Flixton@660,1170|Irlam@595,1170|Glazebrook@520,1170|"
        "Birchwood@445,1170|Padgate@365,1170|Warrington Central & Liverpool@220,1170",
    )

    # =========================================================================
    # G. MANCHESTER AIRPORT, STYAL, STOCKPORT, WCML & MID-CHESHIRE
    # =========================================================================
    # Styal & Manchester Airport Line (peels off at +1650,1170 well east of Piccadilly label)
    section(
        "AP",
        "Manchester Piccadilly|+1650,1170|+1650,1215|Mauldeth Road@1545,1320|"
        "Burnage@1475,1390|+1410,1455|East Didsbury@1410,1495|Gatley@1410,1570|"
        "Heald Green@1410,1650|Manchester Airport@1410,1740|"
        "Styal@1470,1800|Wilmslow@1555,1800|Alderley Edge@1495,1860|"
        "Holmes Chapel, Crewe & London@1395,1860",
    )

    # Stockport, Macclesfield & Crewe (WCML)
    section(
        "WC",
        "Manchester Piccadilly|+1650,1170|+1695,1170|Levenshulme@1695,1295|"
        "Heaton Chapel@1695,1370|Stockport@1695,1445|Cheadle Hulme@1695,1625|"
        "Bramhall@1695,1685|Poynton@1695,1745|Adlington (Cheshire)@1695,1805|"
        "Prestbury@1755,1865|Macclesfield, Stoke & London@1880,1865",
    )
    section(
        "WC",
        "Cheadle Hulme|Handforth@1625,1695|+1555,1765|Wilmslow|Alderley Edge|Holmes Chapel, Crewe & London",
    )

    # Mid-Cheshire Line (Stockport -> Navigation Road -> Altrincham -> Knutsford -> Chester)
    section(
        "MC",
        "Manchester Piccadilly|+1650,1170|+1695,1170|~Levenshulme|~Heaton Chapel|Stockport|"
        "+1525,1615|Navigation Road@685,1615|Altrincham@685,1685|"
        "Hale@630,1740|Ashley@565,1740|Mobberley@500,1740|Knutsford@435,1740|"
        "Plumley@370,1740|Northwich & Chester@250,1740",
    )

    # =========================================================================
    # H. BUXTON, HOPE VALLEY, MARPLE, GLOSSOP/HADFIELD & PARLIAMENTARY
    # =========================================================================
    # Buxton & Peak District Line
    section(
        "BX",
        "Manchester Piccadilly|+1650,1170|+1695,1170|Levenshulme|Heaton Chapel|Stockport|"
        "Davenport@1765,1445|Woodsmoor@1835,1445|Hazel Grove@1905,1445|"
        "Middlewood@1980,1445|Disley@2060,1445|New Mills Newtown@2140,1445|"
        "+2140,1505|Furness Vale@2140,1565|Whaley Bridge@2140,1625|"
        "Chapel-en-le-Frith@2140,1685|Dove Holes@2140,1745|Buxton@2140,1810",
    )

    # Hope Valley, Marple & Rose Hill
    section(
        "HV",
        "Manchester Piccadilly|+1650,1170|+1695,1170|Ardwick|Ashburys|"
        "Belle Vue@1850,1150|Ryder Brow@1890,1190|Reddish North@1930,1230|"
        "Brinnington@1985,1230|Bredbury@2040,1230|Romiley@2095,1230|"
        "Marple@2140,1275|Strines@2140,1325|New Mills Central@2140,1380|"
        "Chinley, Edale & Sheffield@2765,1380",
    )
    section(
        "HV",
        "Ashburys|Gorton|Fairfield|Guide Bridge|"
        "Hyde North@2095,1070|Hyde Central@2095,1125|Woodley@2095,1180|Romiley|"
        "Rose Hill Marple@2195,1230",
    )
    # Hazel Grove Chord (express Stockport -> Hazel Grove -> Hope Valley to Sheffield)
    section(
        "HV",
        "Stockport|~Davenport|~Woodsmoor|Hazel Grove|+1970,1380|New Mills Central|Chinley, Edale & Sheffield",
        "limited",
    )

    # Glossop & Hadfield (including Dinting-Glossop-Hadfield Triangle Wye)
    section(
        "GL",
        "Manchester Piccadilly|+1650,1170|+1695,1170|~Ardwick|Ashburys|Gorton|Fairfield|Guide Bridge|"
        "Flowery Field@2180,1015|Newton for Hyde@2265,1015|Godley@2350,1015|"
        "Broadbottom@2435,1015|Dinting@2525,1015|Glossop@2605,935",
    )
    section("GL", "Glossop|Hadfield@2685,1015")
    section("GL", "Dinting|Hadfield", "limited")

    # Saturday Parliamentary "Ghost Train": Stockport -> Reddish South -> Denton -> Guide Bridge -> Stalybridge
    section(
        "PA",
        "Stockport|+1755,1385|Reddish South@1820,1320|Denton@2035,1105|"
        "+2035,1075|Guide Bridge|+2325,785|+2355,785|Stalybridge",
        "limited",
    )

    # =========================================================================
    # I. MANCHESTER METROLINK — ALL 99 OPERATIONAL TRAM STOPS
    # =========================================================================
    # 1. Green Line (MB): Bury <-> Market Street <-> St Peter's Sq <-> Cornbrook <-> Altrincham
    section(
        "MB",
        "Bury@1225,175|Radcliffe@1225,240|Whitefield@1225,300|Prestwich@1225,360|"
        "Besses o' th' Barn@1225,420|Heaton Park@1225,480|Bowker Vale@1225,540|"
        "Crumpsall@1225,600|Abraham Moss@1280,655|Queens Road@1335,710|"
        "Victoria Metrolink@1400,775|Shudehill@1460,835|Market Street@1460,945|"
        "Piccadilly Gardens@1525,1010|+1460,1075|St Peter's Square@1420,1075|"
        "Deansgate-Castlefield@1275,1075|Cornbrook@1085,1075|"
        "Trafford Bar@995,1165|Old Trafford@935,1225|Stretford@880,1280|"
        "Dane Road@825,1335|Sale@775,1385|Brooklands@730,1430|"
        "Timperley@685,1475|+685,1555|Navigation Road|Altrincham",
    )

    # 2. Blue Line (MA): Bury <-> Market Street <-> Piccadilly <-> Etihad Campus <-> Ashton-under-Lyne
    section(
        "MA",
        "Bury|Radcliffe|Whitefield|Prestwich|Besses o' th' Barn|Heaton Park|Bowker Vale|"
        "Crumpsall|Abraham Moss|Queens Road|Victoria Metrolink|Shudehill|Market Street|"
        "Piccadilly Gardens|+1540,1010|Piccadilly Metrolink@1605,1075|"
        "New Islington@1660,1020|Holt Town@1715,965|Etihad Campus@1775,905|"
        "Velopark@1828,905|Clayton Hall@1881,905|Edge Lane@1934,905|"
        "Cemetery Road@1987,905|Droylsden@2040,905|Audenshaw@2095,905|"
        "Ashton Moss@2125,875|Ashton West@2125,810|Ashton-under-Lyne Metrolink@2155,780",
    )

    # 3. Pink Line (MR): Rochdale Town Centre <-> Oldham <-> Exchange Sq (2CC) <-> East Didsbury
    section(
        "MR",
        "Rochdale Town Centre@1890,345|Rochdale Railway Station@1835,400|"
        "Newbold@1900,400|Kingsway Business Park@1965,400|Milnrow@2030,400|Newhey@2095,400|"
        "Shaw & Crompton@2155,460|Derker@2210,515|Oldham Mumps@2210,575|"
        "Oldham Central@2130,575|Oldham King Street@2055,575|Westwood@1985,575|"
        "Freehold@1915,575|South Chadderton@1845,575|Hollinwood@1775,575|"
        "Failsworth@1705,575|Newton Heath & Moston@1650,630|Central Park@1595,685|"
        "Monsall@1540,740|+1505,775|Victoria Metrolink|"
        "Exchange Square@1365,810|+1365,1020|St Peter's Square|Deansgate-Castlefield|Cornbrook|"
        "Trafford Bar|Firswood@1060,1230|Chorlton@1120,1290|St Werburgh's Road@1175,1345|"
        "Withington@1235,1345|Burton Road@1290,1400|West Didsbury@1290,1445|"
        "Didsbury Village@1345,1500|East Didsbury Metrolink@1345,1550",
    )

    # 4. Navy Line (MN): Victoria <-> Market Street <-> St Peter's Sq <-> Wythenshawe <-> Manchester Airport
    section(
        "MN",
        "Victoria Metrolink|Shudehill|Market Street|Piccadilly Gardens|+1460,1075|"
        "St Peter's Square|Deansgate-Castlefield|Cornbrook|Trafford Bar|"
        "Firswood|Chorlton|St Werburgh's Road|"
        "Barlow Moor Road@1120,1400|Sale Water Park@1065,1455|Northern Moor@1005,1515|"
        "Wythenshawe Park@960,1560|Moor Road@920,1600|+920,1615|Baguley@920,1655|"
        "Roundthorn@920,1705|Martinscroft@920,1755|Benchill@975,1810|"
        "Crossacres@1035,1810|Wythenshawe Town Centre@1100,1810|Robinswood Road@1165,1810|"
        "Peel Hall@1225,1810|Shadowmoss@1285,1810|+1320,1810|Manchester Airport Metrolink@1360,1770",
    )

    # 5. Yellow Line (MY): Piccadilly <-> St Peter's Sq <-> Pomona <-> MediaCityUK <-> Eccles
    section(
        "MY",
        "Piccadilly Metrolink|+1540,1010|Piccadilly Gardens|+1460,1075|St Peter's Square|"
        "Deansgate-Castlefield|Cornbrook|Pomona@1025,1015|Exchange Quay@965,955|"
        "Salford Quays@910,955|Anchorage@855,955|Harbour City@800,955|"
        "MediaCityUK@750,905|Broadway@700,955|Langworthy@650,955|"
        "Weaste@600,955|Ladywell@550,955|Eccles Metrolink@550,895",
    )
    # Direct late-evening Eccles bypass chord at Harbour City -> Broadway
    section("MY", "Harbour City|Broadway", "limited")

    # 6. Red Line (MT): Crumpsall <-> Victoria <-> Exchange Sq (2CC) <-> Pomona <-> The Trafford Centre
    section(
        "MT",
        "Crumpsall|Abraham Moss|Queens Road|Victoria Metrolink|"
        "Exchange Square|+1365,1020|St Peter's Square|Deansgate-Castlefield|Cornbrook|Pomona|"
        "Wharfside@975,1065|Imperial War Museum@905,1065|Village@835,1065|"
        "Parkway@765,1065|Barton Dock Road@695,1065|The Trafford Centre@615,1065",
    )

    # =========================================================================
    # J. PROPOSED BEE NETWORK EXTENSIONS (STOCKPORT METROLINK & HEYWOOD TRAM-TRAIN)
    # =========================================================================
    section(
        "MS",
        "East Didsbury Metrolink|+1410,1550|Heaton Mersey@1505,1550|Cheadle@1590,1550|Stockport",
        "proposal",
    )
    section(
        "TT",
        "Bury|Heywood@1540,490|Castleton|Rochdale",
        "proposal",
    )

    def update(key: str, **kwargs: Any) -> None:
        nodes[slug_id(key)].update(**kwargs)

    # Continuation arrows at regional diagram boundaries
    for name in (
        "Marsden, Huddersfield & Leeds",
        "Hebden Bridge, Halifax & Leeds",
        "Burnley Manchester Road",
        "Darwen & Blackburn",
        "Chorley, Preston & Blackpool",
        "Parbold & Southport",
        "Upholland & Kirkby",
        "Preston, Lancaster & Scotland",
        "St Helens & Liverpool",
        "Earlestown, Liverpool & Chester",
        "Warrington Central & Liverpool",
        "Northwich & Chester",
        "Holmes Chapel, Crewe & London",
        "Macclesfield, Stoke & London",
        "Chinley, Edale & Sheffield",
    ):
        update(name, kind="arrow")

    # Interchange & junction rings
    for name in (
        "Manchester Piccadilly",
        "Piccadilly Metrolink",
        "Manchester Oxford Road",
        "Deansgate",
        "Deansgate-Castlefield",
        "Manchester Victoria",
        "Victoria Metrolink",
        "Salford Central",
        "Salford Crescent",
        "St Peter's Square",
        "Piccadilly Gardens",
        "Cornbrook",
        "Pomona",
        "Harbour City",
        "MediaCityUK",
        "Trafford Bar",
        "St Werburgh's Road",
        "Crumpsall",
        "Bury",
        "Bolton",
        "Hindley",
        "Wigan Wallgate",
        "Wigan North Western",
        "Newton-le-Willows",
        "Eccles",
        "Eccles Metrolink",
        "Castleton",
        "Rochdale",
        "Rochdale Railway Station",
        "Todmorden",
        "Ashton-under-Lyne",
        "Ashton-under-Lyne Metrolink",
        "Stalybridge",
        "Etihad Campus",
        "Ashburys",
        "Guide Bridge",
        "Dinting",
        "Glossop",
        "Hadfield",
        "Romiley",
        "New Mills Central",
        "New Mills Newtown",
        "Stockport",
        "Hazel Grove",
        "Cheadle Hulme",
        "East Didsbury",
        "East Didsbury Metrolink",
        "Manchester Airport",
        "Manchester Airport Metrolink",
        "Wilmslow",
        "Navigation Road",
        "Altrincham",
    ):
        update(name, kind="ring")

    # Restricted / infrequent / parliamentary calls (†)
    for name in (
        "Ardwick",
        "Clifton",
        "Entwistle",
        "Reddish South",
        "Denton",
        "Dove Holes",
    ):
        update(name, limited=True)

    # Transport mode badges
    update("Manchester Airport", badges=["airport", "rail"])
    update("Manchester Piccadilly", badges=["rail", "subway"])
    update("Manchester Victoria", badges=["rail", "subway"])
    update("Altrincham", badges=["rail", "subway"])
    update("Stockport", badges=["rail"])
    update("Bolton", badges=["rail"])
    update("Wigan North Western", badges=["rail"])
    update("Rochdale", badges=["rail"])
    update("Stalybridge", badges=["rail"])

    # Clean complex port names for fused internal O-O stadiums & named out-of-station walks
    update("Piccadilly Metrolink", name="")
    update("Victoria Metrolink", name="")
    update("Rochdale Railway Station", name="")
    update("Manchester Airport Metrolink", name="")
    update("Ashton-under-Lyne Metrolink", name="Ashton-under-Lyne (Metrolink)")
    update("Eccles Metrolink", name="Eccles (Metrolink)")
    update("East Didsbury Metrolink", name="East Didsbury (Metrolink)")

    # Curated label placements
    label_sides = {
        # Central Zone 1
        "Manchester Piccadilly": "SW",
        "Manchester Oxford Road": "S",
        "Deansgate": "S",
        "Deansgate-Castlefield": "N",
        "Manchester Victoria": "N",
        "Salford Central": "N",
        "Salford Crescent": "N",
        "Exchange Square": "W",
        "Shudehill": "E",
        "Market Street": "E",
        "Piccadilly Gardens": "NE",
        "St Peter's Square": "S",
        "Cornbrook": "W",
        # Bury Metrolink & Tram-Train
        "Queens Road": "SW",
        "Abraham Moss": "SW",
        "Crumpsall": "W",
        "Bowker Vale": "W",
        "Heaton Park": "W",
        "Besses o' th' Barn": "W",
        "Prestwich": "W",
        "Whitefield": "W",
        "Radcliffe": "W",
        "Bury": "N",
        "Heywood": "NE",
        # Calder Valley
        "Moston": "NW",
        "Mills Hill": "NW",
        "Castleton": "NW",
        "Rochdale": "NW",
        "Smithy Bridge": "NW",
        "Littleborough": "N",
        "Walsden": "S",
        "Todmorden": "S",
        "Burnley Manchester Road": "N",
        "Hebden Bridge, Halifax & Leeds": "E",
        # Oldham & Rochdale Metrolink
        "Monsall": "SE",
        "Central Park": "SE",
        "Newton Heath & Moston": "SE",
        "Failsworth": "N",
        "Hollinwood": "S",
        "South Chadderton": "N",
        "Freehold": "S",
        "Westwood": "N",
        "Oldham King Street": "S",
        "Oldham Central": "N",
        "Oldham Mumps": "E",
        "Derker": "E",
        "Shaw & Crompton": "NE",
        "Newhey": "N",
        "Milnrow": "S",
        "Kingsway Business Park": "N",
        "Newbold": "S",
        "Rochdale Town Centre": "NE",
        # Bolton, Chorley & Blackburn
        "Clifton": "NE",
        "Kearsley": "NE",
        "Farnworth": "NE",
        "Moses Gate": "NE",
        "Bolton": "NE",
        "Hall i' th' Wood": "E",
        "Bromley Cross": "E",
        "Entwistle": "E",
        "Darwen & Blackburn": "N",
        "Lostock": "SW",
        "Horwich Parkway": "SW",
        "Blackrod": "SW",
        "Chorley, Preston & Blackpool": "NW",
        "Westhoughton": "S",
        "Hindley": "N",
        # Atherton & Wigan
        "Swinton": "SW",
        "Moorside": "SW",
        "Walkden": "S",
        "Atherton": "N",
        "Hag Fold": "S",
        "Daisy Hill": "S",
        "Ince": "N",
        "Wigan Wallgate": "NW",
        "Gathurst": "E",
        "Appley Bridge": "E",
        "Parbold & Southport": "NW",
        "Pemberton": "S",
        "Orrell": "N",
        "Upholland & Kirkby": "W",
        "Wigan North Western": "SE",
        "Preston, Lancaster & Scotland": "NW",
        "Bryn": "NW",
        "St Helens & Liverpool": "W",
        "Golborne": "W",
        # Chat Moss, Eccles & Trafford Park
        "Eccles": "N",
        "Patricroft": "N",
        "Newton-le-Willows": "S",
        "Earlestown, Liverpool & Chester": "W",
        "Pomona": "NE",
        "Exchange Quay": "N",
        "Salford Quays": "S",
        "Anchorage": "N",
        "Harbour City": "S",
        "MediaCityUK": "N",
        "Broadway": "S",
        "Langworthy": "N",
        "Weaste": "S",
        "Ladywell": "S",
        "Eccles Metrolink": "W",
        "Wharfside": "S",
        "Imperial War Museum": "N",
        "Village": "S",
        "Parkway": "N",
        "Barton Dock Road": "S",
        "The Trafford Centre": "W",
        # Cheshire Lines
        "Trafford Park": "N",
        "Humphrey Park": "S",
        "Urmston": "N",
        "Chassen Road": "S",
        "Flixton": "N",
        "Irlam": "S",
        "Glazebrook": "N",
        "Birchwood": "S",
        "Padgate": "N",
        "Warrington Central & Liverpool": "W",
        # Altrincham & Mid-Cheshire
        "Trafford Bar": "NW",
        "Old Trafford": "SE",
        "Stretford": "SE",
        "Dane Road": "SE",
        "Sale": "NW",
        "Brooklands": "NW",
        "Timperley": "W",
        "Navigation Road": "W",
        "Altrincham": "W",
        "Hale": "S",
        "Ashley": "N",
        "Mobberley": "S",
        "Knutsford": "N",
        "Plumley": "S",
        "Northwich & Chester": "W",
        # East Didsbury & Airport Metrolink
        "Firswood": "NE",
        "Chorlton": "NE",
        "St Werburgh's Road": "W",
        "Withington": "N",
        "Burton Road": "E",
        "West Didsbury": "W",
        "Didsbury Village": "SW",
        "East Didsbury Metrolink": "SW",
        "Barlow Moor Road": "NW",
        "Sale Water Park": "NW",
        "Northern Moor": "NW",
        "Wythenshawe Park": "W",
        "Moor Road": "W",
        "Baguley": "W",
        "Roundthorn": "W",
        "Martinscroft": "W",
        "Benchill": "S",
        "Crossacres": "N",
        "Wythenshawe Town Centre": "S",
        "Robinswood Road": "N",
        "Peel Hall": "S",
        "Shadowmoss": "N",
        # Styal, Stockport, WCML & Proposed Stockport Metrolink
        "Mauldeth Road": "NW",
        "Burnage": "NW",
        "East Didsbury": "E",
        "Gatley": "E",
        "Heald Green": "E",
        "Manchester Airport": "E",
        "Styal": "SW",
        "Wilmslow": "SE",
        "Alderley Edge": "SE",
        "Holmes Chapel, Crewe & London": "W",
        "Levenshulme": "W",
        "Heaton Chapel": "W",
        "Stockport": "NW",
        "Heaton Mersey": "N",
        "Cheadle": "S",
        "Cheadle Hulme": "E",
        "Handforth": "NW",
        "Bramhall": "E",
        "Poynton": "E",
        "Adlington (Cheshire)": "E",
        "Prestbury": "NE",
        "Macclesfield, Stoke & London": "E",
        # Buxton, Hope Valley, Glossop, Ashton & Huddersfield
        "Davenport": "S",
        "Woodsmoor": "N",
        "Hazel Grove": "S",
        "Middlewood": "S",
        "Disley": "N",
        "New Mills Newtown": "E",
        "Furness Vale": "W",
        "Whaley Bridge": "W",
        "Chapel-en-le-Frith": "W",
        "Dove Holes": "W",
        "Buxton": "W",
        "Ardwick": "NW",
        "Ashburys": "S",
        "Belle Vue": "SW",
        "Ryder Brow": "SW",
        "Reddish North": "S",
        "Brinnington": "N",
        "Bredbury": "S",
        "Romiley": "SW",
        "Rose Hill Marple": "E",
        "Marple": "E",
        "Strines": "E",
        "New Mills Central": "SE",
        "Chinley, Edale & Sheffield": "E",
        "Reddish South": "SE",
        "Denton": "NW",
        "Gorton": "N",
        "Fairfield": "N",
        "Guide Bridge": "NW",
        "Hyde North": "E",
        "Hyde Central": "E",
        "Woodley": "E",
        "Flowery Field": "N",
        "Newton for Hyde": "S",
        "Godley": "N",
        "Broadbottom": "S",
        "Dinting": "S",
        "Glossop": "N",
        "Hadfield": "E",
        "New Islington": "SE",
        "Holt Town": "SE",
        "Etihad Campus": "N",
        "Velopark": "S",
        "Clayton Hall": "N",
        "Edge Lane": "S",
        "Cemetery Road": "N",
        "Droylsden": "S",
        "Audenshaw": "S",
        "Ashton Moss": "NW",
        "Ashton West": "W",
        "Ashton-under-Lyne Metrolink": "E",
        "Ashton-under-Lyne": "N",
        "Stalybridge": "SE",
        "Mossley": "SE",
        "Greenfield": "SE",
        "Marsden, Huddersfield & Leeds": "NE",
    }
    for name, side in label_sides.items():
        update(name, label=side)

    links = [
        [slug_id(a), slug_id(b), kind]
        for a, b, kind in [
            ("Manchester Piccadilly", "Piccadilly Metrolink", "internal"),
            ("Manchester Victoria", "Victoria Metrolink", "internal"),
            ("Deansgate", "Deansgate-Castlefield", "internal"),
            ("Rochdale", "Rochdale Railway Station", "internal"),
            ("Manchester Airport", "Manchester Airport Metrolink", "internal"),
            ("Wigan Wallgate", "Wigan North Western", "walk"),
            ("New Mills Central", "New Mills Newtown", "walk"),
            ("Ashton-under-Lyne", "Ashton-under-Lyne Metrolink", "walk"),
            ("Eccles", "Eccles Metrolink", "walk"),
            ("East Didsbury", "East Didsbury Metrolink", "walk"),
        ]
    ]

    # Schematic Manchester Ship Canal, River Irwell & River Mersey ribbons
    water = [
        {
            "id": "manchester-ship-canal-irwell",
            "name": "Manchester Ship Canal & River Irwell",
            "kind": "river",
            "width": 16,
            "radius": 40,
            "points": [
                [210, 1115],
                [480, 1115],
                [585, 1010],
                [990, 1010],
                [1190, 1010],
                [1190, 675],
                [1045, 530],
                [1045, 210],
            ],
            "label": {"text": "Manchester Ship Canal", "x": 780, "y": 1010, "angle": 0, "size": 12.0},
        },
        {
            "id": "river-irwell-label",
            "name": "River Irwell",
            "kind": "river",
            "width": 14,
            "radius": 36,
            "points": [
                [1045, 530],
                [1045, 210],
            ],
            "label": {"text": "River Irwell", "x": 1045, "y": 365, "angle": -90, "size": 11.5},
        },
        {
            "id": "river-mersey",
            "name": "River Mersey",
            "kind": "river",
            "width": 13,
            "radius": 38,
            "points": [
                [1670, 1472],
                [945, 1472],
                [735, 1262],
                [535, 1262],
                [480, 1115],
            ],
            "label": {"text": "River Mersey", "x": 1190, "y": 1472, "angle": 0, "size": 11.5},
        },
    ]

    notes = [
        "Scope: Greater Manchester Bee Network Rail / National Rail commuter and regional corridors plus all 99 operational Manchester Metrolink tram stops across both city-centre crossings (First City Crossing via Market Street and Second City Crossing via Exchange Square).",
        "Junction & wye conventions: unidirectional branches peel off at 45° in the true direction of travel (Ordsall Chord, Windsor Link, Guide Bridge, Romiley, Hazel Grove Chord, St Werburgh's Road, Cornbrook); true triangular junctions are drawn as explicit wye triangles at Dinting–Glossop–Hadfield, Todmorden Curve, and Harbour City–MediaCityUK–Broadway.",
        "Parliamentary & limited services: piped (chequered) tracks mark the Saturday-only Stockport–Reddish South†–Denton†–Guide Bridge–Stalybridge parliamentary service, Hazel Grove–Hope Valley express chord, early/late direct chords at Dinting–Hadfield and Harbour City–Broadway, and Todmorden east curve; restricted-call stations carry the † superscript (Ardwick†, Clifton†, Entwistle†, Reddish South†, Denton†, Dove Holes†).",
        "Interchange vocabulary: uniform white O–O stadiums join internal rail–tram hubs (Piccadilly, Victoria, Deansgate / Deansgate-Castlefield, Manchester Airport, Rochdale) while parallel capsules mark shared rail–tram platforms (Navigation Road, Altrincham) and pecked connectors mark named street walks (Wigan Wallgate ↔ Wigan North Western, New Mills Central ↔ New Mills Newtown, Ashton-under-Lyne, Eccles, East Didsbury).",
        "Proposed Bee Network corridors: hollow cased strokes depict Golborne station on the Wigan–Chat Moss corridor, the Stockport Metrolink extension via Heaton Mersey & Cheadle, and the Bury–Heywood–Castleton–Rochdale Tram-Train pathfinder.",
    ]

    project = {
        "version": 1,
        "title": "Greater Manchester Rail & Metrolink",
        "subtitle": "Regional rail, Bee Network & Metrolink  ·  Beck schematic edition",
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
    compiled = build_greater_manchester()
    write_json(ROOT / "web" / "greater-manchester.json", compiled)
    unpack(compiled, ROOT / "examples" / "greater-manchester")
    print(
        f"Built Greater Manchester example: {len(compiled['stations'])} nodes, "
        f"{len(compiled['routes'])} sections, synced examples/greater-manchester/."
    )
