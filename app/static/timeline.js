// The "Over time (layer 2)" view of the map app (issue #47). It draws the evacuation step by step
// from results/app/timeline_<scenario>_<solver>.json, which experiments/export_app_timeline.py
// writes from layer 2's time-expanded max flow, its decomposition into timed routes, its minimum
// cut and E4's fire, all computed in src/evac/. This file only maps those numbers to colours,
// sizes and positions, and runs the playback clock; it computes no flows, cuts, routes or fire
// (D7). One display-only choice: within a step, a car is drawn moving evenly along its road (the
// model only knows the step it enters a road and the step it arrives).
//
// It shares the map, the deck.gl overlay, `state` (with layer 1's roads and their geometry),
// COLORS, mix and number with app.js, which calls Timeline.show, Timeline.advance,
// Timeline.layers and Timeline.tooltip.

const Timeline = (() => {
  const TL = {
    index: [], // results/app/timelines.json
    cache: new Map(), // "scenario/solver" -> prepared timeline
    current: null,
    scenario: null,
    solver: null,
    time: 0, // model seconds since the evacuation order
    playing: false,
    speed: 60, // model seconds per second on screen
    visible: { roads: true, cut: true, cars: true, queues: true, homes: true, exits: true, fire: true },
    started: false,
  };

  const LOOK = {
    queue: [255, 45, 45], // cars held where the road ahead is full
    held: [170, 140, 255], // cars held although the road ahead had room
    closed: [15, 15, 18],
    closedEdge: [255, 110, 20],
    burning: [255, 150, 30],
    burnt: [90, 25, 15],
    driving: [90, 140, 220], // a road with cars on it but none entering this step
    car: [90, 255, 235], // cyan, to stand out from the yellow-to-orange roads
    carOnLight: [0, 120, 140],
    leftBehind: [255, 130, 170], // a home this flow leaves cars at by the horizon
  };

  const $ = (id) => document.getElementById(id);
  const roadById = () => {
    if (!TL.roadIndex) TL.roadIndex = new Map(state.data.roads.map((r) => [r.id, r]));
    return TL.roadIndex;
  };

  // --- Loading ------------------------------------------------------------------------------

  async function show() {
    if (!TL.started) {
      TL.started = true;
      TL.index = (await (await fetch("/api/timelines")).json()).timelines;
      wireControls();
      const query = new URLSearchParams(location.search);
      const pick = (key, fallback) => {
        const wanted = query.get(key);
        return TL.index.some((t) => t[key] === wanted) ? wanted : fallback;
      };
      TL.scenario = pick("scenario", TL.index[0].scenario);
      TL.solver = pick("solver", TL.index[0].solver);
      fillPickers();
      await load();
      if (query.has("t")) setTime(Number(query.get("t")));
    }
  }

  function fillPickers() {
    const scenarios = $("tl-scenario");
    const solvers = $("tl-solver");
    const seen = new Set();
    scenarios.innerHTML = "";
    solvers.innerHTML = "";
    for (const t of TL.index) {
      if (!seen.has(t.scenario)) {
        seen.add(t.scenario);
        scenarios.add(new Option(t.fire_label, t.scenario, false, t.scenario === TL.scenario));
      }
    }
    seen.clear();
    for (const t of TL.index) {
      if (!seen.has(t.solver)) {
        seen.add(t.solver);
        solvers.add(new Option(t.solver_label, t.solver, false, t.solver === TL.solver));
      }
    }
  }

  async function load() {
    const key = `${TL.scenario}/${TL.solver}`;
    if (!TL.cache.has(key)) {
      const data = await (await fetch(`/api/timeline/${key}`)).json();
      TL.cache.set(key, prepare(data));
    }
    TL.current = TL.cache.get(key);
    const { meta } = TL.current.data;
    const end = meta.horizon_steps * meta.step_seconds;
    $("tl-slider").max = String(end);
    for (const el of document.querySelectorAll(".tl-horizon")) el.textContent = `${meta.horizon_min} min`;
    for (const el of document.querySelectorAll(".tl-step")) el.textContent = meta.step_seconds;
    for (const el of document.querySelectorAll(".tl-cars-per-home")) el.textContent = meta.cars_per_home;
    for (const el of document.querySelectorAll(".tl-homes")) el.textContent = number(meta.homes);
    $("tl-total").textContent = `${number(meta.cars_out)} of ${number(meta.cars_at_homes)}`;
    const groups = [...new Set(TL.current.data.routes.map((r) => r.cars))].sort((a, b) => a - b);
    $("tl-legend-car").textContent = `Moving dot: ${groups.join(" or ")} cars on one route`;
    setTime(Math.min(TL.time, end));
  }

  // Index the export once per scenario: lookups by step, trips with model timestamps, polygons.
  function prepare(data) {
    const step = data.meta.step_seconds;
    const pos = (node) => data.nodes[String(node)];
    const steps = data.steps.map((s) => ({
      ...s,
      entering: new Map(s.entering),
      onRoad: new Map(s.on_road),
      cut: new Set(s.cut),
      queues: s.queued.map(([node, cars]) => ({ node, cars, position: pos(node) })),
      blocked: new Map(s.blocked),
      atHome: new Map(s.at_home),
    }));
    for (const s of steps) {
      for (const q of s.queues) q.blocked = s.blocked.get(q.node) || 0;
    }

    const roads = roadById();
    const trips = [];
    for (const route of data.routes) {
      const path = [];
      const timestamps = [];
      for (const [id, depart, arrive] of route.legs) {
        const geometry = roads.get(id).path;
        const t0 = depart * step;
        const t1 = arrive * step;
        if (path.length && timestamps[timestamps.length - 1] < t0) {
          path.push(path[path.length - 1]); // waiting at the intersection until t0
          timestamps.push(t0);
        }
        const lengths = [0];
        for (let j = 1; j < geometry.length; j++) {
          lengths.push(lengths[j - 1] + Math.hypot(geometry[j][0] - geometry[j - 1][0], geometry[j][1] - geometry[j - 1][1]));
        }
        const total = lengths[lengths.length - 1];
        for (let j = path.length ? 1 : 0; j < geometry.length; j++) {
          const share = total > 0 ? lengths[j] / total : j / Math.max(1, geometry.length - 1);
          path.push(geometry[j]);
          timestamps.push(t0 + (t1 - t0) * share); // display only: even speed within the step
        }
      }
      if (path.length) trips.push({ route, path, timestamps });
    }

    let cells = [];
    if (data.fire) {
      const { origin, cell_lon: dx, cell_lat: dy } = data.fire.grid;
      cells = data.fire.cells.map(([r, c, minutes]) => {
        const x = origin[0] + c * dx;
        const y = origin[1] + r * dy;
        return { minutes, polygon: [[x, y], [x + dx, y], [x + dx, y + dy], [x, y + dy]] };
      });
    }
    const closing = new Map(data.fire ? data.fire.road_closing.map(([id, minutes]) => [id, minutes]) : []);
    const homes = data.homes.map(([node, cars, sent]) => ({ node, cars, sent, position: pos(node) }));
    const exits = data.shelters.map(([node, out]) => ({ node, out, position: pos(node) }));
    return { data, steps, trips, cells, closing, homes, exits };
  }

  // --- Clock and controls ------------------------------------------------------------------

  function end() {
    const { meta } = TL.current.data;
    return meta.horizon_steps * meta.step_seconds;
  }

  function stepAt(time) {
    const { meta } = TL.current.data;
    return Math.min(meta.horizon_steps, Math.floor(time / meta.step_seconds));
  }

  function setTime(time) {
    TL.time = Math.max(0, Math.min(end(), time));
    $("tl-slider").value = String(Math.round(TL.time));
    showStats();
  }

  function advance(dt) {
    if (!TL.current || !TL.playing) return;
    const next = TL.time + dt * TL.speed;
    if (next >= end()) {
      TL.playing = false;
      $("tl-play").textContent = "Replay";
    }
    setTime(next);
  }

  function wireControls() {
    $("tl-play").addEventListener("click", () => {
      if (!TL.playing && TL.time >= end()) setTime(0);
      TL.playing = !TL.playing;
      $("tl-play").textContent = TL.playing ? "Pause" : "Play";
    });
    $("tl-slider").addEventListener("input", (e) => setTime(Number(e.target.value)));
    $("tl-speed").addEventListener("change", (e) => { TL.speed = Number(e.target.value); });
    $("tl-scenario").addEventListener("change", (e) => { TL.scenario = e.target.value; load(); });
    $("tl-solver").addEventListener("change", (e) => { TL.solver = e.target.value; load(); });
    for (const box of document.querySelectorAll("#tl-toggles input")) {
      box.addEventListener("change", () => { TL.visible[box.dataset.layer] = box.checked; });
    }
  }

  function clock(time) {
    const minutes = Math.floor(time / 60);
    const seconds = Math.floor(time % 60);
    return `${minutes}:${String(seconds).padStart(2, "0")}`;
  }

  let shownStep = -1;
  function showStats() {
    const { meta } = TL.current.data;
    const k = stepAt(TL.time);
    $("tl-clock").textContent = `${clock(TL.time)} · step ${k} of ${meta.horizon_steps}`;
    if (k === shownStep && TL.shownFor === TL.current) return;
    shownStep = k;
    TL.shownFor = TL.current;
    const s = TL.current.steps[k];
    $("tl-out").textContent = number(s.out);
    $("tl-driving").textContent = number(s.driving);
    $("tl-queued").textContent = `${number(s.held)} (${number(s.held_blocked)} blocked)`;
    $("tl-home").textContent = number(s.at_home_total);
    $("tl-full").textContent = `${number(s.full_roads)} · ${s.cut.size} on cut`;
  }

  // --- Drawing ------------------------------------------------------------------------------

  function closed(id) {
    const minutes = TL.current.closing.get(id);
    return minutes !== undefined && minutes * 60 <= TL.time;
  }

  function roadColor(road, s) {
    if (closed(road.id)) return [...LOOK.closed, 255];
    const entering = s.entering.get(road.id);
    if (entering) {
      const share = entering / TL.current.data.roads.capacity_per_step[road.id];
      const rgb = share < 0.5 ? mix(COLORS.low, COLORS.mid, share * 2) : mix(COLORS.mid, COLORS.full, share * 2 - 1);
      return [...rgb, 240];
    }
    if (s.onRoad.get(road.id)) return [...LOOK.driving, 200];
    return COLORS.empty;
  }

  function roadWidth(road, s) {
    if (closed(road.id)) return 3;
    const cars = s.onRoad.get(road.id) || 0;
    return cars ? 2 + Math.sqrt(cars) : 1 + road.capacity / 1600;
  }

  function layers() {
    const tl = TL.current;
    if (!tl) return [];
    const k = stepAt(TL.time);
    const s = tl.steps[k];
    const v = TL.visible;
    const minute = TL.time / 60;
    const closedCount = [...tl.closing.values()].filter((m) => m <= minute).length;
    const cutRoads = state.data.roads.filter((r) => s.cut.has(r.id));
    const closedRoads = closedCount ? state.data.roads.filter((r) => closed(r.id)) : [];
    const onLight = state.basemap === "light";
    const key = `${TL.scenario}/${TL.solver}`;
    return [
      new deck.PolygonLayer({
        id: "tl-fire",
        data: tl.cells,
        visible: v.fire,
        getPolygon: (c) => c.polygon,
        getFillColor: (c) => {
          if (c.minutes > minute) return [0, 0, 0, 0];
          const age = Math.min(1, (minute - c.minutes) / 6); // display: fades to burnt over 6 min
          return [...mix(LOOK.burning, LOOK.burnt, age), 150];
        },
        stroked: false,
        updateTriggers: { getFillColor: [key, Math.floor(TL.time / 5)] },
      }),
      new deck.PathLayer({
        id: "tl-closed-edge", // an orange edge under the closed road's black core
        data: closedRoads,
        visible: v.roads,
        getPath: (r) => r.path,
        getColor: [...LOOK.closedEdge, 230],
        getWidth: 7,
        widthUnits: "pixels",
        capRounded: true,
        jointRounded: true,
      }),
      new deck.PathLayer({
        id: "tl-roads",
        data: state.data.roads,
        visible: v.roads,
        getPath: (r) => r.path,
        getColor: (r) => roadColor(r, s),
        getWidth: (r) => roadWidth(r, s),
        widthUnits: "pixels",
        capRounded: true,
        jointRounded: true,
        pickable: true,
        autoHighlight: true,
        updateTriggers: { getColor: [key, k, closedCount], getWidth: [key, k, closedCount] },
      }),
      new deck.PathLayer({
        id: "tl-cut-glow",
        data: cutRoads,
        visible: v.cut,
        getPath: (r) => r.path,
        getColor: [...COLORS.cut, 80],
        getWidth: 16,
        widthUnits: "pixels",
        capRounded: true,
        jointRounded: true,
      }),
      new deck.PathLayer({
        id: "tl-cut",
        data: cutRoads,
        visible: v.cut,
        getPath: (r) => r.path,
        getColor: [...COLORS.cut, 255],
        getWidth: 5,
        widthUnits: "pixels",
        capRounded: true,
        jointRounded: true,
        pickable: true,
      }),
      new deck.ScatterplotLayer({
        id: "tl-homes",
        data: tl.homes,
        visible: v.homes,
        getPosition: (h) => h.position,
        getRadius: 2.5,
        radiusUnits: "pixels",
        getFillColor: (h) => (h.sent < h.cars ? [...LOOK.leftBehind, 150] : [...COLORS.home, 200]),
        stroked: false,
        pickable: true,
        updateTriggers: { getFillColor: key },
      }),
      new deck.ScatterplotLayer({
        id: "tl-held",
        data: s.queues.filter((q) => q.cars > q.blocked),
        visible: v.queues,
        getPosition: (q) => q.position,
        getRadius: (q) => 3 + 1.2 * Math.sqrt(q.cars - q.blocked),
        radiusUnits: "pixels",
        getFillColor: [...LOOK.held, 60],
        stroked: true,
        getLineColor: [...LOOK.held, 220],
        lineWidthUnits: "pixels",
        getLineWidth: 1.5,
        pickable: true,
      }),
      new deck.ScatterplotLayer({
        id: "tl-queue-glow",
        data: s.queues.filter((q) => q.blocked > 0),
        visible: v.queues,
        getPosition: (q) => q.position,
        getRadius: (q) => 10 + 4 * Math.sqrt(q.blocked),
        radiusUnits: "pixels",
        getFillColor: [...LOOK.queue, 90],
      }),
      new deck.ScatterplotLayer({
        id: "tl-queue",
        data: s.queues.filter((q) => q.blocked > 0),
        visible: v.queues,
        getPosition: (q) => q.position,
        getRadius: (q) => 4 + 2 * Math.sqrt(q.blocked),
        radiusUnits: "pixels",
        getFillColor: [...LOOK.queue, 240],
        stroked: true,
        getLineColor: [255, 255, 255, 255],
        lineWidthUnits: "pixels",
        getLineWidth: 1.5,
        pickable: true,
      }),
      new deck.TripsLayer({
        id: "tl-cars",
        data: tl.trips,
        visible: v.cars,
        getPath: (d) => d.path,
        getTimestamps: (d) => d.timestamps,
        getColor: onLight ? LOOK.carOnLight : LOOK.car,
        getWidth: (d) => 3 + Math.sqrt(d.route.cars),
        widthUnits: "pixels",
        capRounded: true,
        jointRounded: true,
        fadeTrail: true,
        trailLength: 30, // model seconds of trail drawn behind each dot
        currentTime: TL.time,
        pickable: true,
        updateTriggers: { getColor: onLight },
      }),
      new deck.ScatterplotLayer({
        id: "tl-exits",
        data: tl.exits,
        visible: v.exits,
        getPosition: (x) => x.position,
        getRadius: (x) => 3 + Math.sqrt(x.out) / 3,
        radiusUnits: "pixels",
        getFillColor: [...COLORS.exit, 230],
        stroked: true,
        getLineColor: [255, 255, 255, 255],
        lineWidthUnits: "pixels",
        getLineWidth: 2,
        pickable: true,
        updateTriggers: { getRadius: key },
      }),
      new deck.ScatterplotLayer({
        id: "tl-ignition",
        data: tl.data.fire ? [tl.data.fire] : [],
        visible: v.fire,
        getPosition: (f) => f.ignition_position,
        getRadius: 7,
        radiusUnits: "pixels",
        getFillColor: [255, 255, 255, 255],
        stroked: true,
        getLineColor: [255, 90, 0, 255],
        lineWidthUnits: "pixels",
        getLineWidth: 3,
        pickable: true,
      }),
    ];
  }

  function tooltip({ object, layer }) {
    if (!object || !TL.current) return null;
    const tl = TL.current;
    const { meta } = tl.data;
    const s = tl.steps[stepAt(TL.time)];
    switch (layer.id) {
      case "tl-roads":
      case "tl-cut": {
        const name = object.name || object.highway || "Unnamed road";
        const cap = tl.data.roads.capacity_per_step[object.id];
        const lines = [
          `<b>${name}</b>`,
          `Entering this step: ${number(s.entering.get(object.id) || 0)} of ${number(cap)} cars per ${meta.step_seconds} s`,
          `Driving on it now: ${number(s.onRoad.get(object.id) || 0)} cars`,
          `Travel time: ${tl.data.roads.travel_steps[object.id]} step(s)`,
        ];
        if (s.cut.has(object.id)) lines.push("<b>On the time-expanded minimum cut at this step</b>");
        const closes = tl.closing.get(object.id);
        if (closes !== undefined) lines.push(`Fire closes it at ${closes.toFixed(1)} min`);
        return { html: lines.join("<br>") };
      }
      case "tl-queue":
      case "tl-held": {
        const why = object.blocked
          ? `${number(object.blocked)} wait because their next road is full or closed`
          : "Their next road had room: the flow just holds them";
        return { html: `<b>${number(object.cars)} cars held</b> at intersection ${object.node}<br>${why}` };
      }
      case "tl-cars": {
        const r = object.route;
        return { html: `<b>${number(r.cars)} cars</b> on one route<br>${r.legs.length} road(s), home ${r.home} to exit ${r.exit}<br>Out at step ${r.out_step} (${clock(r.out_step * meta.step_seconds)})` };
      }
      case "tl-homes": {
        const waiting = s.atHome.get(object.node) || 0;
        return { html: `<b>Home</b> ${object.node}<br>${number(object.cars)} cars; this flow gets ${number(object.sent)} out by ${meta.horizon_min} min<br>${number(waiting)} of those still at home now` };
      }
      case "tl-exits":
        return { html: `<b>Exit</b> ${object.node}<br>${number(object.out)} cars out by ${meta.horizon_min} min` };
      case "tl-ignition":
        return { html: `<b>Ignition</b>: fire ${object.ignition}, ${object.wind.replace("_", " ")} wind<br>Spread ${object.base_rate_m_per_min} m/min in still air (E4)` };
      default:
        return null;
    }
  }

  return { show, advance, layers, tooltip };
})();
