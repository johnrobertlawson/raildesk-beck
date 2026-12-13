# Raildesk

A local Beck-style octilinear schematic editor and single-sheet A3 vector cartography engine for real and imaginary railways. Runs completely offline with zero npm build step, zero external map tiles, and both a native macOS desktop app (`Raildesk.app` / `Raildesk.dmg`) and a standard-library Python 3.10+ CLI (`railmap.py`).

The February 2000 London Underground pocket map serves as the graphic touchstone for angles, Gill Sans humanist typography, fused white stadium interchanges, line-coloured ticks, Aldwych/Woodford-style piped limited-service lines, `†` restricted-call superscripts, transport mode badges, and pale-blue schematic water ribbons. All Greater Manchester, Strathclyde, and Tyne-Wear-Tees geometry, palettes, and source data here are original.

## Build & Install on macOS

Run a single command from the repository root to compile the Strathclyde starter, run all Python and Node tests, build and sign `dist/Raildesk.app`, install `Raildesk.app` into `/Applications` (or `~/Applications`), package `dist/Raildesk.dmg`, and render the reference PDF at `reference/strathclyde.pdf`:

```sh
make
# or directly:
./scripts/build_macos.sh
```

Once built, launch **Raildesk** directly from Spotlight (`⌘Space` → `Raildesk`), `/Applications/Raildesk.app`, or double-click `dist/Raildesk.dmg`.

## Python / Mamba CLI Workflow

You can also work from Terminal using any Python 3.10+ environment (or `mamba env create -f environment.yml && mamba activate raildesk`):

```sh
# Launch the local browser editor
python3 railmap.py edit

# Unpack a project JSON into editable CSV + text files
python3 railmap.py unpack web/strathclyde.json my-network

# Compile CSV + text files back into validated project JSON
python3 railmap.py build my-network revised.json

# Snap geographic lat/lon or freehand positions toward 0°/45°/90° Beck angles
python3 railmap.py snap raw-import.json snapped.json --grid 20

# Render single-sheet A3 vector PDF or clean SVG (uses native macOS WebKit automatically)
python3 railmap.py render web/strathclyde.json reference/strathclyde.pdf
python3 railmap.py render web/strathclyde.json reference/strathclyde.svg --no-proposals
```

## Four Ways to Edit in Raildesk

1. **Direct Canvas Editing (`Map` tab):**
   - **Select & filter:** Click any station on the sheet or filter 260+ nodes in the search box.
   - **Move & snap:** Drag any station or bend handle; an amber preview dot snaps onto horizontal, vertical, and 45° alignments with neighbouring stops (hold `Shift` for free 5-unit placement; use arrow keys to nudge by 5 units, or `Shift`+arrows for 1 unit).
   - **Bend points:** Toggle **Show bend-point handles** to reveal corner anchors. **Double-click** any track segment to insert a new bend point across all parallel routes sharing that edge; press `Delete` / `Backspace` to remove a selected bend point.
   - **Pan, zoom & solo:** Drag empty paper (or hold `Space`+drag) to pan; pinch or `⌘`+scroll to zoom to the pointer. Click any line in **Line families** to solo-highlight that corridor. Full 40-step **Undo / Redo** (`⌘Z` / `⇧⌘Z`).
2. **Visual Forms (`Builder` tab):**
   - Add or recolour line families, edit or add route sections and service motifs (`open`, `limited`, `proposal`), and create or remove interchange links without touching raw syntax.
3. **Portable Text & CSV (`Source` tab):**
   - Edit `routes.txt`, `stations.csv`, and `links.txt` directly in-app or export them via **Download source ZIP** (`File → Export Editable Source ZIP…`).
4. **Geographic Import + Octilinear Snap:**
   - Paste a `stations.csv` containing `lat,lon` coordinates (leaving `x,y` blank) for an automatic equirectangular seed, then click **⬡ Snap 0/45/90°** to regularize edges onto an octilinear schematic grid.

## 2000s Beck Cartographic Grammar

- **Strict octilinear geometry & continuous fillets:** Every track segment runs at 0°, 45°, or 90° as a continuous stroke with smooth radiused bends and untwisted parallel lane ordering through junctions.
- **Three service motifs:**
  - `open` — solid line-coloured stroke.
  - `limited` — classic London Underground **piped (chequered)** motif: continuous coloured outer rails framing alternating coloured and white cells (used on Carstairs, Kilmarnock–Barassie–Troon, and south of Girvan to Stranraer).
  - `proposal` — hollow white-centred double rail for indicative corridors (SPT Option C Clyde Metro).
- **Restricted station calls (`†`):** Stations with infrequent or restricted service carry a dagger superscript (`†`) keyed in the legend.
- **Fused white stadium interchanges & walks:** `internal` links fuse multi-port hubs (such as Glasgow Central HL/LL and Queen Street HL/LL) into seamless black-cased white barbells; `walk` links draw pecked out-of-station connectors (such as St Enoch ↔ Central LL and Buchanan Street ↔ Queen Street LL).
- **Transport mode badges:** Inline vector glyphs for `airport` (Prestwick Int'l, Glasgow Airport), `ferry` (Gourock, Wemyss Bay, Largs, Ardrossan Harbour), `subway`, and `rail`.
- **Schematic water layer:** Cased pale-blue River Clyde and Firth of Clyde ribbons thread geographically between North-bank and South-bank corridors beneath the rail network.
- **Single-sheet vector A3 output:** Both the boxed **Key to lines & symbols** cartouche and the entire regional diagram sit inside a framed single-page ISO A3 landscape sheet (`420 × 297 mm`), embedding vector Gill Sans typography on macOS.

## Project Layout

- `railmap.py` — CLI server, CSV/text unpacker & compiler, octilinear snapper, and headless renderer.
- `build_starter.py` — Authoritative compiler generating `web/strathclyde.json` and syncing `examples/strathclyde/`.
- `build_tyne_wear_tees.py` — Curated regional compiler generating `web/tyne-wear-tees.json` and syncing `examples/tyne-wear-tees/`.
- `build_greater_manchester.py` — Curated regional compiler generating `web/greater-manchester.json` and syncing `examples/greater-manchester/`.
- `web/schema.js` — Shared project validator, CSV/route/link compiler, octilinear layout engine, and Exchange Junction preset.
- `web/map.js` — Beck SVG cartographic renderer.
- `web/app.js`, `web/index.html`, `web/style.css` — Interactive Drawing Office UI and native macOS bridge.
- `macos/RaildeskApp.swift`, `macos/make_icon.swift`, `macos/Info.plist` — Native AppKit + `WKWebView` macOS app and vector A3 PDF engine.
- `scripts/build_macos.sh`, `Makefile` — One-step build, test, `/Applications` install, `.dmg` packager, and `reference/strathclyde.pdf` generator.
- `test_railmap.py`, `test_web.js` — Automated Python and Node test suites.
