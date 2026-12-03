// The "Over time (layer 2)" view of the map app (issues #47 and #49). It plays back the evacuation
// from results/app/timeline_<scenario>_<solver>.json, which experiments/export_app_timeline.py
// writes from layer 2's time-expanded max flow, its decomposition into timed routes, its minimum
// cut, E4's fire and the "what's happening" line for each step, all computed in src/evac/ and the
// export. This file computes no flows, cuts, routes, fire or story (D7): it maps those numbers to
// colours, sizes and positions, and runs the playback clock.
//
// Display only, and said so on the page (issue #49): the model works in whole 45 s steps, so
// between two steps every size, colour and count is interpolated linearly from the two steps'
// exported values; a car drives at an even pace between the places the model makes it wait; a
// fire cell grows in over its first minute; exits flash as each group of cars reaches them.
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
    speed: 24, // model seconds per second on screen: the 24 minutes play in one minute
    visible: { cars: true, jams: true, exits: true, homes: true, fire: true, busy: false, cut: false, slack: false },
    started: false,
  };

  const LOOK = {
    car: [90, 255, 235], // cyan on the dark map
    carOnLight: [0, 120, 140],
    jam: [255, 50, 50],
    slack: [170, 140, 255],
    exit: [40, 220, 130],
    home: [150, 200, 255],
    homeEmpty: [110, 120, 140],
    closed: [255, 40, 40],
    burning: [255, 170, 40],
    burnt: [110, 30, 15],
    road: [120, 126, 145, 90],
    highlight: [255, 255, 255],
  };
  const SERIES = [
    // Bottom to top in the chart under the timeline. Colours match the map.
    { key: "out", label: "Out", color: "rgb(40, 220, 130)" },
    { key: "driving", label: "Driving", color: "rgb(90, 255, 235)" },
    { key: "held", label: "Waiting at a junction", color: "rgb(255, 70, 70)" },
    { key: "at_home_total", label: "At home", color: "rgb(110, 140, 200)" },
  ];
  const EXIT_FLASH_S = 24; // model seconds an exit's ring takes to fade after cars reach it
  const FIRE_GROW_MIN = 1; // a burning cell grows in over this many model minutes
  const CLOSED_FLASH_S = 40; // a road glows this long after the fire closes it

  const $ = (id) => document.getElementById(id);
  const roadById = () => {
    if (!TL.roadIndex) TL.roadIndex = new Map(state.data.roads.map((r) => [r.id, r]));
    return TL.roadIndex;
  };

  // --- Loading ------------------------------------------------------------------------------

  async function show() {
    if (TL.started) return;
    TL.started = true;
    TL.index = (await (await fetch("/api/timelines")).json()).timelines;
    wireControls();
    const query = new URLSearchParams(location.search);
    const pick = (key, fallback) => {
      const wanted = query.get(key);
      return TL.index.some((t) => t[key] === wanted) ? wanted : fallback;
    };
    TL.scenario = pick("scenario", TL.index[0].scenario);
    // Edmonds-Karp's schedule by default: it holds far fewer cars without need (findings.md).
    const defaultSolver = TL.index.some((t) => t.solver === "edmonds_karp") ? "edmonds_karp" : TL.index[0].solver;
    TL.solver = pick("solver", defaultSolver);
    for (const layer of (query.get("layers") || "").split(",")) {
      if (layer in TL.visible) TL.visible[layer] = true;
    }
    for (const box of document.querySelectorAll("#tl-toggles input")) box.checked = TL.visible[box.dataset.layer];
    if (query.has("layers")) $("tl-advanced").open = true;
    fillPickers();
    fitMap();
    await load();
    if (query.has("t")) setTime(Number(query.get("t")));
  }

  // Leave room for the clock at the top and the timeline at the bottom.
  function fitMap() {
    let [w, s, e, n] = [180, 90, -180, -90];
    for (const r of state.data.roads) {
      for (const [x, y] of r.path) {
        w = Math.min(w, x); e = Math.max(e, x); s = Math.min(s, y); n = Math.max(n, y);
      }
    }
    map.fitBounds([[w, s], [e, n]], { padding: { top: 120, bottom: 150, left: 330, right: 50 }, duration: 0 });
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
    $("tl-slider").max = String(end());
    const fill = (selector, text) => { for (const el of document.querySelectorAll(selector)) el.textContent = text; };
    fill(".tl-horizon", `${meta.horizon_min} min`);
    fill(".tl-horizon-min", meta.horizon_min);
    fill(".tl-step", meta.step_seconds);
    fill(".tl-cars-per-home", meta.cars_per_home);
    fill(".tl-homes", number(meta.homes));
    fill(".tl-cars-total", number(meta.cars_at_homes));
    fill(".tl-solver-label", meta.solver_label);
    fill(".tl-loops", number(meta.loops_replaced_by_waits));
    fill(".tl-loop-routes", number(meta.routes_with_loops));
    fill(".tl-routes", number(meta.routes));
    $("tl-total").textContent = `${number(meta.cars_out)} of ${number(meta.cars_at_homes)}`;
    $("tl-legend-fire").hidden = !TL.current.data.fire;
    drawChart();
    setTime(Math.min(TL.time, end()));
  }

  // Index the export once per scenario: per-step series for interpolation, car paths, fire cells.
  function prepare(data) {
    const { meta } = data;
    const step = meta.step_seconds;
    const n = data.steps.length;
    const pos = (node) => data.nodes[String(node)];

    // value[k] per node or road, for every step, so any time can be interpolated.
    const series = (field, keyOf = (x) => x[0], valueOf = (x) => x[1]) => {
      const out = new Map();
      data.steps.forEach((s, k) => {
        for (const item of s[field]) {
          const key = keyOf(item);
          if (!out.has(key)) out.set(key, new Float32Array(n));
          out.get(key)[k] += valueOf(item);
        }
      });
      return out;
    };
    const jams = series("blocked");
    const held = series("queued");
    const slack = new Map();
    for (const [node, values] of held) {
      const blocked = jams.get(node);
      slack.set(node, values.map((v, k) => v - (blocked ? blocked[k] : 0)));
    }
    const capacity = data.roads.capacity_per_step;
    const travel = data.roads.travel_steps;
    // Busy roads: the cars on a road as a share of the most it can hold at once (its per-step
    // capacity times its travel time in steps). Steadier than the cars entering it each step.
    const busy = series("on_road", (x) => x[0], (x) => x[1] / Math.max(1, capacity[x[0]] * travel[x[0]]));
    const cut = series("cut", (x) => x, () => 1);
    const exitsOut = series("exits");
    for (const values of exitsOut.values()) {
      for (let k = 1; k < n; k++) values[k] += values[k - 1]; // cars out through it by step k
    }
    const totals = {};
    for (const key of ["out", "driving", "held", "held_blocked", "at_home_total"]) {
      totals[key] = data.steps.map((s) => s[key]);
    }

    const roads = roadById();
    const trips = data.routes.map((route) => trip(route, roads, step, pos));
    const arrivals = trips.map((t) => ({ time: t.out, node: t.route.exit, position: pos(t.route.exit), cars: t.route.cars }));

    let cells = [];
    if (data.fire) {
      const { origin, cell_lon: dx, cell_lat: dy } = data.fire.grid;
      cells = data.fire.cells.map(([r, c, minutes]) => ({
        minutes,
        center: [origin[0] + (c + 0.5) * dx, origin[1] + (r + 0.5) * dy],
        half: [dx / 2, dy / 2],
      }));
    }
    const closing = new Map(data.fire ? data.fire.road_closing.map(([id, minutes]) => [id, minutes * 60]) : []);
    const closingRoads = [...closing.keys()].map((id) => roads.get(id)).filter(Boolean);
    const sentFrom = new Map(data.homes.map(([node, cars, sent]) => [node, { cars, sent }]));
    const atHome = series("at_home");
    const homes = data.homes.map(([node, cars, sent]) => ({ node, cars, sent, position: pos(node), waiting: atHome.get(node) }));
    const exits = data.shelters.map(([node, out]) => ({ node, out, position: pos(node), cum: exitsOut.get(node) }));
    const positions = new Map([...jams.keys(), ...slack.keys()].map((node) => [node, pos(node)]));
    return { data, n, step, jams, slack, busy, cut, totals, trips, arrivals, cells, closing, closingRoads, homes, exits, positions, sentFrom };
  }

  // A route as a path with times. Between the places the model makes a group of cars wait, it
  // drives at one even pace over the whole stretch (display only); it leaves, waits and reaches
  // its exit at exactly the model's steps.
  function trip(route, roads, step, pos) {
    const cosLat = Math.cos((34.05 * Math.PI) / 180);
    const dist = (a, b) => Math.hypot((b[0] - a[0]) * cosLat, b[1] - a[1]);
    const stretches = [];
    let current = null;
    for (const [id, depart, arrive] of route.legs) {
      const geometry = roads.get(id).path;
      if (!current || depart > current.arrive) {
        current = { start: depart * step, arrive, points: [geometry[0]], along: [0] };
        stretches.push(current);
      }
      for (let j = 1; j < geometry.length; j++) {
        const last = current.points[current.points.length - 1];
        current.points.push(geometry[j]);
        current.along.push(current.along[current.along.length - 1] + dist(last, geometry[j]));
      }
      current.arrive = arrive;
    }
    const path = [];
    const times = [];
    for (const s of stretches) {
      const total = s.along[s.along.length - 1] || 1;
      const t1 = s.arrive * step;
      s.points.forEach((p, j) => {
        path.push(p);
        times.push(s.start + ((t1 - s.start) * s.along[j]) / total);
      });
    }
    const out = route.out_step * step;
    if (!path.length) {
      path.push(pos(route.exit));
      times.push(out);
    }
    if (times[times.length - 1] < out) { // held at the exit before it counts as out
      path.push(path[path.length - 1]);
      times.push(out);
    }
    return { route, path, times, start: times[0], out };
  }

  // --- Clock and controls ------------------------------------------------------------------

  function end() {
    const { meta } = TL.current.data;
    return meta.horizon_steps * meta.step_seconds;
  }

  // The step at or before `time`, and how far the clock is towards the next one.
  function at(time = TL.time) {
    const tl = TL.current;
    const x = Math.min(tl.n - 1, time / tl.step);
    const k = Math.floor(x);
    return { k, k1: Math.min(tl.n - 1, k + 1), f: x - k };
  }

  function lerp(values, { k, k1, f }) {
    return values ? values[k] + (values[k1] - values[k]) * f : 0;
  }

  function setTime(time) {
    TL.time = Math.max(0, Math.min(end(), time));
    $("tl-slider").value = String(Math.round(TL.time));
    showStats();
  }

  function setPlaying(playing) {
    TL.playing = playing;
    $("tl-play").textContent = playing ? "❚❚ Pause" : TL.time >= end() ? "↺ Replay" : "▶ Play";
  }

  function advance(dt) {
    if (!TL.current || !TL.playing) return;
    const next = TL.time + Math.min(dt, 0.1) * TL.speed; // no leap after a hidden tab
    setTime(next);
    if (next >= end()) setPlaying(false);
  }

  function wireControls() {
    $("tl-play").addEventListener("click", () => {
      if (!TL.playing && TL.time >= end()) setTime(0);
      setPlaying(!TL.playing);
    });
    $("tl-slider").addEventListener("input", (e) => setTime(Number(e.target.value)));
    $("tl-speed").addEventListener("change", (e) => { TL.speed = Number(e.target.value); });
    $("tl-scenario").addEventListener("change", (e) => { TL.scenario = e.target.value; load(); });
    $("tl-solver").addEventListener("change", (e) => { TL.solver = e.target.value; load(); });
    for (const box of document.querySelectorAll("#tl-toggles input")) {
      box.addEventListener("change", () => { TL.visible[box.dataset.layer] = box.checked; });
    }
    $("tl-chart").addEventListener("click", (e) => {
      const box = e.currentTarget.getBoundingClientRect();
      setTime(((e.clientX - box.left) / box.width) * end());
    });
  }

  function clock(time) {
    const minutes = Math.floor(time / 60);
    const seconds = Math.floor(time % 60);
    return `${minutes}:${String(seconds).padStart(2, "0")}`;
  }

  function showStats() {
    const tl = TL.current;
    const { meta } = tl.data;
    const now = at();
    const value = (key) => Math.round(lerp(tl.totals[key], now));
    const out = value("out");
    $("tl-clock").textContent = clock(TL.time);
    $("tl-bar-fill").style.width = `${(100 * out) / meta.cars_at_homes}%`;
    $("tl-bar-max").style.left = `${(100 * meta.cars_out) / meta.cars_at_homes}%`;
    $("tl-out-text").textContent = `${number(out)} of ${number(meta.cars_at_homes)} cars out`;
    $("tl-playhead").setAttribute("x1", String(TL.time / end()));
    $("tl-playhead").setAttribute("x2", String(TL.time / end()));
    const line = tl.data.story[now.k];
    if ($("tl-now").dataset.text !== line.text) {
      $("tl-now").dataset.text = line.text;
      $("tl-now").dataset.kind = line.kind;
      $("tl-now-text").textContent = line.text;
    }
    $("tl-out").textContent = number(out);
    $("tl-driving").textContent = number(value("driving"));
    $("tl-queued").textContent = `${number(value("held"))} (${number(value("held_blocked"))} jammed)`;
    $("tl-home").textContent = number(value("at_home_total"));
  }

  // The stacked area chart under the timeline: cars at home, driving, waiting and out per step.
  function drawChart() {
    const tl = TL.current;
    const total = tl.data.meta.cars_at_homes;
    const svg = $("tl-chart");
    for (const old of svg.querySelectorAll(".area")) old.remove();
    const below = new Array(tl.n).fill(0);
    const x = (k) => k / (tl.n - 1);
    for (const s of SERIES) {
      const top = below.map((b, k) => b + tl.totals[s.key][k]);
      const points = [
        ...top.map((y, k) => `${x(k)},${1 - y / total}`),
        ...below.map((y, k) => `${x(k)},${1 - y / total}`).reverse(),
      ];
      const area = document.createElementNS("http://www.w3.org/2000/svg", "polygon");
      area.setAttribute("class", "area");
      area.setAttribute("points", points.join(" "));
      area.setAttribute("fill", s.color);
      svg.insertBefore(area, $("tl-playhead"));
      top.forEach((y, k) => { below[k] = y; });
    }
  }

  // --- Drawing ------------------------------------------------------------------------------

  function layers() {
    const tl = TL.current;
    if (!tl) return [];
    const v = TL.visible;
    const now = at();
    const time = TL.time;
    const minute = time / 60;
    const key = `${TL.scenario}/${TL.solver}`;
    const onLight = state.basemap === "light";
    const tick = time; // every interpolated layer redraws as the clock moves

    const jams = [];
    for (const [node, values] of tl.jams) {
      const cars = lerp(values, now);
      if (cars > 0.2) jams.push({ node, cars, position: tl.positions.get(node), kind: "jam" });
    }
    const slack = [];
    if (v.slack) {
      for (const [node, values] of tl.slack) {
        const cars = lerp(values, now);
        if (cars > 0.2) slack.push({ node, cars, position: tl.positions.get(node), kind: "slack" });
      }
    }
    const cars = [];
    for (const t of tl.trips) {
      if (time < t.start || time > t.out) continue;
      cars.push({ trip: t, position: positionAt(t, time) });
    }
    const flashes = tl.arrivals.filter((a) => a.time <= time && time - a.time < EXIT_FLASH_S);
    const story = tl.data.story[now.k];
    const busyRoads = v.busy ? state.data.roads.filter((r) => lerp(tl.busy.get(r.id), now) > 0.01) : [];
    const cutRoads = v.cut ? state.data.roads.filter((r) => lerp(tl.cut.get(r.id), now) > 0.01) : [];
    const closedRoads = tl.closingRoads.filter((r) => tl.closing.get(r.id) <= time);
    const burning = tl.cells.filter((c) => c.minutes <= minute);

    return [
      new deck.PathLayer({
        id: "tl-roads",
        data: state.data.roads,
        getPath: (r) => r.path,
        getColor: LOOK.road,
        getWidth: 1.2,
        widthUnits: "pixels",
        pickable: true,
        autoHighlight: true,
      }),
      new deck.PathLayer({
        id: "tl-busy",
        data: busyRoads,
        visible: v.busy,
        getPath: (r) => r.path,
        getColor: (r) => {
          const share = Math.min(1, lerp(tl.busy.get(r.id), now));
          const rgb = share < 0.5 ? mix(COLORS.low, COLORS.mid, share * 2) : mix(COLORS.mid, COLORS.full, share * 2 - 1);
          return [...rgb, 220];
        },
        getWidth: (r) => 1.5 + 4 * Math.min(1, lerp(tl.busy.get(r.id), now)),
        widthUnits: "pixels",
        capRounded: true,
        jointRounded: true,
        pickable: true,
        updateTriggers: { getColor: [key, tick], getWidth: [key, tick] },
      }),
      new deck.PolygonLayer({
        id: "tl-fire",
        data: burning,
        visible: v.fire,
        getPolygon: (c) => {
          const grow = Math.min(1, (minute - c.minutes) / FIRE_GROW_MIN);
          const [x, y] = c.center;
          const hx = c.half[0] * (0.35 + 0.65 * grow);
          const hy = c.half[1] * (0.35 + 0.65 * grow);
          return [[x - hx, y - hy], [x + hx, y - hy], [x + hx, y + hy], [x - hx, y + hy]];
        },
        getFillColor: (c) => {
          const age = minute - c.minutes;
          const grow = Math.min(1, age / FIRE_GROW_MIN);
          const char = Math.min(1, Math.max(0, (age - 1) / 6)); // display: burning to burnt in 7 min
          return [...mix(LOOK.burning, LOOK.burnt, char), Math.round(60 + 110 * grow)];
        },
        stroked: false,
        updateTriggers: { getPolygon: [key, tick], getFillColor: [key, tick] },
      }),
      new deck.PathLayer({
        id: "tl-closed-glow",
        data: closedRoads.filter((r) => time - tl.closing.get(r.id) < CLOSED_FLASH_S),
        visible: v.fire,
        getPath: (r) => r.path,
        getColor: (r) => [255, 220, 120, Math.round(200 * (1 - (time - tl.closing.get(r.id)) / CLOSED_FLASH_S))],
        getWidth: 12,
        widthUnits: "pixels",
        capRounded: true,
        updateTriggers: { getColor: tick },
      }),
      new deck.PathLayer({
        id: "tl-closed",
        data: closedRoads,
        visible: v.fire,
        getPath: (r) => r.path,
        getColor: [...LOOK.closed, 255],
        getWidth: 3.5,
        widthUnits: "pixels",
        capRounded: true,
        jointRounded: true,
        pickable: true,
      }),
      new deck.PathLayer({
        id: "tl-cut",
        data: cutRoads,
        visible: v.cut,
        getPath: (r) => r.path,
        getColor: (r) => [...COLORS.cut, Math.round(255 * lerp(tl.cut.get(r.id), now))],
        getWidth: 6,
        widthUnits: "pixels",
        capRounded: true,
        jointRounded: true,
        pickable: true,
        updateTriggers: { getColor: [key, tick] },
      }),
      new deck.ScatterplotLayer({
        id: "tl-homes",
        data: tl.homes,
        visible: v.homes,
        getPosition: (h) => h.position,
        getRadius: (h) => (homeCars(h, now) > 0 ? 3 : 1.6),
        radiusUnits: "pixels",
        getFillColor: (h) => (homeCars(h, now) > 0 ? [...LOOK.home, 210] : [...LOOK.homeEmpty, 120]),
        stroked: false,
        pickable: true,
        updateTriggers: { getRadius: [key, now.k], getFillColor: [key, now.k] },
      }),
      new deck.ScatterplotLayer({
        id: "tl-slack",
        data: slack,
        visible: v.slack,
        getPosition: (q) => q.position,
        getRadius: (q) => 3 + 1.6 * Math.sqrt(q.cars),
        radiusUnits: "pixels",
        getFillColor: [...LOOK.slack, 50],
        stroked: true,
        getLineColor: [...LOOK.slack, 220],
        lineWidthUnits: "pixels",
        getLineWidth: 1.5,
        pickable: true,
        updateTriggers: { getRadius: tick },
      }),
      new deck.TripsLayer({
        id: "tl-trails",
        data: tl.trips,
        visible: v.cars,
        getPath: (d) => d.path,
        getTimestamps: (d) => d.times,
        getColor: onLight ? LOOK.carOnLight : LOOK.car,
        getWidth: 3,
        widthUnits: "pixels",
        capRounded: true,
        jointRounded: true,
        fadeTrail: true,
        trailLength: 25, // model seconds of trail behind each group of cars
        currentTime: time,
        opacity: 0.55,
        updateTriggers: { getColor: onLight },
      }),
      new deck.ScatterplotLayer({
        id: "tl-cars",
        data: cars,
        visible: v.cars,
        getPosition: (c) => c.position,
        getRadius: 3.6,
        radiusUnits: "pixels",
        getFillColor: onLight ? LOOK.carOnLight : LOOK.car,
        stroked: true,
        getLineColor: onLight ? [255, 255, 255, 220] : [10, 30, 40, 220],
        lineWidthUnits: "pixels",
        getLineWidth: 1,
        pickable: true,
        updateTriggers: { getPosition: tick, getFillColor: onLight },
      }),
      new deck.ScatterplotLayer({
        id: "tl-jam-glow",
        data: jams,
        visible: v.jams,
        getPosition: (q) => q.position,
        getRadius: (q) => 6 + 3 * Math.sqrt(q.cars),
        radiusUnits: "pixels",
        getFillColor: (q) => [...LOOK.jam, Math.round(70 * Math.min(1, q.cars / 10))],
        updateTriggers: { getRadius: tick, getFillColor: tick },
      }),
      new deck.ScatterplotLayer({
        id: "tl-jams",
        data: jams,
        visible: v.jams,
        getPosition: (q) => q.position,
        getRadius: (q) => 2 + 2.2 * Math.sqrt(q.cars),
        radiusUnits: "pixels",
        getFillColor: (q) => [...LOOK.jam, Math.round(240 * Math.min(1, q.cars / 5))],
        stroked: true,
        getLineColor: (q) => [255, 255, 255, Math.round(230 * Math.min(1, q.cars / 5))],
        lineWidthUnits: "pixels",
        getLineWidth: 1.5,
        pickable: true,
        updateTriggers: { getRadius: tick, getFillColor: tick, getLineColor: tick },
      }),
      new deck.ScatterplotLayer({
        id: "tl-exit-flash",
        data: flashes,
        visible: v.exits,
        getPosition: (a) => a.position,
        getRadius: (a) => 6 + 18 * ((time - a.time) / EXIT_FLASH_S),
        radiusUnits: "pixels",
        filled: false,
        stroked: true,
        getLineColor: (a) => [...LOOK.exit, Math.round(230 * (1 - (time - a.time) / EXIT_FLASH_S))],
        lineWidthUnits: "pixels",
        getLineWidth: 2,
        updateTriggers: { getRadius: tick, getLineColor: tick },
      }),
      new deck.ScatterplotLayer({
        id: "tl-exits",
        data: tl.exits,
        visible: v.exits,
        getPosition: (x) => x.position,
        getRadius: (x) => 4 + Math.sqrt(lerp(x.cum, now)) / 3,
        radiusUnits: "pixels",
        getFillColor: [...LOOK.exit, 230],
        stroked: true,
        getLineColor: [255, 255, 255, 255],
        lineWidthUnits: "pixels",
        getLineWidth: 1.5,
        pickable: true,
        updateTriggers: { getRadius: [key, tick] },
      }),
      new deck.ScatterplotLayer({
        id: "tl-ignition",
        data: tl.data.fire ? [tl.data.fire] : [],
        visible: v.fire,
        getPosition: (f) => f.ignition_position,
        getRadius: 6,
        radiusUnits: "pixels",
        getFillColor: [255, 255, 255, 255],
        stroked: true,
        getLineColor: [255, 90, 0, 255],
        lineWidthUnits: "pixels",
        getLineWidth: 3,
        pickable: true,
      }),
      new deck.ScatterplotLayer({
        id: "tl-now-ring", // where the "what's happening" line points
        data: story.at ? [story] : [],
        getPosition: (s) => s.at,
        getRadius: 22 + 4 * Math.sin((performance.now() / 1000) * 4),
        radiusUnits: "pixels",
        filled: false,
        stroked: true,
        getLineColor: [...LOOK.highlight, 200],
        lineWidthUnits: "pixels",
        getLineWidth: 2,
        updateTriggers: { getRadius: performance.now() },
      }),
    ];
  }

  // Cars still at a home during this step: the ones held there plus the ones never sent.
  function homeCars(home, { k }) {
    return home.cars - home.sent + (home.waiting ? home.waiting[k] : 0);
  }

  function positionAt(t, time) {
    const { path, times } = t;
    if (time <= times[0]) return path[0];
    let lo = 0;
    let hi = times.length - 1;
    if (time >= times[hi]) return path[hi];
    while (hi - lo > 1) {
      const mid = (lo + hi) >> 1;
      if (times[mid] <= time) lo = mid; else hi = mid;
    }
    const span = times[hi] - times[lo];
    const f = span > 0 ? (time - times[lo]) / span : 1;
    return [path[lo][0] + (path[hi][0] - path[lo][0]) * f, path[lo][1] + (path[hi][1] - path[lo][1]) * f];
  }

  function tooltip({ object, layer }) {
    if (!object || !TL.current) return null;
    const tl = TL.current;
    const { meta } = tl.data;
    const now = at();
    const s = tl.data.steps[now.k];
    switch (layer.id) {
      case "tl-roads":
      case "tl-busy":
      case "tl-cut":
      case "tl-closed": {
        const name = object.name || object.highway || "Unnamed road";
        const cap = tl.data.roads.capacity_per_step[object.id];
        const onRoad = new Map(s.on_road).get(object.id) || 0;
        const lines = [
          `<b>${name}</b>`,
          `Cars on it in this step: ${number(onRoad)}`,
          `Takes ${number(cap)} cars per ${meta.step_seconds} s step; ${tl.data.roads.travel_steps[object.id]} step(s) to drive`,
        ];
        if (s.cut.includes(object.id)) lines.push("<b>A bottleneck (minimum cut) at this step</b>");
        const closes = tl.closing.get(object.id);
        if (closes !== undefined) lines.push(`Fire closes it at ${clock(closes)}`);
        return { html: lines.join("<br>") };
      }
      case "tl-jams":
      case "tl-slack": {
        const blocked = new Map(s.blocked).get(object.node) || 0;
        const queued = new Map(s.queued).get(object.node) || 0;
        const why = object.kind === "jam"
          ? "waiting because the road ahead is full (or closed by the fire)"
          : "held by the schedule although the road ahead had room";
        const count = object.kind === "jam" ? blocked : queued - blocked;
        return { html: `<b>${number(count)} cars</b> ${why}<br>at intersection ${object.node} in this step` };
      }
      case "tl-cars": {
        const r = object.trip.route;
        return { html: `<b>${number(r.cars)} cars</b> from one home<br>${r.legs.length} road(s) to the exit, out at ${clock(object.trip.out)}` };
      }
      case "tl-homes": {
        const left = homeCars(object, now);
        return { html: `<b>Home</b> (intersection ${object.node})<br>${number(object.cars)} cars; ${number(left)} still here<br>${number(object.sent)} get out by ${meta.horizon_min} min` };
      }
      case "tl-exits":
        return { html: `<b>Exit</b> (intersection ${object.node})<br>${number(Math.round(lerp(object.cum, now)))} cars out here so far, ${number(object.out)} by ${meta.horizon_min} min` };
      case "tl-ignition":
        return { html: `<b>Where the fire starts</b>: ${object.ignition}, ${object.wind.replace("_", " ")} wind<br>Spreads ${object.base_rate_m_per_min} m/min in still air (E4)` };
      default:
        return null;
    }
  }

  // For screenshots and checks from the browser console: jump to a time, play or pause.
  function seek(time, play = false) {
    setTime(time);
    setPlaying(play);
  }

  return { show, advance, layers, tooltip, seek };
})();
