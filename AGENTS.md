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
5. **Uniform-size `O`-interchange symbols, flat "T" termini & multi-port complexes**:
   - Every `O` ring across a map must have the **exact same standard diameter** (`rInner = R * 0.72`, `rOuter = rInner + 2.75 * scale`). Never scale circle radii with bundle size.
   - Reserve `kind="ring"` for genuine interchanges, branch junctions, semi-termini, and shared termini. Straight-through stops without a branch or termination (even where fast/slow stopping patterns differ, e.g. `Morpeth`, `Seaham`, `Metrocentre`) should use standard ticks, not `O` rings.
   - **Termini**: Single-line dead-end termini automatically render with classic Beck **flat "T" end-bars** extending symmetrically on both sides of the track end. Shared termini (e.g. `Saltburn`, `Whitby`) use an `O` interchange, and a service terminating on a shared corridor (e.g. Grand Central at `Sunderland`) should use a dedicated linked `O–O` port so the terminus is visually unmistakable.
   - Single-node stations spanning 2+ parallel lanes render as a standard-thickness rounded stadium capsule across the bundle.
   - Multi-port interchanges (`internal` links) support 2-port `O–O`, 3-port straight `O–O–O`, or 3-port triangle complexes using uniform `O` ports.
   - **Semi-termini**: When a regular full-colour service terminates where a lower-frequency through service on the same corridor continues (e.g. `Nunthorpe` on `DC`), use a linked **`O–O` semi-terminus** (solid line ending at the main `O`, piped `limited` through-service continuing collinearly from the linked `O`) so both termination of regular trains and through-running continuity are unmistakable without introducing a kink.
   - **Walk links (`walk`)**: Both ends of an out-of-station walk must be named and placed clear of unrelated crossing tracks.
6. **Four-way Tube-map line style taxonomy (`line.style` + `route.status`) & corridor-vs-operator colouring**:
   - Line style (`style: "solid" | "double"` on `lines[lid]`) is orthogonal to service status (`status: "open" | "limited" | "proposal"` on `routes`):
     - **Solid (`open`, `solid`)**: Regular heavy rail.
     - **Double parallel line (`open`, `double`)**: Metro / DLR / light rail (hollow white core, Tube DLR/Overground convention).
     - **Piped / chequered (`limited`)**: Restricted, infrequent, Sunday-only, or heritage schedule (classic Tube Aldwych / Woodford–Hainault motif).
     - **Dashed (`proposal`)**: Indicative proposed or under-construction corridor (Tube Jubilee Line Extension convention — single dashed for heavy rail, dashed double-line when `style: "double"`).
   - **Service-corridor colours + unmistakable operator branding**: Colour by **through-service corridor / line family** (classic Beck / Strathclyde / Tyne–Tees Metro convention) so passengers can trace through-journeys across junctions even when one franchise (e.g. ScotRail or Northern) operates multiple corridors. Reserve distinct, high-contrast brand-aligned colours and explicit operator names for separate inter-regional, open-access, metro, and heritage operators (e.g. LNER/ECML red, Grand Central charcoal, TransPennine Express vivid magenta/cerise `#c2185b`, Metro double-line green/yellow) so different operators never share confusingly similar hues.
7. **Ticks, uniform continuation arrows & canvas orientation (`web/map.js`)**:
   - Stations placed on rounded 45°/90° bends anchor their ticks to the quadratic Bezier curve midpoint `M` with perpendicular normal `N` (`cornerPts`), never to the unfilleted vertex.
   - On multi-track bundles where only one line calls, keep both the tick and its station label on the calling line's outer side so ticks never cross non-stopping tracks.
   - **Uniform continuation arrows**: Every `arrow` terminus (both single-track and multi-track bundles) uses the same full-size bold chevron (`M -13.5 -8.2 L 0.5 0 L -13.5 8.2`, `sw = 4.2`), rendered in the line's colour for single-colour termini or `#142f4b` centered at the bundle tip for multi-colour termini.
   - **Canvas orientation & Beck geographic poetic licence**: Projects support `orientation: "landscape" | "portrait" | "auto"` (A3 PDF export in `web/app.js` and `macos/RaildeskApp.swift` automatically selects A3 Portrait `297×420mm` when `height > width` and A3 Landscape `420×297mm` otherwise). Use Beck geographic poetic licence—compressing or folding long rural tails at 45°/90°—to prioritize legibility and balanced sheet proportions over strict geographic scale.

---

## 3. Example-Specific Conventions

### Strathclyde ([build_starter.py](file:///Users/johnlawson/Documents/GitHub/raildesk-beck/build_starter.py))
- Regional ScotRail corridors, Glasgow Subway circle, and indicative Option C Clyde Metro (`proposal`).
- Directional 45° sweeps applied at Dalreoch, Bellgrove/Springburn, Whifflet, Greenfaulds, Mount Florida, Newton, Cathcart, Hamilton Central (Airbles), Kilwinning, Ardrossan South Beach, Paisley Canal, and piped Barassie–Kilmarnock.

### Tyne-Wear-Tees ([build_tyne_wear_tees.py](file:///Users/johnlawson/Documents/GitHub/raildesk-beck/build_tyne_wear_tees.py))
- **Framing & poetic licence**: **A3 Portrait** (`orientation: "portrait"`) matching the North–South coastal spine. The Tyne Valley line runs horizontal through urban/suburban stops to `Hexham` then sweeps 45° SW across the rural Pennine gap (`Haydon Bridge`–`Bardon Mill`–`Haltwhistle`–`Brampton`–`Wetheral`–`Carlisle`), and the Esk Valley branch runs south to `Nunthorpe`/`Battersby` then east across the bottom-right with all **14 operational stops** to `Whitby†`.
- **Negotiable limits**: `Berwick and Edinburgh`, `Carlisle`, `York and London`, `Saltburn`, `Whitby†`, `Pickering†`, and `Redmire†`.
- **Real-world service geography**:
  - **No diversionary-only chords**: Do not depict the Stillington/Ferryhill branch diversion or the Northallerton northbound diversionary wye chord (`Darlington`–`Yarm`).
  - `DC` (`Durham Coast, Tyne Valley & Esk Valley`): extends west from `Newcastle` along the Tyne Valley (`open` through `Hexham`, `limited` piped beyond `Hexham` via `Wetheral` to `Carlisle` alongside `TV`), peels 45° SE out of `Middlesbrough` onto a straight vertical stem terminating regular `open` service at a linked **`O–O` semi-terminus at `Nunthorpe`** (`Nunthorpe` ↔ `Nunthorpe Esk`), and continues `limited` piped straight south to `Battersby` then through a single clean Beck corner east across all 14 Esk Valley stops to `Whitby†`.
  - `NY` (`TransPennine Express · Saltburn – York`, vivid magenta/cerise `#c2185b`): clearly differentiated from Northern blues/purples/browns, running `Saltburn` → `Redcar Central` → `Middlesbrough` → `Thornaby` → `Eaglescliffe` → `Yarm` → `Northallerton` → `York and London`.
  - `GC` (`Grand Central`): terminates at a dedicated linked `O–O` port at **`Sunderland`** (`Sunderland` ↔ `Sunderland GC`) so its terminus is visually unmistakable, continuing via `Seaham` → `Hartlepool` → `Eaglescliffe` → `Northallerton` → `York and London`.
  - `SD` (`Hartlepool – Darlington (Sundays)`, `limited` piped): `Hartlepool` → `Stockton` → `Eaglescliffe` → `Darlington`.
  - **Heritage railways**: `NYMR` (`North Yorkshire Moors Railway`, `limited` piped) runs `Pickering†` → `Levisham†` → `Newtondale Halt†` → `Goathland†` → `Grosmont†` (`O` interchange) → `Whitby†` (`O` shared terminus, skipping `Sleights`/`Ruswarp`); `WR` (`Wensleydale Railway`, `limited` piped) branches west from `Northallerton` (`O` interchange) via `Scruton†` → `Leeming Bar†` → `Bedale†` → `Finghall Lane†` → `Leyburn†` → `Redmire†`.
  - `NL` (`Northumberland Line`) to `Ashington` with `Northumberland Park` `O–O` and Phase 2 proposed dashed extension (`Woodhorn` → `Newbiggin-by-the-Sea`); Tyne & Wear Metro `MG`/`MY` rendered in **double parallel line** (`style: "double"`) with `Manors` ↔ `Manors (Metro)` walk link; indicative proposed `WM` (`Washington Metro Loop`, dashed double-line) and `LR` (`Leamside Line`, dashed single-line).
- **Key Cartouche**: Sits cleanly in the open bottom-right corner below `Pickering†`.

### Greater Manchester ([build_greater_manchester.py](file:///Users/johnlawson/Documents/GitHub/raildesk-beck/build_greater_manchester.py))
- **Full multi-modal scope**: All 13 heavy-rail commuter/regional corridors (including the Saturday-only `Stockport`–`Reddish South†`–`Denton†`–`Guide Bridge`–`Stalybridge` parliamentary service), all **99 operational Manchester Metrolink tram stops** across both city-centre crossings (`Market Street` 1CC and `Exchange Square` 2CC), and indicative Bee Network extensions (`Golborne`, `Stockport Metrolink`, and `Heywood Tram-Train`).
- **Junctions, wyes & water**: Directional 45° sweeps at the Ordsall Chord, Windsor Link, Guide Bridge, Romiley, Hazel Grove Chord, St Werburgh's Road, and Cornbrook; triangular wyes at `Dinting`–`Glossop`–`Hadfield`, `Todmorden` Curve, and `Harbour City`–`MediaCityUK`–`Broadway`; schematic `Manchester Ship Canal`, `River Irwell`, and `River Mersey` ribbons; bottom-right A3 Key Cartouche (`x > 2180, y > 1650`).
