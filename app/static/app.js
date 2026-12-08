// The map app's page (layer 3, issue #37). It only draws results/app/network.json: every number
// comes from src/evac/ through experiments/export_app_data.py. This file maps those numbers to
// colours, widths and positions on screen, and runs the animation clock; it computes no flows,
// cuts or routes (D7). This is the "Rate (layer 1)" view; timeline.js draws the "Over time
// (layer 2)" view (issue #47) on the same map, with the clock and overlay below.

const BASEMAPS = {
  // OpenFreeMap: free vector tiles from OpenStreetMap data, no API key. The style carries its own
  // attribution (OpenFreeMap, OpenMapTiles, OpenStreetMap), which MapLibre shows bottom right.
  dark: "https://tiles.openfreemap.org/styles/dark",
  light: "https://tiles.openfreemap.org/styles/positron",
};

const COLORS = {
  empty: [120, 126, 145, 110],
  low: [70, 130, 255],
  mid: [255, 214, 60],
  full: [255, 120, 30],
  cut: [255, 40, 120],
  car: [255, 236, 90], // on the dark map
  carOnLight: [30, 30, 60],
  exit: [40, 220, 130],
  home: [150, 200, 255],
};

const state = {
  data: null,
  trips: [],
  visible: { roads: true, cut: true, cars: true, exits: true, homes: true },
  playing: true,
  speed: 1,
  clock: 0, // display seconds since the start
  loopStart: 0,
  period: 8,
  basemap: "dark",
  view: "rate", // "rate" (this file) or "time" (timeline.js)
};

const map = new maplibregl.Map({
  container: "map",
  style: BASEMAPS.dark,
  center: [-118.53, 34.05],
  zoom: 13,
  attributionControl: { compact: false },
});
map.addControl(new maplibregl.NavigationControl(), "top-right");
map.addControl(new maplibregl.ScaleControl({ unit: "metric" }), "bottom-right");

const overlay = new deck.MapboxOverlay({ interleaved: false, layers: [], getTooltip: tooltip });
map.addControl(overlay);

const number = (n) => n.toLocaleString("en-US");

function mix(a, b, t) {
  return a.map((x, i) => Math.round(x + (b[i] - x) * t));
}

// Colour ramp over flow / capacity: blue when a road is lightly used, orange when full.
function roadColor(road) {
  if (road.flow === 0) return COLORS.empty;
  const share = road.flow / road.capacity;
  const rgb = share < 0.5 ? mix(COLORS.low, COLORS.mid, share * 2) : mix(COLORS.mid, COLORS.full, share * 2 - 1);
  return [...rgb, 230];
}

function tooltip(info) {
  if (state.view === "time") return Timeline.tooltip(info);
  const { object, layer } = info;
  if (!object) return null;
  if (layer.id === "roads" || layer.id === "cut") {
    const name = object.name || object.highway || "Unnamed road";
    const cut = object.min_cut ? "<br><b>On the minimum cut (bottleneck)</b>" : "";
    return {
      html: `<b>${name}</b><br>Flow ${number(object.flow)} of ${number(object.capacity)} cars/hour${cut}`,
    };
  }
  if (layer.id === "cars") {
    const p = object.route;
    return { html: `Route carrying <b>${number(p.cars_per_hour)}</b> cars/hour<br>${p.roads.length} road(s), home ${p.home} to exit ${p.exit}` };
  }
  if (layer.id === "exits") return { html: `<b>Exit</b> ${object.node}<br>${number(object.cars_per_hour)} cars/hour out` };
  if (layer.id === "homes") return { html: `<b>Home intersection</b> ${object.node}<br>${number(object.cars_per_hour)} cars/hour sent` };
  return null;
}

// Each route sends its dots out at the offsets the export chose, once per period. To loop without
// a jump, the clock runs over one period after every dot that started earlier has arrived, and
// each dot is repeated once per period back to time 0.
function buildTrips(data) {
  const { period_seconds: period } = data.meta.animation;
  const longest = Math.max(...data.paths.map((p) => p.timestamps[p.timestamps.length - 1]));
  const repeats = Math.ceil(longest / period);
  const trips = [];
  for (const route of data.paths) {
    for (let m = 0; m <= repeats; m++) {
      for (const offset of route.car_offsets) {
        const start = offset + m * period;
        trips.push({ route, path: route.path, timestamps: route.timestamps.map((x) => x + start) });
      }
    }
  }
  state.period = period;
  state.loopStart = repeats * period;
  return trips;
}

function layers() {
  const { data, visible } = state;
  if (!data) return [];
  const time = state.loopStart + (state.clock % state.period);
  const cutRoads = data.roads.filter((r) => r.min_cut);
  return [
    new deck.PathLayer({
      id: "roads",
      data: data.roads,
      visible: visible.roads,
      getPath: (r) => r.path,
      getColor: roadColor,
      getWidth: (r) => (r.flow > 0 ? 2 + r.capacity / 800 : 1 + r.capacity / 1600),
      widthUnits: "pixels",
      capRounded: true,
      jointRounded: true,
      pickable: true,
      autoHighlight: true,
    }),
    new deck.PathLayer({
      id: "cut-glow",
      data: cutRoads,
      visible: visible.cut,
      getPath: (r) => r.path,
      getColor: [...COLORS.cut, 70],
      getWidth: 16,
      widthUnits: "pixels",
      capRounded: true,
      jointRounded: true,
    }),
    new deck.PathLayer({
      id: "cut",
      data: cutRoads,
      visible: visible.cut,
      getPath: (r) => r.path,
      getColor: [...COLORS.cut, 255],
      getWidth: 5,
      widthUnits: "pixels",
      capRounded: true,
      jointRounded: true,
      pickable: true,
    }),
    new deck.ScatterplotLayer({
      id: "homes",
      data: data.homes,
      visible: visible.homes,
      getPosition: (h) => h.position,
      getRadius: (h) => (h.cars_per_hour > 0 ? 4 : 2),
      radiusUnits: "pixels",
      getFillColor: (h) => [...COLORS.home, h.cars_per_hour > 0 ? 255 : 120],
      stroked: true,
      getLineColor: (h) => (h.cars_per_hour > 0 ? [255, 255, 255, 230] : [0, 0, 0, 0]),
      lineWidthUnits: "pixels",
      getLineWidth: 1,
      pickable: true,
    }),
    new deck.TripsLayer({
      id: "cars",
      data: state.trips,
      visible: visible.cars,
      getPath: (d) => d.path,
      getTimestamps: (d) => d.timestamps,
      getColor: state.basemap === "dark" ? COLORS.car : COLORS.carOnLight,
      updateTriggers: { getColor: state.basemap },
      widthUnits: "pixels",
      getWidth: 6,
      capRounded: true,
      jointRounded: true,
      fadeTrail: true,
      trailLength: 0.7,
      currentTime: time,
      pickable: true,
    }),
    new deck.ScatterplotLayer({
      id: "exits",
      data: data.exits,
      visible: visible.exits,
      getPosition: (x) => x.position,
      getRadius: (x) => 3 + Math.sqrt(x.cars_per_hour) / 20,
      radiusUnits: "pixels",
      getFillColor: [...COLORS.exit, 230],
      stroked: true,
      getLineColor: [255, 255, 255, 255],
      lineWidthUnits: "pixels",
      getLineWidth: 2,
      pickable: true,
    }),
  ];
}

function render() {
  overlay.setProps({ layers: state.view === "time" ? Timeline.layers() : layers() });
}

let last = performance.now();
function tick(now) {
  if (state.playing) state.clock += ((now - last) / 1000) * state.speed;
  if (state.view === "time") Timeline.advance((now - last) / 1000);
  last = now;
  render();
  requestAnimationFrame(tick);
}

function showStats(meta) {
  document.getElementById("stat-flow").textContent = `${number(meta.max_flow)} cars/h`;
  document.getElementById("stat-cut").textContent = `${meta.min_cut_roads} (${number(meta.min_cut_capacity)} cars/h)`;
  document.getElementById("stat-paths").textContent = `${meta.paths}` + (meta.cycles_removed ? ` (+${meta.cycles_removed} cycles)` : "");
  document.getElementById("stat-roads").textContent = `${number(meta.roads_with_flow)} of ${number(meta.roads)}`;
  document.getElementById("count-homes").textContent = number(meta.homes);
  document.getElementById("count-exits").textContent = number(meta.exits);
  document.getElementById("legend-car").textContent = `Moving dot: about ${meta.animation.cars_per_dot} cars/hour on a route`;
}

function fitTo(data) {
  let [w, s, e, n] = [180, 90, -180, -90];
  for (const r of data.roads) {
    for (const [x, y] of r.path) {
      w = Math.min(w, x); e = Math.max(e, x); s = Math.min(s, y); n = Math.max(n, y);
    }
  }
  map.fitBounds([[w, s], [e, n]], { padding: { top: 40, bottom: 40, left: 340, right: 40 }, duration: 0 });
}

function wireControls() {
  for (const box of document.querySelectorAll("#toggles input")) {
    box.addEventListener("change", () => { state.visible[box.dataset.layer] = box.checked; });
  }
  const play = document.getElementById("play");
  play.addEventListener("click", () => {
    state.playing = !state.playing;
    play.textContent = state.playing ? "Pause" : "Play";
  });
  document.getElementById("speed").addEventListener("input", (e) => { state.speed = Number(e.target.value); });
  for (const basemap of document.querySelectorAll(".basemap")) {
    basemap.addEventListener("click", () => {
      state.basemap = state.basemap === "dark" ? "light" : "dark";
      map.setStyle(BASEMAPS[state.basemap]);
      for (const button of document.querySelectorAll(".basemap")) {
        button.textContent = state.basemap === "dark" ? "Light map" : "Dark map";
      }
      const car = state.basemap === "dark" ? COLORS.car : COLORS.carOnLight;
      for (const swatch of document.querySelectorAll(".swatch.car")) {
        swatch.style.background = `rgb(${car.join(",")})`;
      }
    });
  }
  for (const tab of document.querySelectorAll("#views button")) {
    tab.addEventListener("click", () => setView(tab.dataset.view));
  }
}

// Switch between the layer 1 view (this file) and the layer 2 view over time (timeline.js).
function setView(view) {
  state.view = view;
  for (const tab of document.querySelectorAll("#views button")) {
    tab.setAttribute("aria-selected", String(tab.dataset.view === view));
  }
  document.getElementById("view-rate").hidden = view !== "rate";
  document.getElementById("view-time").hidden = view !== "time";
  document.getElementById("timebar").hidden = view !== "time";
  document.getElementById("tl-top").hidden = view !== "time";
  if (view === "time") Timeline.show();
}

async function main() {
  const response = await fetch("/api/network");
  state.data = await response.json();
  state.trips = buildTrips(state.data);
  showStats(state.data.meta);
  wireControls();
  fitTo(state.data);
  requestAnimationFrame(tick);
  // ?view=time&scenario=east_calm&solver=edmonds_karp&t=600 opens the layer 2 view there;
  // &basemap=light starts on the light base map (used for the report's screenshot).
  const query = new URLSearchParams(location.search);
  if (query.get("basemap") === "light") document.querySelector(".basemap")?.click();
  if (query.get("view") === "time") setView("time");
}

main();
