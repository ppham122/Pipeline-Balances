import * as topo from 'topojson-client'; import * as d3 from 'd3'; import fs from 'fs';
const us = JSON.parse(fs.readFileSync('node_modules/us-atlas/counties-10m.json'));
const fc = topo.feature(us, us.objects.counties); const st = topo.feature(us, us.objects.states);
const sname = Object.fromEntries(st.features.map(f => [f.id, f.properties.name]));
const out = fc.features.map(f => ({ fips: f.id, name: f.properties.name, st: sname[f.id.slice(0,2)], c: d3.geoCentroid(f) }));
fs.writeFileSync('counties.json', JSON.stringify(out));
console.log(out.length);
