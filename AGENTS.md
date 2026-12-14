# AGENTS.md — Raildesk Development & Beck Cartography Guide

Guidelines and lessons learned for working on **Raildesk** (`web/map.js`, `web/schema.js`, `railmap.py`, `macos/RaildeskApp.swift`) and curated network examples (`build_starter.py`, `build_tyne_wear_tees.py`, `build_greater_manchester.py`).

---

## 1. Architecture, Build & Verification Workflow

- **Authoritative sources**: Edit the Python network builders (`build_starter.py`, `build_tyne_wear_tees.py`, `build_greater_manchester.py`) rather than hand-editing generated `web/*.json` or `examples/*/` files. Running the builders compiles and validates the JSON and unpacks `stations.csv`, `routes.txt`, `links.txt`, and `metadata.json` into `examples/`.
- **Shared engine**: `web/map.js` (SVG renderer) and `web/schema.js` (validator/CSV compiler/octilinear snapper) run identically in the browser, Node.js (`test_web.js`), and macOS `WKWebView`.
- **Fast automated tests**:
  ```sh
  make test
  # runs build_starter.py, build_tyne_wear_tees.py, python3 -m unittest test_railmap.py, node test_web.js
  ```
- **Full macOS app & reference PDF build**:
  ```sh
  ./scripts/build_macos.sh
  ```
  Note: On macOS, `swiftc` module caching and headless `WKWebView` PDF export require running outside a restricted terminal sandbox, and `sips -s format png` cannot rasterize raw `.svg` files directly—render `.pdf` first (`./scripts/build_macos.sh` or `railmap.py render`), then rasterize `reference/*.pdf` to PNG with `sips` and inspect the rendered image visually. Every layout edit should be visually checked for label collisions and tick orientation.
- **Adding a new preset**: Register new networks in `web/index.html` (`#preset`), `web/app.js` (`loadPreset` + `menuAction`), `macos/RaildeskApp.swift` (`sendMenuAction` + File menu), `Makefile`, `scripts/build_macos.sh`, `test_railmap.py`, and `test_web.js`.

---

## 2. General 2000s Beck-Style Rules (Package-Wide)

These rules apply to `web/map.js` and **every** schematic network:

1. **Strict octilinearity, pure Beck clean sweeps & fillet clearance**:
   - Every edge between consecutive stops/bends must be strictly `0°`, `45°`, or `90°`.
   - Avoid unnecessary S-bends or zig-zags on single branches (e.g. bending SE → S → SW → S → E): use clean single-axis stems and minimal monotonic bends (e.g. a single 45° peel into a straight vertical/horizontal stem and one clean radiused corner).
   - Keep `>= 30–35` schematic units between consecutive non-collinear corners so `cornerRadius = 25` fillets never collapse into `< 4.5`-unit micro-kinks (`assertNoMicroKinks` in `test_web.js`).
2. **Same-edge parity on shared corridors**:
   - Whenever multiple routes share a physical corridor, **every** route on that corridor must list the same intermediate station IDs (prefixing non-stopping calls with `~passthrough`). Omitting an intermediate stop creates a separate unbundled edge that crosses the parallel tracks.
3. **Zero-twist, kink-free parallel bundles (`web/map.js`)**:
   - `bfsSeeds` must only propagate across edges sharing `> 1` line (`shared.length > 1`) and must sort shared lines within their occupied slots (`desiredShared`) rather than relying only on `reverse()`, which cannot fix 2-element middle/outer swaps in 3+ line bundles.
   - Straight-line trunk alignment (`e.shift`) must iterate to convergence along straight corridors so narrower trunks (`k=1`, `k=2`) keep exact centerline alignment when branches join or leave.
4. **Directional & wye junctions (no ambiguous 90° T-junctions)**:
   - Unidirectional branches must peel off or sweep in at **45°** showing the true direction of through-running movement.
   - True two-way / triangular junctions must be drawn as explicit **wye junctions** (45° chords), using `status = "limited"` (**piped/chequered**) when one direction is rare, Sunday-only, or diversionary.
   - Never depict ungrounded chords that dead-end mid-map; every terminating line must end at a clear station/`O` interchange/terminus or continuation arrow.
5. **Uniform-size `O`-interchange symbols, Beck `O–O` / multi-`O` complexes, flat "T" termini & bold track weights**:
   - Every `O` ring across a map must have the **exact same standard diameter** (`ringInner = R * 0.88`, `ringOuter = ringInner + 3.4 * scale`, `~3.0×` track width matching the Feb 2000 London Underground pocket map) paired with bold Beck track weight (`w = 7.2 * scale`), pinched `O–O` dumbbell waists (`13.8 / 7.0 * scale`), and area-fair canvas scaling (`Math.sqrt(baseSpanW * baseSpanH) / 1900`) so portrait and square sheets match landscape visual weight.
   - Single-node interchanges on 1–2 parallel tracks render as a single standard `O`; 3+ parallel tracks render as a consistent pinched Beck `O–O` dumbbell matching explicit `internal` links.
   - Reserve `kind="ring"` for genuine interchanges, branch junctions, semi-termini, and shared termini. Straight-through stops without a branch or termination (even where fast/slow stopping patterns differ, e.g. `Morpeth`, `Seaham`, `Metrocentre`) should use standard ticks, not `O` rings.
   - **Multi-port hub complexes (`internal` links)**: Complex multi-corridor, cross-level, or rail/metro hubs should use explicit 2-`O`, 3-`O`, or 4-`O` linked complexes in the style of King's Cross / Paddington / Holborn (e.g. a 3-`O` V-complex at `Newcastle`/`Central Station`, an offset 45° 2-`O` at cross-level `Monument`, or a horizontal 2-`O` at `Darlington` / `Sunderland` / `Eaglescliffe`) rather than piling 4+ corridors into one ring, keeping tracks passing straight through each port's `O` without fillet corner-cutting.
   - **Termini**: Single-line dead-end termini automatically render with classic Beck **flat "T" end-bars** extending symmetrically on both sides of the track end. Shared termini (e.g. `Saltburn`, `Whitby`) use an `O` interchange, and a service terminating on a shared corridor (e.g. Grand Central at `Sunderland`, proposed Leamside at `Darlington`) should use a dedicated linked `O–O` port so the terminus is visually unmistakable.
   - **Woodford-style semi-termini**: When a regular full-colour service terminates where a lower-frequency through service on the same line continues (`solid → O → piped`), apply the classic **Woodford (Central Line) single-`O` style transition** consistently across the entire network (e.g. `Hexham`, `Nunthorpe`, and `Redcar Central`) rather than mixing single-`O` transitions with split side-stubs on the same line.
   - **Temporarily closed stations (`closed: true`)**: Mark suspended/temporarily closed stations (such as `Teesside Airport`) with the classic Tube white-haloed bold red `×` across the track, muted struck-through label + red `×` glyph, and automatic `Station temporarily closed` legend entry.
   - **Walk links (`walk`)**: Use dashed out-of-station walk links whenever two stations are physically separate (including disconnected heritage termini such as `Northallerton` ↔ `Northallerton West†` or metro/rail pairs like `Manors` ↔ `Manors (Metro)`). Both ends must be named and placed clear of unrelated crossing tracks. Out-of-station `walk` links must **never** suppress multi-track `O–O` dumbbell spanning at an interchange station (`internalLinkedIds` vs `linkedIds` in `web/map.js`), and must anchor to the nearest circle of a multi-track dumbbell. When a line **terminates** at one end of a `walk` link, never make the dashed walk link collinear with the arriving track—always break by **45° or 90°** so it reads unmistakably as a terminus + walking interchange rather than a continuation or T-junction.
   - **External-only station mode badges**: Attach transport mode badges exclusively for off-map external connections (`airport`, `ferry`). Never attach `rail` ("National Rail connection") or `subway` ("Subway connection") icons on integrated schematics where heavy rail and metro/subway/tram corridors are already explicitly drawn (and never mislabel light rail/Metro as "Subway").
   - **Straight-through hub integrity**: When a through service physically shares main-line platforms through an interchange hub before branching beyond the station (e.g. `Stockton` → `Thornaby` → `Middlesbrough` → `Esk Valley`), route it straight through the hub's `O–O` interchanges and peel off at 45° clear of the hub rather than routing a separate detour bend underneath the hub.
6. **Four-way Tube-map line style taxonomy (`line.style` + `route.status`) & corridor-vs-operator colouring**:
   - Line style (`style: "solid" | "double"` on `lines[lid]`) is orthogonal to service status (`status: "open" | "limited" | "proposal"` on `routes`):
     - **Solid (`open`, `solid`)**: Regular heavy rail.
     - **Double parallel line (`open`, `double`)**: Metro / DLR / light rail (hollow white core, Tube DLR/Overground convention).
     - **Piped / chequered (`limited`)**: Restricted, infrequent, Sunday-only, or heritage schedule (classic Tube Aldwych / Woodford–Hainault motif).
     - **Dashed (`proposal`)**: Indicative proposed or under-construction corridor (Tube Jubilee Line Extension convention — single dashed for heavy rail, dashed double-line when `style: "double"`).
   - **Service-corridor colours + unmistakable operator branding**: Colour by **through-service corridor / line family** (classic Beck / Strathclyde / Tyne–Tees Metro convention) so passengers can trace through-journeys across junctions even when one franchise (e.g. ScotRail or Northern) operates multiple corridors. Reserve distinct, high-contrast brand-aligned colours and explicit operator names for separate inter-regional, open-access, metro, and heritage operators so different operators never share confusingly similar hues (avoid pairing crimson with near-crimson magenta on shared trunks, and avoid clustering multiple dark blue/purple/teal hues at the same hub).
7. **Beck opposed line-coloured ticks, uniform continuation arrows & proportional sheet framing (`web/map.js`)**:
   - **Never draw black shared-platform ticks**: On parallel corridors where 2+ lines call (e.g. Metro Green+Yellow at `Haymarket`, Tyne Valley, Tees Valley), emit classic Feb 2000 Tube Map **opposed outward line-coloured ticks** (each calling line gets its own coloured tick protruding off its outer rail edge). On `style: "double"` Metro tracks, start every tick at the outer edge of the hollow core (`± w * 0.22`) so the white channel runs unbroken through every station.
   - Stations placed on rounded 45°/90° bends anchor their ticks to the quadratic Bezier curve midpoint `M` with perpendicular normal `N` (`cornerPts`), never to the unfilleted vertex.
   - On multi-track bundles where only a subset of outer tracks calls at an intermediate stop, keep **both** the tick and its station label on the calling line's outer side—ticks must never cross non-stopping tracks, and station labels must never sit on the far side of a non-stopping track opposite their tick.
   - **Real-world stopping-pattern fidelity**: Verify operator stopping patterns against live timetables before placing ticks (marking partial/restricted calls with `†` and using piped `limited` tracks where only select services extend past a regular terminus).
   - **Uniform continuation arrows**: Every `arrow` terminus (both single-track and multi-track bundles) uses the same full-size bold chevron (`M -13.5 -8.2 L 0.5 0 L -13.5 8.2`, `sw = 4.2`), rendered in the line's colour for single-colour termini or `#142f4b` centered at the bundle tip for multi-colour termini.
   - **Canvas orientation, tight sheet fill & compact legend cartouche**: Projects support `orientation: "landscape" | "portrait" | "square" | "auto"` (PDF export in `web/app.js` and `macos/RaildeskApp.swift` sizes the print sheet proportionally from the SVG viewBox with 297mm short edge—`420×297mm` A3 landscape, `297×420mm` A3 portrait, `297×297mm` square). Use Beck geographic poetic licence so the network fills its chosen aspect ratio tightly and tucks the dynamically sized Key Cartouche into an open corner without forcing canvas expansion.

---

## 3. Example-Specific Conventions

### Strathclyde ([build_starter.py](file:///Users/johnlawson/Documents/GitHub/raildesk-beck/build_starter.py))
- Regional ScotRail corridors, Glasgow Subway circle, and indicative Option C Clyde Metro (`proposal`).
- Directional 45° sweeps applied at Dalreoch, Bellgrove/Springburn, Whifflet, Greenfaulds, Mount Florida, Newton, Cathcart, Hamilton Central (Airbles), Kilwinning, Ardrossan South Beach, Paisley Canal, and piped Barassie–Kilmarnock.

### Tyne-Wear-Tees ([build_tyne_wear_tees.py](file:///Users/johnlawson/Documents/GitHub/raildesk-beck/build_tyne_wear_tees.py))
- **Framing & poetic licence**: Balanced **Square** (`orientation: "square"`, `297×297mm` PDF). The Tyne Valley line runs horizontal through urban/suburban stops to `Hexham` then sweeps 45° SW across the rural Pennine gap (`Haydon Bridge`–`Carlisle`), and the Esk Valley branch runs straight south through `Nunthorpe` (`O`) and `Battersby†` then east across the bottom-right with all **14 operational stops** to `Whitby†`.
- **Negotiable limits**: `Berwick and Edinburgh`, `Carlisle`, `York and London`, `Saltburn`, `Whitby†`, `Pickering†`, and `Redmire†`.
- **Real-world service geography & hubs**:
  - **No diversionary-only chords**: Do not depict the Stillington/Ferryhill branch diversion or the Northallerton northbound diversionary wye chord (`Darlington`–`Yarm`).
  - **Hub complexes**: 3-`O` V-complex at `Newcastle`/`Central Station`, offset 45° 2-`O` at cross-level `Monument`, horizontal 2-`O` at `Darlington` (receiving `LR` Leamside on a clean 45° SW sweep), `Sunderland` (dedicated `GC` terminus port), and `Eaglescliffe`.
  - **Spacious Tees Valley & straight-through `DC`**: `Stockton` splits cleanly in a Beck Y-junction (`GC`+`SD` 45° SW to `Eaglescliffe`, `DC` 45° SE to Bowesfield Jct west of `Thornaby`); `DC` runs strictly straight east through `Thornaby` (`O–O`) and `Middlesbrough` (`O–O`) before peeling 45° SE east of `Middlesbrough` (Guisborough Jct) down to `James Cook`–`Nunthorpe`.
  - **Consistent Woodford semi-termini**: `solid → O → piped` at `Hexham` (`DC` limited to `Carlisle`), `Nunthorpe` (`DC` limited to `Whitby†`), and `Redcar Central` (`NY` TransPennine Express hourly to `Redcar Central`, piped `limited` to `Saltburn`).
  - **Temporarily closed & restricted stops**: `Teesside Airport` shown with classic Tube red `×` + strikethrough (`closed=True`); `South Bank†` marked restricted (eastbound Platform 2 closure); fast `TV` skips `~Dunston`; `GC` calls at `Seaham` (added Dec 2025), `Hartlepool`, `Eaglescliffe`, and `Northallerton`.
  - **Metro**: Compact, equispaced Yellow Line coastal loop (`St James`–`North Shields` straight horizontal); due-east `South Shields` terminus; double-line hollow cores preserved through every tick; `Manors` ↔ `Manors (Metro)` 45° walk link.
  - **Heritage railways**: `NYMR` (`Pickering†` → `Grosmont†` → `Whitby†`) and `WR` (`Redmire†` → `Scruton†` → 45° NE terminus at `Northallerton West†` with perpendicular 45° SE `walk` link to `Northallerton`).
  - **High-contrast palette**: `EC` red `#c8102e`, `GC` graphite `#1f2937`, `NY` TPE sky blue `#0095d9`, `NL` coral orange `#e85d04`, `TV` cobalt `#1d4ed8`, `DC` royal purple `#7b2cbf`, `TS`/`SD` brown `#9a4b12`, `MG`/`MY` double green/yellow, `WM` proposed double pink `#db2777`, `LR` proposed slate grey `#64748b`, `NYMR` olive `#4d7c0f`, `WR` teal `#0f766e`.
- **Key Cartouche**: Tucks cleanly into the open top-left corner above `Newcastle Airport` and west of `Morpeth`/`Alnmouth`.

### Greater Manchester ([build_greater_manchester.py](file:///Users/johnlawson/Documents/GitHub/raildesk-beck/build_greater_manchester.py))
- **Full multi-modal scope**: All 13 heavy-rail commuter/regional corridors (including the Saturday-only `Stockport`–`Reddish South†`–`Denton†`–`Guide Bridge`–`Stalybridge` parliamentary service), all **99 operational Manchester Metrolink tram stops** across both city-centre crossings (`Market Street` 1CC and `Exchange Square` 2CC), and indicative Bee Network extensions (`Golborne`, `Stockport Metrolink`, and `Heywood Tram-Train`).
- **Junctions, wyes & water**: Directional 45° sweeps at the Ordsall Chord, Windsor Link, Guide Bridge, Romiley, Hazel Grove Chord, St Werburgh's Road, and Cornbrook; triangular wyes at `Dinting`–`Glossop`–`Hadfield`, `Todmorden` Curve, and `Harbour City`–`MediaCityUK`–`Broadway`; schematic `Manchester Ship Canal`, `River Irwell`, and `River Mersey` ribbons; bottom-right A3 Key Cartouche (`x > 2180, y > 1650`).
