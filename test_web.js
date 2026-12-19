// Automated Node.js test suite for web/schema.js and web/map.js.
'use strict';

const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const Schema = require('./web/schema.js');
const { makeMap } = require('./web/map.js');

function runTests() {
  // 1. Validate Strathclyde roundtrip through serializeFiles -> parseProject
  const strathRaw = JSON.parse(fs.readFileSync(path.join(__dirname, 'web/strathclyde.json'), 'utf8'));
  const strath = Schema.validateProject(Schema.cloneProject(strathRaw));
  const serialized = Schema.serializeFiles(strath);
  const rebuilt = Schema.parseProject(
    strath.title,
    serialized.csv,
    serialized.routes,
    serialized.links,
    strath
  );
  assert.deepEqual(rebuilt.stations, strath.stations, 'Stations roundtrip cleanly');
  assert.deepEqual(rebuilt.routes, strath.routes, 'Routes roundtrip cleanly');
  assert.deepEqual(rebuilt.links, strath.links, 'Links roundtrip cleanly');

  // 2. Verify Junction Study showcases piped limited tracks, dagger (†), badges, water, and fused stadium
  const study = Schema.makeJunctionStudy();
  const studySvg = makeMap(study, { proposals: true, water: true });
  assert.ok(studySvg.includes('id="waterLayer"'), 'Water layer rendered');
  assert.ok(studySvg.includes('id="interchanges"'), 'Fused interchanges rendered');
  assert.ok(studySvg.includes('†</tspan>'), 'Limited service dagger superscript rendered');
  assert.ok(studySvg.includes('stroke-dasharray='), 'Piped limited-service motif rendered');
  assert.ok(studySvg.includes('Harbour Reach'), 'Water label rendered');

  // 3. Verify interactive halos & via handles are excluded in clean export mode
  const interactiveSvg = makeMap(study, {
    proposals: true,
    water: true,
    showVias: true,
    selectedId: 'Garden',
  });
  assert.ok(interactiveSvg.includes('selection-halo'), 'Interactive view includes selection halo');
  const cleanSvg = makeMap(study, {
    proposals: true,
    water: true,
    showVias: false,
    selectedId: null,
  });
  assert.ok(!cleanSvg.includes('selection-halo'), 'Export SVG omits selection halo');

  // 4. Verify octilinear snap aligns rough geographic points onto grid
  const geoProj = Schema.parseProject(
    'Geo Test',
    'station_id,name,lat,lon\na,West,55.86,-4.35\nb,Mid,55.861,-4.28\nc,East,55.86,-4.21',
    'Line | #1665ab | open : a > b > c',
    ''
  );
  const snapped = Schema.snapNetworkToOctilinear(geoProj, 20, 18);
  for (const s of Object.values(snapped.stations)) {
    assert.equal(Math.abs(s.x % 20), 0);
    assert.equal(Math.abs(s.y % 20), 0);
  }
  assert.equal(snapped.stations.a.y, snapped.stations.b.y);
  assert.equal(snapped.stations.b.y, snapped.stations.c.y);

  // 5. Verify Tyne-Wear-Tees roundtrip & Beck features
  const twtRaw = JSON.parse(fs.readFileSync(path.join(__dirname, 'web/tyne-wear-tees.json'), 'utf8'));
  const twt = Schema.validateProject(Schema.cloneProject(twtRaw));
  const twtSer = Schema.serializeFiles(twt);
  const twtRebuilt = Schema.parseProject(twt.title, twtSer.csv, twtSer.routes, twtSer.links, twt);
  assert.deepEqual(twtRebuilt.stations, twt.stations, 'Tyne-Wear-Tees stations roundtrip cleanly');
  assert.deepEqual(twtRebuilt.routes, twt.routes, 'Tyne-Wear-Tees routes roundtrip cleanly');
  assert.deepEqual(twtRebuilt.links, twt.links, 'Tyne-Wear-Tees links roundtrip cleanly');

  const twtSvg = makeMap(twt, { proposals: true, water: true });
  assert.ok(twtSvg.includes('River Tyne'), 'River Tyne rendered');
  assert.ok(twtSvg.includes('River Wear'), 'River Wear rendered');
  assert.ok(twtSvg.includes('River Tees'), 'River Tees rendered');
  assert.ok(twtSvg.includes('Durham Coast'), 'Durham Coast water motif rendered');
  assert.ok(twtSvg.includes('North Sea'), 'North Sea water motif rendered');
  assert.ok(twtSvg.includes('id="boundariesLayer"'), 'Schematic boundaries layer rendered');
  assert.ok(twtSvg.includes('COUNTY DURHAM') && twtSvg.includes('TYNE AND WEAR') && twtSvg.includes('TEES VALLEY'), 'County / authority labels rendered');
  assert.ok(twtSvg.includes('County / authority boundary'), 'Boundary symbol included in key cartouche');
  assert.ok(twtSvg.includes('†</tspan>'), 'Tyne-Wear-Tees limited service daggers rendered');
  assert.ok(twtSvg.includes('stroke-dasharray='), 'Tyne-Wear-Tees piped/dashed tracks rendered');
  assert.ok(!twt.lines.ST && !twtSvg.includes('Stillington'), 'Stillington diversionary branch removed');
  assert.ok(!twt.lines.SD, 'Sunday Hartlepool service unified into TS limited branch rather than duplicate brown SD line');
  assert.ok(
    twt.routes.some(
      r =>
        r.line === 'TS' &&
        r.status === 'limited' &&
        r.stops.includes('eaglescliffe-north') &&
        r.stops.at(-1) === 'hartlepool-ts'
    ) &&
      twt.links.some(([a, b, k]) => a === 'eaglescliffe' && b === 'eaglescliffe-north' && k === 'internal') &&
      twt.links.some(([a, b, k]) => a === 'hartlepool' && b === 'hartlepool-ts' && k === 'internal'),
    'Piped brown TS limited branch peels off before Eaglescliffe via Eaglescliffe North onto the north/NW lane of GC and terminates in its own Hartlepool TS O'
  );
  assert.ok(!twt.routes.some(r => r.line === 'NY' && r.stops.includes('darlington')), 'Darlington–Yarm diversionary chord removed');
  assert.ok(twtSvg.includes('Grand Central'), 'Grand Central route in legend');
  assert.ok(twtSvg.includes('TransPennine Express'), 'TransPennine Express branded in legend');
  assert.equal(twt.lines.NY.color, '#0095d9', 'TransPennine Express uses distinct electric sky blue hue');
  assert.equal(twt.lines.NL.color, '#e85d04', 'Northumberland Line uses high-contrast orange hue');
  assert.ok(twtSvg.includes('North Yorkshire Moors Railway'), 'NYMR heritage line rendered');
  assert.ok(twtSvg.includes('Wensleydale Railway'), 'Wensleydale Railway heritage line rendered');
  assert.ok(twtSvg.includes('Weardale Railway'), 'Weardale Railway heritage line rendered');
  assert.ok(twtSvg.includes('Heritage: open Mar–Nov'), 'NYMR blue italic heritage operating note rendered in legend');
  assert.ok(twtSvg.includes('Heritage: open weekends'), 'Wensleydale blue italic heritage operating note rendered in legend');
  assert.ok(twtSvg.includes('Heritage: open seasonal'), 'Weardale blue italic heritage operating note rendered in legend');
  assert.ok(twtSvg.includes('Sunday only, weekday direct or seasonal') && twtSvg.includes('#c8102e'), 'Red italic limited service sub-note rendered in legend');
  // Heritage regular stops omit †, while published request-stop halts retain †; Esk Valley retains †
  assert.ok(twtSvg.includes('Finghall Lane<tspan'), 'Wensleydale request halt Finghall Lane carries †');
  assert.ok(twtSvg.includes('Kingfisher Halt<tspan'), 'Weardale request halt Kingfisher Halt carries †');
  assert.ok(twtSvg.includes('Newtondale Halt<tspan'), 'NYMR request halt Newtondale Halt carries †');
  for (const heritageStop of [
    'Northallerton West', 'Scruton', 'Leeming Bar', 'Bedale', 'Leyburn', 'Redmire',
    'Bishop Auckland West', 'Witton-le-Wear', 'Wolsingham', 'Frosterley', 'Stanhope', 'Eastgate',
    'Aysgarth', 'Hawes', 'Garsdale',
    'Goathland', 'Levisham', 'Pickering',
  ]) {
    assert.ok(!twtSvg.includes(`${heritageStop}<tspan`), `Heritage station ${heritageStop} omits redundant †`);
  }
  assert.ok(twtSvg.includes('Grosmont<tspan') && twtSvg.includes('Whitby<tspan'), 'Shared Esk Valley stations Grosmont and Whitby retain †');
  assert.ok(twt.stations.wetheral, 'Wetheral stop on Tyne Valley included');
  assert.ok(
    twt.stations['teesside-airport'] && twt.stations['teesside-airport'].closed === true &&
    twt.stations['british-steel-redcar'] && twt.stations['british-steel-redcar'].closed === true &&
    twtSvg.includes('Station temporarily closed') && twtSvg.includes('line-through') &&
    twtSvg.includes('British Steel'),
    'Teesside Airport and British Steel Redcar render with classic Tube red cross and strikethrough closed marker'
  );
  assert.ok(
    twt.stations['teesside-park'] && twt.stations['teesside-park'].proposed === true &&
    twtSvg.includes('Proposed / opening station') && twtSvg.includes('Teesside Park'),
    'Teesside Park renders with classic Tube hollow proposed-station tick and legend symbol'
  );
  assert.ok(
    twt.routes.some(r => r.line === 'WD' && r.status === 'limited' && r.stops.includes('stanhope')) &&
    twt.routes.some(r => r.line === 'WD' && r.status === 'proposal' && r.stops.includes('eastgate')) &&
    twt.routes.some(r => r.line === 'WR' && r.status === 'proposal' && r.stops.includes('garsdale')),
    'Weardale operational heritage + Eastgate proposal and Wensleydale Aysgarth–Hawes–Garsdale proposal included'
  );
  assert.ok(
    twt.routes.some(r => r.line === 'EC' && r.status === 'limited' && r.stops.at(-1) === 'middlesbrough-lner') &&
    twt.routes.some(r => r.line === 'TS' && r.status === 'limited' && r.stops.includes('durham') && r.stops.includes('newcastle')),
    'LNER weekday Middlesbrough piped spur and express Middlesbrough–Darlington–Durham–Newcastle TS piped route included'
  );
  // Consistent Woodford-style semi-termini (solid -> O -> piped) at Hexham, Nunthorpe, and Redcar Central
  assert.ok(
    twt.stations.hexham.kind === 'ring' &&
    twt.stations.nunthorpe.kind === 'ring' &&
    twt.stations['redcar-central'].kind === 'ring' &&
    twt.routes.some(r => r.line === 'DC' && r.status === 'open' && r.stops.at(-1) === 'nunthorpe') &&
    twt.routes.some(r => r.line === 'DC' && r.status === 'limited' && r.stops[0] === 'nunthorpe' && r.stops.at(-1) === 'whitby' && r.stops.filter(s => twt.stations[s].kind !== 'via').length === 14) &&
    twt.routes.some(r => r.line === 'NY' && r.status === 'open' && r.stops[0] === 'redcar-central') &&
    twt.routes.some(r => r.line === 'NY' && r.status === 'limited' && r.stops[0] === 'redcar-central' && r.stops.at(-1) === 'saltburn'),
    'Woodford-style solid->O->piped semi-termini applied consistently at Hexham, Nunthorpe, and Redcar Central'
  );
  assert.ok(
    twt.stations['newcastle-tyne'] &&
    twt.links.some(([a, b, k]) => a === 'central-station' && b === 'newcastle-tyne' && k === 'internal') &&
    twt.links.some(([a, b, k]) => a === 'newcastle-tyne' && b === 'newcastle' && k === 'internal'),
    'Newcastle / Central Station renders as a 3-O linked complex'
  );
  assert.ok(
    twt.stations['monument-ew'] &&
    twt.links.some(([a, b, k]) => a === 'monument' && b === 'monument-ew' && k === 'internal') &&
    twt.stations['darlington-east'] &&
    twt.links.some(([a, b, k]) => a === 'darlington' && b === 'darlington-east' && k === 'internal') &&
    twt.stations['darlington-east'].y !== twt.stations.darlington.y &&
    twt.stations['pelaw-yellow'] && twt.stations['pelaw-proposed'] &&
    twt.links.some(([a, b, k]) => a === 'pelaw-yellow' && b === 'pelaw' && k === 'internal') &&
    twt.links.some(([a, b, k]) => a === 'pelaw' && b === 'pelaw-proposed' && k === 'internal') &&
    twt.stations.eaglescliffe.kind === 'ring' &&
    twt.stations['eaglescliffe-north'] &&
    twt.stations['hartlepool-ts'] &&
    twt.stations['thornaby-dc'] &&
    twt.stations['middlesbrough-dc'] &&
    twt.stations['middlesbrough-lner'] &&
    twt.stations['sunderland-metro'] &&
    twt.stations['sunderland-gc'] &&
    twt.links.some(([a, b, k]) => a === 'thornaby' && b === 'thornaby-dc' && k === 'internal') &&
    twt.links.some(([a, b, k]) => a === 'middlesbrough' && b === 'middlesbrough-dc' && k === 'internal') &&
    twt.links.some(([a, b, k]) => a === 'middlesbrough-dc' && b === 'middlesbrough-lner' && k === 'internal') &&
    twt.links.some(([a, b, k]) => a === 'sunderland-metro' && b === 'sunderland' && k === 'internal'),
    'Monument, Darlington, and Eaglescliffe use offset 45° 2-O complexes; Pelaw, Sunderland, and Middlesbrough use 3-O complexes; Hartlepool and Thornaby use compact 2-O complexes'
  );
  // DC sweeps south past Stockton onto the south side of Thornaby and Middlesbrough interchanges to Nunthorpe
  assert.ok(
    twt.routes.some(
      r =>
        r.line === 'DC' &&
        r.status === 'open' &&
        r.stops.includes('thornaby-dc') &&
        r.stops.includes('middlesbrough-dc') &&
        twt.stations['thornaby-dc'].y > twt.stations.thornaby.y &&
        twt.stations['middlesbrough-dc'].y > twt.stations.middlesbrough.y
    ),
    'DC Northern service sweeps south past Stockton along the south side of Thornaby and Middlesbrough'
  );
  // Regression check: straight-track station Seaham near via bend +1815,1158 keeps strictly horizontal ticks at y=1182
  const seahamY = twt.stations.seaham.y.toFixed(2);
  assert.ok(
    twtSvg.includes(`y1="${seahamY}"`) && twtSvg.includes(`y2="${seahamY}"`),
    'Seaham ticks anchor strictly at its straight-track coordinate rather than snapping to nearby via bend'
  );
  // Wensleydale Railway terminates at Northallerton West with a non-collinear (90° break) walking interchange
  assert.ok(
    twt.stations['northallerton-west'] &&
    twt.links.some(([a, b, k]) => a === 'northallerton' && b === 'northallerton-west' && k === 'walk') &&
    twt.stations['northallerton-west'].y !== twt.stations.northallerton.y,
    'Wensleydale Railway terminates at Northallerton West with a non-collinear walking interchange to Northallerton'
  );
  // Walk link at Northallerton must NOT suppress its multi-track O-O dumbbell across EC + GC + NY
  const naY = twt.stations.northallerton.y;
  const naX = twt.stations.northallerton.x;
  const northallertonRings = [...twtSvg.matchAll(/<circle cx="([\d.]+)" cy="([\d.]+)" r="[\d.]+" fill="#ffffff"\/>/g)]
    .map(m => [parseFloat(m[1]), parseFloat(m[2])])
    .filter(([cx, cy]) => Math.hypot(cx - naX, cy - naY) <= 45);
  assert.ok(
    northallertonRings.length >= 2 &&
      Math.hypot(northallertonRings[0][0] - northallertonRings[1][0], northallertonRings[0][1] - northallertonRings[1][1]) > 8,
    `Northallerton should render a multi-track O-O dumbbell spanning EC/GC/NY despite its walk link (got ${JSON.stringify(northallertonRings)})`
  );
  // No legacy black shared-platform ticks (#14293d) inside <g id="symbols"> across all curated maps
  const twtSymbols = twtSvg.match(/<g id="symbols">([\s\S]*?)<\/g>/)[1];
  assert.ok(!twtSymbols.includes('stroke="#14293d"'), 'Tube same-side line-coloured ticks replace black shared-platform bars');
  // Verify Tube-style same-side ticks at Haymarket (both Green & Yellow tick West, x2 < x1)
  const hayY = twt.stations.haymarket.y.toFixed(2);
  const hayTicks = [...twtSymbols.matchAll(new RegExp(`<line x1="([\\d.]+)" y1="${hayY}" x2="([\\d.]+)" y2="${hayY}"`, 'g'))]
    .map(m => [parseFloat(m[1]), parseFloat(m[2])]);
  assert.ok(
    hayTicks.length === 2 && hayTicks.every(([x1, x2]) => x2 < x1),
    `Haymarket parallel Metro lines should both tick West toward the label (got ${JSON.stringify(hayTicks)})`
  );
  // Integrated rail+metro maps must only carry off-map modal badges (airport/ferry), never redundant rail/subway badges
  for (const [label, proj, svg] of [
    ['strathclyde', strath, makeMap(strath, { proposals: true, water: true })],
    ['tyne-wear-tees', twt, twtSvg],
  ]) {
    for (const s of Object.values(proj.stations)) {
      for (const b of s.badges || []) {
        assert.ok(b !== 'rail' && b !== 'subway', `${label} station ${s.id} should not carry redundant ${b} badge`);
      }
    }
    assert.ok(!svg.includes('National Rail connection'), `${label} legend omits redundant National Rail icon`);
    assert.ok(!svg.includes('Subway connection'), `${label} legend omits redundant Subway icon`);
  }
  assert.ok(
    twt.stations['sunderland-gc'] && twt.links.some(([a, b, k]) => a === 'sunderland' && b === 'sunderland-gc' && k === 'internal'),
    'Grand Central terminates at dedicated Sunderland O-O port'
  );
  assert.equal(twt.stations.morpeth.kind, 'auto', 'Morpeth is a standard tick, not a ring interchange');
  assert.equal(twt.lines.MG.style, 'double', 'Metro Green uses double parallel line style');
  assert.equal(twt.lines.MY.style, 'double', 'Metro Yellow uses double parallel line style');
  assert.equal(twt.lines.WM.style, 'double', 'Washington Metro Loop uses double line style');
  assert.equal(twt.orientation || 'landscape', 'landscape', 'Tyne-Wear-Tees uses standard A3 landscape orientation');
  assert.ok(
    twt.routes.some(r => r.line === 'NL' && r.status === 'proposal' && r.stops.includes('newbiggin-by-the-sea')),
    'Northumberland Line Phase 2 proposal to Woodhorn & Newbiggin-by-the-Sea included'
  );
  assert.ok(
    twt.routes.some(r => r.line === 'LR' && r.status === 'proposal' && r.stops.includes('ferryhill') && r.stops.includes('durham-belmont')),
    'Proposed Leamside South heavy-rail corridor includes Durham (Belmont) and Ferryhill (no open ECML Ferryhill stop)'
  );
  assert.ok(!twt.routes.some(r => r.status === 'open' && r.stops.includes('ferryhill')), 'Ferryhill is proposed-only, not an open station');
  assert.ok(
    twt.stations['manors-metro'] && twt.stations['manors-metro'].name === 'Manors (Metro)',
    'Manors (Metro) interchange port is named'
  );
  // Uniform full-size continuation arrows across single- and multi-track termini
  assert.ok(twtSvg.includes('M -13.5 -8.2 L 0.5 0 L -13.5 8.2'), 'Uniform full-size continuation arrows rendered');
  assert.ok(!twtSvg.includes('M -8.8 -3.4 L 0.5 0 L -8.8 3.4'), 'Legacy small multi-track arrows removed');
  // Concentric circular arcs rendered for routes (no bloated quadratic Beziers)
  const twtRoutesBlock = twtSvg.match(/<g id="routes">([\s\S]*?)<\/g>/)[1];
  assert.ok(twtRoutesBlock.includes(' A'), 'Route corners render as true constant-radius concentric circular arcs');

  // 6. Regression guard: no micro-kink arcs/fillets on straight trunks in curated maps or synthetic branch merges
  const assertNoMicroKinks = (svgText, label) => {
    const routesBlock = svgText.match(/<g id="routes">([\s\S]*?)<\/g>/)[1];
    const paths = [...routesBlock.matchAll(/<path d="([^"]+)"/g)].map(m => m[1]);
    for (const d of paths) {
      const tokens = [...d.matchAll(/([MLQA])\s*([^MLQA]+)/g)];
      let curX = 0;
      let curY = 0;
      for (const [, cmd, body] of tokens) {
        const nums = body.trim().split(/[\s,]+/).map(Number);
        if (cmd === 'M' || cmd === 'L') {
          curX = nums[0];
          curY = nums[1];
        } else if (cmd === 'Q') {
          const [qx, qy, cx, cy] = nums;
          assert.ok(
            Math.hypot(qx - curX, qy - curY) >= 4.5 && Math.hypot(cx - qx, cy - qy) >= 4.5,
            `Micro-kink Q detected in ${label}: (${curX},${curY}) Q(${qx},${qy}) (${cx},${cy})`
          );
          curX = cx;
          curY = cy;
        } else if (cmd === 'A') {
          const [rx, ry, , , , ex, ey] = nums;
          const chord = Math.hypot(ex - curX, ey - curY);
          assert.ok(
            rx >= 4.5 && ry >= 4.5 && chord >= 3.5,
            `Micro-kink A detected in ${label}: (${curX},${curY}) A(${rx},${ry}) -> (${ex},${ey}) chord=${chord.toFixed(2)}`
          );
          curX = ex;
          curY = ey;
        }
      }
    }
  };
  assertNoMicroKinks(makeMap(strath, true), 'strathclyde');
  assertNoMicroKinks(twtSvg, 'tyne-wear-tees');

  // 7. Verify Greater Manchester roundtrip, all 99 Metrolink stops, wye junctions & Beck features
  const gmRaw = JSON.parse(fs.readFileSync(path.join(__dirname, 'web/greater-manchester.json'), 'utf8'));
  const gm = Schema.validateProject(Schema.cloneProject(gmRaw));
  const gmSer = Schema.serializeFiles(gm);
  const gmRebuilt = Schema.parseProject(gm.title, gmSer.csv, gmSer.routes, gmSer.links, gm);
  assert.deepEqual(gmRebuilt.stations, gm.stations, 'Greater Manchester stations roundtrip cleanly');
  assert.deepEqual(gmRebuilt.routes, gm.routes, 'Greater Manchester routes roundtrip cleanly');
  assert.deepEqual(gmRebuilt.links, gm.links, 'Greater Manchester links roundtrip cleanly');

  const mlLines = new Set(['MB', 'MA', 'MR', 'MN', 'MY', 'MT']);
  const mlStopIds = new Set();
  for (const r of gm.routes) {
    if (!mlLines.has(r.line)) continue;
    for (const sid of r.stops) {
      if (gm.stations[sid].kind !== 'via' && !(r.skip || []).includes(sid)) mlStopIds.add(sid);
    }
  }
  assert.equal(mlStopIds.size, 99, 'All 99 operational Manchester Metrolink stops are depicted');

  const gmSvg = makeMap(gm, { proposals: true, water: true });
  assert.ok(gmSvg.includes('Manchester Ship Canal'), 'Manchester Ship Canal rendered');
  assert.ok(gmSvg.includes('River Irwell'), 'River Irwell rendered');
  assert.ok(gmSvg.includes('River Mersey'), 'River Mersey rendered');
  assert.ok(gmSvg.includes('†</tspan>'), 'Greater Manchester restricted-call daggers rendered');
  assert.ok(gmSvg.includes('Reddish South'), 'Saturday parliamentary stop Reddish South depicted');
  assert.ok(gmSvg.includes('Exchange Square'), 'Second City Crossing stop Exchange Square depicted');
  for (const s of Object.values(gm.stations)) {
    for (const b of s.badges || []) {
      assert.ok(b !== 'rail' && b !== 'subway', `greater-manchester station ${s.id} should not carry redundant ${b} badge`);
    }
  }
  assert.ok(!gmSvg.includes('National Rail connection'), 'greater-manchester legend omits redundant National Rail icon');
  assert.ok(!gmSvg.includes('Subway connection'), 'greater-manchester legend omits redundant Subway icon');
  assertNoMicroKinks(gmSvg, 'greater-manchester');

  // 8. Verify Tyne-Wear-Tees 2050 Vision roundtrip, triple-line Tram-Train, pastel-cored 2050 tracks & Beck geometry
  const twt2050Raw = JSON.parse(fs.readFileSync(path.join(__dirname, 'web/tyne-wear-tees-2050.json'), 'utf8'));
  const twt2050 = Schema.validateProject(Schema.cloneProject(twt2050Raw));
  const twt2050Ser = Schema.serializeFiles(twt2050);
  const twt2050Rebuilt = Schema.parseProject(
    twt2050.title,
    twt2050Ser.csv,
    twt2050Ser.routes,
    twt2050Ser.links,
    twt2050
  );
  assert.deepEqual(twt2050Rebuilt.stations, twt2050.stations, 'Tyne-Wear-Tees 2050 stations roundtrip cleanly');
  assert.deepEqual(twt2050Rebuilt.routes, twt2050.routes, 'Tyne-Wear-Tees 2050 routes roundtrip cleanly');
  assert.deepEqual(twt2050Rebuilt.links, twt2050.links, 'Tyne-Wear-Tees 2050 links roundtrip cleanly');

  const twt2050Svg = makeMap(twt2050, { proposals: true, water: true });
  assert.equal(twt2050.lines.TT.style, 'triple', 'Tram-Train line uses TfL triple-line style');
  assert.ok(twt2050Svg.includes('Tram-train / street-running'), 'Tram-train triple-line legend symbol rendered');
  assert.ok(twt2050Svg.includes('2050 Vision built-out corridor'), '2050 Vision pastel-cored legend symbol rendered');
  assert.ok(
    twt2050.stations['teesside-airport'] &&
      !twt2050.stations['teesside-airport'].closed &&
      twt2050.stations['teesside-airport'].badges?.includes('airport') &&
      twt2050.stations['teesport-parkway'] &&
      !twt2050.stations['british-steel-redcar'],
    'Teesside Airport (+ airport badge) and Teesport Parkway (renamed British Steel Redcar) are open in 2050'
  );
  for (const mustExist of [
    'ponteland',
    'cobalt',
    'silverlink',
    'westgate',
    'benwell',
    'scotswood',
    'team-valley',
    'lamesley',
    'gilsland',
    'penshaw',
    'shincliffe',
    'ferryhill',
    'west-cornforth',
    'sedgefield-parkway',
    'stillington',
    'easington',
    'horden-and-peterlee',
    'port-clarence',
    'seal-sands-nature-reserve',
    'middlehaven',
    'teesport-parkway',
    'nunthorpe-parkway',
    'brotton',
    'skinningrove',
    'loftus',
    'boulby',
    'garsdale',
    'eastgate',
  ]) {
    assert.ok(twt2050.stations[mustExist], `2050 Vision station ${mustExist} is present`);
  }
  assert.ok(!twt2050.stations['doxford-park'] && !twt2050.stations['hetton-le-hole'], 'Doxford Park and Hetton-le-Hole omitted per Penshaw decision');
  for (const s of Object.values(twt2050.stations)) {
    for (const b of s.badges || []) {
      assert.ok(b !== 'rail' && b !== 'subway', `tyne-wear-tees-2050 station ${s.id} should not carry redundant ${b} badge`);
    }
  }
  assertNoMicroKinks(twt2050Svg, 'tyne-wear-tees-2050');

  const trunkMerge = Schema.parseProject(
    'Trunk Merge',
    'station_id,name,x,y,kind,label\na,A,100,200,auto,S\nb,B,200,200,ring,S\nc,C,300,200,auto,S\nd,D,400,200,auto,S\ne,E,140,140,auto,W\n',
    'Main | #1665ab | open : a > b > c > d\nBranch | #c8102e | limited : e > b > c',
    ''
  );
  const trunkSvg = makeMap(trunkMerge, true);
  assertNoMicroKinks(trunkSvg, 'trunk-merge');
  assert.ok(trunkSvg.includes('M100.0,200.0 L400.0,200.0'), 'Straight main trunk keeps zero-kink centerline');

  // 9. Verify OKC–Norman Present & 2060 Vision roundtrips, BRT lane-stripe, muted freight & Garbutt pecked-rail proposals
  for (const [slug, label] of [
    ['okc-norman', 'OKC-Norman Present'],
    ['okc-norman-2060', 'OKC-Norman 2060 Vision'],
  ]) {
    const okcRaw = JSON.parse(fs.readFileSync(path.join(__dirname, `web/${slug}.json`), 'utf8'));
    const okc = Schema.validateProject(Schema.cloneProject(okcRaw));
    const okcSer = Schema.serializeFiles(okc);
    const okcRebuilt = Schema.parseProject(okc.title, okcSer.csv, okcSer.routes, okcSer.links, okc);
    assert.deepEqual(okcRebuilt.stations, okc.stations, `${label} stations roundtrip cleanly`);
    assert.deepEqual(okcRebuilt.routes, okc.routes, `${label} routes roundtrip cleanly`);
    assert.deepEqual(okcRebuilt.links, okc.links, `${label} links roundtrip cleanly`);

    const okcSvg = makeMap(okc, { proposals: true, water: true });
    assert.equal(okc.lines.BNW.style, 'brt', `${label} RAPID NW uses BRT roadway lane-stripe style`);
    assert.equal(okc.lines.BNSF.style, 'freight', `${label} BNSF uses muted freight style`);
    assert.equal(okc.lines.UP.style, 'freight', `${label} UP uses muted freight style`);
    assert.equal(okc.lines.SLWC.style, 'freight', `${label} SLWC uses muted freight style`);
    assert.equal(okc.lines.AOK.style, 'freight', `${label} AOK uses muted freight style`);
    assert.ok(okcSvg.includes('Bus Rapid Transit'), `${label} renders BRT legend symbol`);
    assert.ok(okcSvg.includes('Active freight railroad'), `${label} renders freight legend symbol`);
    assert.ok(okcSvg.includes('Oklahoma River'), `${label} renders Oklahoma River`);
    assert.ok(okcSvg.includes('Canadian River'), `${label} renders Canadian River`);
    for (const keyStop of [
      'guthrie', 'edmond', 'santa-fe-depot', 'santa-fe-hub', 'moore', 'norman', 'norman-transit-center',
      'w-main-24th-nw', 'noble', 'purcell', 'el-reno', 'yukon', 'chickasha', 'midwest-city',
      'tinker-afb', 'choctaw', 'luther', 'jones', 'transit-center', 'transit-center-south',
      'scissortail-park', 'myriad-gardens', 'automobile-alley', 'midtown', 'east-bricktown', 'ballpark',
    ]) {
      assert.ok(okc.stations[keyStop], `${label} includes ${keyStop}`);
    }
    assertNoMicroKinks(okcSvg, slug);
    // Razor-straight N–S spine: BNSF stays in middle lane with zero Edmond/OU/central S-jog
    assert.ok(okcSvg.includes('M1474.7,45.0 L1474.7,1790.0'), `${label} BNSF runs razor-straight top-to-bottom`);
    assert.ok(okcSvg.includes('M1485.3,954.0 L1485.3,1790.0'), `${label} Heartland Flyer runs razor-straight south`);
    assert.ok(okcSvg.includes('M1464.1,215.0 L1464.1,1555.0'), `${label} ONE Transit N–S Commuter Rail runs razor-straight on west lane`);
    assert.ok(
      okc.links.some(([a, b, k]) => a === 'transit-center' && b === 'transit-center-south' && k === 'internal'),
      `${label} Transit Center uses dedicated O–O complex separating terminating RAPID NW BRT`
    );
    assert.ok(
      okc.routes.some(r => r.line === 'AOK' && r.skip.includes('tinker-afb')),
      `${label} AOK freight passes through Tinker AFB without drawing a phantom freight station`
    );
  }
  const okc2060 = JSON.parse(fs.readFileSync(path.join(__dirname, 'web/okc-norman-2060.json'), 'utf8'));
  assert.equal(okc2060.lines.NBRT.style, 'brt', 'OKC-Norman 2060 includes Go Norman Main–Campus Rapid BRT');
  for (const norman2060Stop of ['max-westheimer-airport', 'ou-campus-campus-corner', 'ou-research-campus']) {
    assert.ok(okc2060.stations[norman2060Stop], `OKC-Norman 2060 includes ${norman2060Stop}`);
  }

  // 10. Verify OKC–Norman Historic Past (Option B Tiered Hybrid) roundtrip & Beck geometry
  const okcPastRaw = JSON.parse(fs.readFileSync(path.join(__dirname, 'web/okc-norman-past.json'), 'utf8'));
  const okcPast = Schema.validateProject(Schema.cloneProject(okcPastRaw));
  const okcPastSer = Schema.serializeFiles(okcPast);
  const okcPastRebuilt = Schema.parseProject(okcPast.title, okcPastSer.csv, okcPastSer.routes, okcPastSer.links, okcPast);
  assert.deepEqual(okcPastRebuilt.stations, okcPast.stations, 'OKC-Norman Past stations roundtrip cleanly');
  assert.deepEqual(okcPastRebuilt.routes, okcPast.routes, 'OKC-Norman Past routes roundtrip cleanly');
  assert.deepEqual(okcPastRebuilt.links, okcPast.links, 'OKC-Norman Past links roundtrip cleanly');
  const okcPastSvg = makeMap(okcPast, { proposals: true, water: true });
  assert.equal(okcPast.lines.ORY.style, 'double', 'Oklahoma Railway Co. electric interurban uses double rail');
  assert.ok(okcPastSvg.includes('Tier 2 · Intact trail ROW'), 'Tier 2 physical-trace label rendered in key');
  assert.ok(okcPastSvg.includes('Tier 3 · 1940s abandoned'), 'Tier 3 erased historic label rendered in key');
  for (const histStop of [
    'okc-santa-fe-depot', 'okc-union-station', 'okc-interurban-terminal', 'katy-depot-okc',
    'mishak-ory', 'norman-interurban', 'ou-campus-interurban', 'nas-norman-north-base', 'nattc-south-base',
    'lake-overholser', 'putnam-city', 'belle-isle', 'witcher', 'arcadia', 'luther', 'newalla',
    'blanchard', 'cole', 'washington', 'purcell', 'chickasha', 'el-reno',
  ]) {
    assert.ok(okcPast.stations[histStop], `OKC-Norman Past includes ${histStop}`);
  }
  assertNoMicroKinks(okcPastSvg, 'okc-norman-past');

  console.log('All web/schema.js and web/map.js tests passed.');
}

runTests();
