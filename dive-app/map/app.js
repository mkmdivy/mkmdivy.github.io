{
const $ = id => document.getElementById(id);
const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const fmt = n => Number(n).toLocaleString('en');
const MONTHS = ['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec'];
const KIND = {wreck:'Wreck', reef:'Reef', marine_protected_area:'Marine protected area', dive_site:'Dive site'};
const WATER = ['Sea diving', 'Fresh water or unclear', 'No spots found nearby'];
const css = getComputedStyle(document.documentElement);
const COL = {coral: css.getPropertyValue('--coral').trim(), cyan: css.getPropertyValue('--cyan').trim(),
  land: css.getPropertyValue('--land').trim(), landline: css.getPropertyValue('--landline').trim()};

let C = [], S = [], sel = null;
const tiles = {};
const map = L.map('map', {worldCopyJump: true, minZoom: 2, maxZoom: 13, zoomControl: true, attributionControl: true, preferCanvas: true})
  .setView([20, 20], 3);
map.attributionControl.setPrefix(false).addAttribution('Land: Natural Earth · Centres: Overture Maps · Spots: iNaturalist');
const canvas = L.canvas({padding: 0.3});
const dotLayer = L.layerGroup().addTo(map);
const selLayer = L.layerGroup().addTo(map);

async function getJSON(url, label) {
  const r = await fetch(url);
  if (!r.ok) throw new Error(url + ' ' + r.status);
  const reader = r.body.getReader(); const parts = []; let got = 0;
  for (;;) {
    const {done, value} = await reader.read();
    if (done) break;
    parts.push(value); got += value.length;
    if (label) $('load').textContent = `Loading ${label}… ${(got / 1e6).toFixed(1)} MB`;
  }
  return JSON.parse(new TextDecoder().decode(await new Blob(parts).arrayBuffer()));
}
const tileKey = (lat, lon) => `${Math.floor(lat / 30)}_${Math.floor(lon / 30)}`;
async function tile(lat, lon) {
  const k = tileKey(lat, lon);
  return tiles[k] ??= getJSON(`data/t/${k}.json`);
}

function draw() {
  dotLayer.clearLayers();
  const b = map.getBounds().pad(0.1), z = map.getZoom();
  const cap = z < 4 ? 1800 : z < 6 ? 2500 : 4000;
  const inView = (lat, lon) => b.contains([lat, lon]) || b.contains([lat, lon + 360]) || b.contains([lat, lon - 360]);
  const seaOnly = $('seaOnly').checked;
  if ($('showS').checked) {
    const vis = [];
    for (let i = 0; i < S.length; i++) { const s = S[i]; if ((!seaOnly || s[4]) && inView(s[0], s[1])) vis.push(i); }
    vis.sort((a, b) => S[b][2] - S[a][2]);
    for (const i of vis.slice(0, cap)) {
      const s = S[i];
      L.circleMarker([s[0], s[1]], {renderer: canvas, radius: Math.min(9, 2 + Math.sqrt(s[2]) / 3) + (z > 8 ? 2 : 0),
        stroke: false, fillColor: COL.cyan, fillOpacity: 0.75}).on('click', () => pickSpot(i)).addTo(dotLayer);
    }
  }
  if ($('showC').checked) {
    const vis = [];
    for (let i = 0; i < C.length; i++) { const c = C[i]; if ((!seaOnly || c[3] === 0) && inView(c[0], c[1])) vis.push(i); }
    vis.sort((a, b) => C[b][4] - C[a][4]);
    for (const i of vis.slice(0, cap)) {
      const c = C[i];
      L.circleMarker([c[0], c[1]], {renderer: canvas, radius: z > 8 ? 7 : z > 5 ? 5 : 3.5, color: '#fff', weight: z > 5 ? 1.5 : 0.8,
        fillColor: COL.coral, fillOpacity: 1}).on('click', () => pickCentre(i)).addTo(dotLayer);
    }
  }
}

function bearing(a, b) {
  const dy = b[0] - a[0], dx = (b[1] - a[1]) * Math.cos(a[0] * Math.PI / 180);
  return ['N','NE','E','SE','S','SW','W','NW'][Math.round(((Math.atan2(dx, dy) * 180 / Math.PI) + 360) % 360 / 45) % 8];
}
const spotName = (i, from) => S[i][5] || (from ? `Spot ${bearing(from, S[i])} of centre` : `Dive spot ${S[i][0].toFixed(3)}, ${S[i][1].toFixed(3)}`);
const species = l => `<div class="chips">${l.map(([sci, com]) => `<span>${esc(com || sci)}${com ? ` <i>${esc(sci)}</i>` : ''}</span>`).join('')}</div>`;

async function pickCentre(i, fly) {
  sel = ['c', i];
  const c = C[i];
  $('panel').innerHTML = `<h2>${esc(c[2])}</h2><p class="sub">Loading…</p>`;
  const d = (await tile(c[0], c[1])).c[i];
  if (sel[0] !== 'c' || sel[1] !== i) return;
  selLayer.clearLayers();
  const pts = [[c[0], c[1]]];
  for (const [si, km, share] of d.spots) {
    const s = S[si];
    L.polyline([[c[0], c[1]], [s[0], s[1]]], {color: COL.coral, weight: 1 + share * 8, opacity: 0.85, interactive: false}).addTo(selLayer);
    L.circleMarker([s[0], s[1]], {radius: 6 + share * 20, color: '#fff', weight: 2, fillColor: COL.cyan, fillOpacity: 0.9})
      .bindTooltip(spotName(si)).on('click', () => pickSpot(si)).addTo(selLayer);
    pts.push([s[0], s[1]]);
  }
  L.circleMarker([c[0], c[1]], {radius: 9, color: '#fff', weight: 3, fillColor: COL.coral, fillOpacity: 1}).addTo(selLayer);
  if (fly !== false) pts.length > 1 ? map.flyToBounds(pts, {padding: [50, 50], maxZoom: 12, duration: 0.8}) : map.flyTo([c[0], c[1]], 11, {duration: 0.8});
  const max = Math.max(...d.spots.map(s => s[2]), 0.01);
  const where = [d.loc, c[5]].filter(Boolean).join(', ');
  $('panel').innerHTML = `
    <h2>${esc(c[2])}</h2>
    <p class="sub">${esc(where)}${d.cat ? ' · ' + esc(d.cat.replaceAll('_', ' ')) : ''}</p>
    ${d.web ? `<p><a href="${esc(d.web)}" target="_blank" rel="noopener">${esc(d.web.replace(/^https?:\/\/(www\.)?/, '').replace(/\/$/, ''))}</a></p>` : ''}
    ${d.tel ? `<p>Phone: ${esc(d.tel)}</p>` : ''}
    <div class="stats"><div><b>${d.spots.length}</b><span>likely spots</span></div>
      <div><b>${fmt(d.spots.reduce((a, s) => a + S[s[0]][2], 0))}</b><span>dives logged there</span></div>
      <div><b>${esc(WATER[c[3]].split(' ')[0])}</b><span>${esc(WATER[c[3]])}</span></div></div>
    <h3>Where it most likely dives</h3>
    ${d.spots.length ? `<ul class="rows">${d.spots.map(([si, km, share]) => `<li><button data-s="${si}"><span>${esc(spotName(si, c))}</span><b>${Math.round(share * 100)}%</b>
      <small>${km} km away · ${fmt(S[si][2])} dives logged · ${fmt(S[si][3])} species</small><span class="bar" style="width:${share / max * 100}%"></span></button></li>`).join('')}</ul>`
      : '<p class="sub">No diver activity logged within 25 km.</p>'}
    ${d.named.length ? `<h3>Named wrecks and reefs within 25 km</h3><ul class="plain">${d.named.map(([n, k, km]) => `<li>${esc(n)} <small>${esc(KIND[k] || k)} · ${km} km</small></li>`).join('')}</ul>` : ''}
    ${d.life.length ? `<h3>Marine life you can expect</h3>${species(d.life)}` : ''}
    <p class="note">Spots are estimated from where divers log sightings on iNaturalist, within day-boat range and weighted by popularity and distance. They are not this centre's published schedule. Centre listing: ${esc(d.src || 'Overture Maps')}.</p>`;
  bindRows();
}

async function pickSpot(i, fly) {
  sel = ['s', i];
  const s = S[i];
  $('panel').innerHTML = `<h2>${esc(spotName(i))}</h2><p class="sub">Loading…</p>`;
  const d = (await tile(s[0], s[1])).s[i];
  if (sel[0] !== 's' || sel[1] !== i) return;
  selLayer.clearLayers();
  const pts = [[s[0], s[1]]];
  for (const [ci, share] of d.centres) {
    const c = C[ci];
    L.polyline([[s[0], s[1]], [c[0], c[1]]], {color: COL.coral, weight: 1.5, opacity: 0.8, dashArray: '4 4', interactive: false}).addTo(selLayer);
    L.circleMarker([c[0], c[1]], {radius: 7, color: '#fff', weight: 2, fillColor: COL.coral, fillOpacity: 1})
      .bindTooltip(c[2]).on('click', () => pickCentre(ci)).addTo(selLayer);
    pts.push([c[0], c[1]]);
  }
  L.circleMarker([s[0], s[1]], {radius: 11, color: '#fff', weight: 3, fillColor: COL.cyan, fillOpacity: 1}).addTo(selLayer);
  if (fly !== false) pts.length > 1 ? map.flyToBounds(pts, {padding: [50, 50], maxZoom: 12, duration: 0.8}) : map.flyTo([s[0], s[1]], 11, {duration: 0.8});
  const g = Object.entries(d.groups).sort((a, b) => b[1] - a[1]);
  const gmax = g.length ? g[0][1] : 1;
  const GN = {fish:'Fish', shark_ray:'Sharks and rays', nudibranch:'Nudibranchs', cephalopod:'Octopus and squid', coral_anemone:'Corals and anemones',
    echinoderm_star:'Sea stars', echinoderm_urchin:'Sea urchins', cnidaria:'Jellyfish and hydroids', cetacean:'Whales and dolphins', sea_turtle:'Sea turtles', turtle:'Freshwater turtles'};
  $('panel').innerHTML = `
    <h2>${esc(spotName(i))}</h2>
    <p class="sub">${s[4] ? 'Sea' : 'Fresh water or unclear'}${d.site ? ` · nearest named site: ${esc(KIND[d.site.kind] || d.site.kind)}, ${d.site.km} km` : ''}</p>
    <div class="stats"><div><b>${fmt(s[2])}</b><span>dives logged</span></div><div><b>${fmt(d.divers)}</b><span>divers</span></div><div><b>${fmt(s[3])}</b><span>species</span></div></div>
    ${d.months.length ? `<h3>Busiest months</h3><div class="chips">${d.months.map(m => `<span>${MONTHS[m - 1]}</span>`).join('')}</div>` : ''}
    <h3>Most logged species</h3>${species(d.top)}
    <h3>What gets logged here</h3>
    <ul class="rows">${g.map(([k, n]) => `<li><button tabindex="-1"><span>${esc(GN[k] || k)}</span><b>${fmt(n)}</b><span class="bar c" style="width:${n / gmax * 100}%"></span></button></li>`).join('')}</ul>
    <h3>Centres that likely dive here</h3>
    ${d.centres.length ? `<ul class="rows">${d.centres.map(([ci, share, km]) => `<li><button data-c="${ci}"><span>${esc(C[ci][2])}</span><b>${km} km</b>
      <small>${Math.round(share * 100)}% of this centre's estimated dives</small></button></li>`).join('')}</ul>` : '<p class="sub">No dive centre within 25 km in the data.</p>'}
    <p class="note">From research-grade iNaturalist sightings (CC0 metadata). One person logging underwater life here on one day counts as one dive.</p>`;
  bindRows();
}

function bindRows() {
  for (const b of $('panel').querySelectorAll('[data-s]')) b.onclick = () => pickSpot(+b.dataset.s);
  for (const b of $('panel').querySelectorAll('[data-c]')) b.onclick = () => pickCentre(+b.dataset.c);
}

function search() {
  const q = $('q').value.trim().toLowerCase();
  if (q.length < 2) { $('hits').innerHTML = ''; return; }
  const out = [];
  for (let i = 0; i < C.length && out.length < 40; i++) {
    const c = C[i];
    if (c[2].toLowerCase().includes(q) || c[5].toLowerCase() === q) out.push(['c', i, c[2], c[5]]);
  }
  for (let i = 0; i < S.length && out.length < 50; i++) if (S[i][5] && S[i][5].toLowerCase().includes(q)) out.push(['s', i, S[i][5], 'spot']);
  out.sort((a, b) => (b[0] === 'c' ? C[b[1]][4] : 0) - (a[0] === 'c' ? C[a[1]][4] : 0));
  $('hits').innerHTML = out.slice(0, 12).map(([t, i, n, sub]) => `<li><button data-t="${t}" data-i="${i}">${esc(n)}<small>${esc(sub)}</small></button></li>`).join('')
    || '<li><button disabled>No match</button></li>';
  for (const b of $('hits').querySelectorAll('[data-t]')) b.onclick = () => {
    $('hits').innerHTML = ''; $('q').value = b.textContent.replace(/(spot|[A-Z]{2})$/, '');
    b.dataset.t === 'c' ? pickCentre(+b.dataset.i) : pickSpot(+b.dataset.i);
  };
}

async function start() {
  try {
    const landStyle = {renderer: L.canvas(), interactive: false, style: {color: COL.landline, weight: 0.8, fillColor: COL.land, fillOpacity: 1}};
    let landLayer = L.geoJSON(await getJSON('data/land.json', 'world map'), landStyle).addTo(map);
    let fine = null;
    map.on('zoomend', async () => {  // detailed coastline once zoomed in
      if (map.getZoom() < 7 || fine) return;
      fine = getJSON('data/land10.json');
      const layer = L.geoJSON(await fine, landStyle).addTo(map);
      layer.bringToBack(); landLayer.remove(); landLayer = layer;
    });
    C = await getJSON('data/centres.json', 'dive centres');
    S = await getJSON('data/spots.json', 'dive spots');
  } catch (e) { $('load').textContent = 'Could not load the map data: ' + e.message; return; }
  $('load').remove();
  $('nC').textContent = fmt(C.length); $('nS').textContent = fmt(S.length);
  map.on('moveend', draw);
  for (const id of ['showC', 'showS', 'seaOnly']) $(id).onchange = draw;
  $('q').oninput = search;
  $('q').onkeydown = e => { if (e.key === 'Enter') $('hits').querySelector('[data-t]')?.click(); if (e.key === 'Escape') $('hits').innerHTML = ''; };
  draw();
  // open mid-use on a well-known dive town
  const first = C.findIndex(c => c[2] === 'Dahab DiveBuddy');
  if (first >= 0) pickCentre(first);
}
start();
}
