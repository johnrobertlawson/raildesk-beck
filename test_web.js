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

  console.log('All web/schema.js and web/map.js tests passed.');
}

runTests();
