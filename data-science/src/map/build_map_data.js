// Adds ISO3 codes to Natural Earth 1:110m country shapes (world-atlas, public domain)
// and lists which countries share a border, for the spatial clustering test.
const fs = require("fs");
const path = require("path");
const topojson = require("topojson-client");
const iso = require("i18n-iso-countries");

const world = JSON.parse(fs.readFileSync(require.resolve("world-atlas/countries-110m.json"), "utf8"));
const geoms = world.objects.countries.geometries;
// Shapes with no numeric ISO code in Natural Earth
const BY_NAME = { "Kosovo": "OWID_KOS", "N. Cyprus": null, "Somaliland": null };

geoms.forEach(g => {
  const name = g.properties.name;
  let a3 = g.id ? iso.numericToAlpha3(g.id) : undefined;
  if (name in BY_NAME) a3 = BY_NAME[name];
  g.properties.iso3 = a3 || null;
});

const neighbours = topojson.neighbors(geoms);
const adjacency = {};
geoms.forEach((g, i) => {
  const a = g.properties.iso3;
  if (!a) return;
  const set = new Set(adjacency[a] || []);
  neighbours[i].forEach(j => { const b = geoms[j].properties.iso3; if (b && b !== a) set.add(b); });
  adjacency[a] = [...set].sort();
});

const repo = path.resolve(__dirname, "../../..");
fs.writeFileSync(path.join(repo, "backend/static/world-110m.json"), JSON.stringify(world));
fs.writeFileSync(path.join(repo, "data-science/outputs/adjacency.json"), JSON.stringify(adjacency, null, 0));
const missing = geoms.filter(g => !g.properties.iso3).map(g => g.properties.name);
console.log(`shapes: ${geoms.length}, with ISO3: ${geoms.length - missing.length}, unmatched: ${missing.join(", ")}`);
console.log(`countries with at least one land neighbour: ${Object.values(adjacency).filter(v => v.length).length}`);
