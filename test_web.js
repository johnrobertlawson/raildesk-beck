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
  assert.ok(twtSvg.includes('†</tspan>'), 'Tyne-Wear-Tees limited service daggers rendered');
  assert.ok(twtSvg.includes('stroke-dasharray='), 'Tyne-Wear-Tees piped/dashed tracks rendered');
  assert.ok(!twt.lines.ST && !twtSvg.includes('Stillington'), 'Stillington diversionary branch removed');
  assert.ok(!twt.routes.some(r => r.line === 'NY' && r.status === 'limited'), 'Darlington–Yarm diversionary chord removed');
  assert.ok(twtSvg.includes('Grand Central'), 'Grand Central route in legend');
  assert.ok(twtSvg.includes('TransPennine Express'), 'TransPennine Express branded in legend');
  assert.equal(twt.lines.NY.color, '#c2185b', 'TransPennine Express uses distinct magenta/cerise hue');
  assert.ok(twtSvg.includes('North Yorkshire Moors Railway'), 'NYMR heritage line rendered');
  assert.ok(twtSvg.includes('Wensleydale Railway'), 'Wensleydale Railway heritage line rendered');
  assert.ok(twt.stations.wetheral, 'Wetheral stop on Tyne Valley included');
  assert.ok(
    twt.stations.nunthorpe && twt.stations.nunthorpe.kind === 'ring' &&
    twt.stations['nunthorpe-esk'] && twt.stations.nunthorpe.y === twt.stations['nunthorpe-esk'].y &&
    twt.links.some(([a, b, k]) => ((a === 'nunthorpe' && b === 'nunthorpe-esk') || (a === 'nunthorpe-esk' && b === 'nunthorpe')) && k === 'internal') &&
    twt.routes.some(r => r.line === 'DC' && r.status === 'open' && r.stops.at(-1) === 'nunthorpe') &&
    twt.routes.some(r => r.line === 'DC' && r.status === 'limited' && r.stops.includes('nunthorpe-esk') && r.stops.at(-1) === 'whitby' && r.stops.slice(r.stops.indexOf('nunthorpe-esk')).filter(s => twt.stations[s].kind !== 'via').length === 14),
    'Nunthorpe acts as horizontal linked O-O semi-terminus with piped continuation straight through all 14 Esk Valley stops to Whitby'
  );
  assert.ok(
    twt.stations['newcastle-tyne'] &&
    twt.links.some(([a, b, k]) => a === 'central-station' && b === 'newcastle-tyne' && k === 'internal') &&
    twt.links.some(([a, b, k]) => a === 'newcastle-tyne' && b === 'newcastle' && k === 'internal'),
    'Newcastle / Central Station renders as a 3-O linked complex'
  );
  assert.ok(
    twt.stations['eaglescliffe-south'] &&
    twt.links.some(([a, b, k]) => a === 'eaglescliffe' && b === 'eaglescliffe-south' && k === 'internal') &&
    twt.stations['middlesbrough-esk'] &&
    twt.links.some(([a, b, k]) => a === 'middlesbrough' && b === 'middlesbrough-esk' && k === 'internal'),
    'Eaglescliffe and Middlesbrough use 2-O linked complexes'
  );
  assert.ok(
    twt.stations['northallerton-west'] &&
    twt.links.some(([a, b, k]) => a === 'northallerton' && b === 'northallerton-west' && k === 'walk'),
    'Wensleydale Railway terminates at Northallerton West with a walking interchange to Northallerton'
  );
  // Walk link at Northallerton must NOT suppress its multi-track O-O dumbbell across EC + GC + NY
  const northallertonRings = [...twtSvg.matchAll(/<circle cx="([\d.]+)" cy="1570\.00" r="[\d.]+" fill="#ffffff"\/>/g)]
    .map(m => parseFloat(m[1]))
    .filter(cx => cx >= 760 && cx <= 800);
  assert.ok(
    northallertonRings.length >= 2 && Math.max(...northallertonRings) - Math.min(...northallertonRings) > 8,
    `Northallerton should render a multi-track O-O dumbbell spanning EC/GC/NY despite its walk link (got circles at x=${northallertonRings.join(',')})`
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
  assert.equal(twt.orientation, 'portrait', 'Tyne-Wear-Tees uses portrait A3 orientation');
  assert.ok(
    twt.routes.some(r => r.line === 'NL' && r.status === 'proposal' && r.stops.includes('newbiggin-by-the-sea')),
    'Northumberland Line Phase 2 proposal to Woodhorn & Newbiggin-by-the-Sea included'
  );
  assert.ok(!twt.stations.ferryhill, 'Ferryhill is not depicted as a station');
  assert.ok(
    twt.stations['manors-metro'] && twt.stations['manors-metro'].name === 'Manors (Metro)',
    'Manors (Metro) interchange port is named'
  );
  // Uniform full-size continuation arrows across single- and multi-track termini
  assert.ok(twtSvg.includes('M -13.5 -8.2 L 0.5 0 L -13.5 8.2'), 'Uniform full-size continuation arrows rendered');
  assert.ok(!twtSvg.includes('M -8.8 -3.4 L 0.5 0 L -8.8 3.4'), 'Legacy small multi-track arrows removed');
  // Corner tick at Gateshead (705,775) should anchor onto the rounded corner curve, not raw vertex
  assert.ok(!twtSvg.includes('x1="705.00" y1="775.00"'), 'Corner tick anchors to rounded curve midpoint');

  // 6. Regression guard: no micro-kink fillets on straight trunks in curated maps or synthetic branch merges
  const assertNoMicroKinks = (svgText, label) => {
    const routesBlock = svgText.match(/<g id="routes">([\s\S]*?)<\/g>/)[1];
    const paths = [...routesBlock.matchAll(/<path d="([^"]+)"/g)].map(m => m[1]);
    for (const d of paths) {
      const cmds = [...d.matchAll(/([MLQ])\s*([-\d.]+),([-\d.]+)(?:\s+([-\d.]+),([-\d.]+))?/g)];
      for (let i = 1; i < cmds.length; i++) {
        if (cmds[i][1] !== 'Q') continue;
        const prev = cmds[i - 1];
        const px = parseFloat(prev[prev[1] === 'Q' ? 4 : 2]);
        const py = parseFloat(prev[prev[1] === 'Q' ? 5 : 3]);
        const qx = parseFloat(cmds[i][2]);
        const qy = parseFloat(cmds[i][3]);
        const cx = parseFloat(cmds[i][4]);
        const cy = parseFloat(cmds[i][5]);
        assert.ok(
          Math.hypot(qx - px, qy - py) >= 4.5 && Math.hypot(cx - qx, cy - qy) >= 4.5,
          `Micro-kink detected in ${label}: (${px},${py}) Q(${qx},${qy}) (${cx},${cy})`
        );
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

  const trunkMerge = Schema.parseProject(
    'Trunk Merge',
    'station_id,name,x,y,kind,label\na,A,100,200,auto,S\nb,B,200,200,ring,S\nc,C,300,200,auto,S\nd,D,400,200,auto,S\ne,E,140,140,auto,W\n',
    'Main | #1665ab | open : a > b > c > d\nBranch | #c8102e | limited : e > b > c',
    ''
  );
  const trunkSvg = makeMap(trunkMerge, true);
  assertNoMicroKinks(trunkSvg, 'trunk-merge');
  assert.ok(trunkSvg.includes('M100.0,200.0 L400.0,200.0'), 'Straight main trunk keeps zero-kink centerline');

  console.log('All web/schema.js and web/map.js tests passed.');
}

runTests();
