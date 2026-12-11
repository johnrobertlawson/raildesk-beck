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
  assert.ok(twtSvg.includes('stroke-dasharray='), 'Tyne-Wear-Tees piped wye/limited tracks rendered');
  assert.ok(twtSvg.includes('Stillington'), 'Stillington diversionary branch in legend');
  assert.ok(twtSvg.includes('Grand Central'), 'Grand Central route in legend');
  assert.ok(
    twt.stations.nunthorpe && twt.stations.nunthorpe.kind === 'ring' &&
    twt.routes.some(r => r.line === 'DC' && r.status === 'open' && r.stops.at(-1) === 'nunthorpe') &&
    twt.routes.some(r => r.line === 'DC' && r.status === 'limited' && r.stops[0] === 'nunthorpe' && r.stops.at(-1) === 'whitby'),
    'Nunthorpe acts as DC semi-terminus with piped continuation to Whitby'
  );
  assert.ok(
    twt.routes.some(r => r.line === 'NL' && r.status === 'proposal' && r.stops.includes('newbiggin-by-the-sea')),
    'Northumberland Line Phase 2 proposal to Woodhorn & Newbiggin-by-the-Sea included'
  );
  assert.ok(!twt.stations.ferryhill, 'Ferryhill is not depicted as a station');
  assert.ok(
    twt.stations['manors-metro'] && twt.stations['manors-metro'].name === 'Manors (Metro)',
    'Manors (Metro) interchange port is named'
  );
  // Multi-track arrow termini (Carlisle: TV+DC, York: EC+GC+NY) draw compact chevron per lane
  assert.ok(twtSvg.includes('M -8.8 -3.4 L 0.5 0 L -8.8 3.4'), 'Multi-track continuation arrows draw per-lane chevrons');
  // Corner tick at Gateshead (1265,775) should anchor onto the rounded corner curve (~1271.25,768.75), not raw vertex
  assert.ok(!twtSvg.includes('x1="1265.00" y1="775.00"'), 'Corner tick anchors to rounded curve midpoint');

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
