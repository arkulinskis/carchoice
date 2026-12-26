/* cc-shape.js: a car without a brand, drawn from numbers. Needs nd-stage.js (three.js loads by itself, only when seen).

   CC.outline(d)                 the side view as SVG path data in millimetres (front left, ground = 0, y up is negative)
   CC.silhouettes(el, json)      Compare: real cars at one scale, from their real length, height, clearance and wheelbase
   CC.shaper(el, json, open)     the landing page: sliders shape the car, the number of real models that fit falls;
                                 open(filtersText) is called by "Show these cars". CC.shaper returns {data(json), destroy()}
   CC.carStage(el, json, label)  one car (the ad you are working on), standing still or driving
   d = {l, w, h, g, wb, body}: millimetres; body as in the catalogue (Sedan, SUV, Pickup ...) or "" = decided by the numbers. */
(function () {
  'use strict';
  var CC = window.CC = window.CC || {};
  function clamp(x, a, b) { return Math.max(a, Math.min(b, x)); }
  function mix(a, b, t) { return a + (b - a) * t; }
  function ease(t) { t = clamp(t, 0, 1); return t * t * (3 - 2 * t); }
  function calm() { return window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches; }
  function esc(s) { return String(s === null || s === undefined ? '' : s).replace(/[&<>"]/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]; }); }

  // Where things sit, as a share of the length (from the front) and of the body height (from the underside up).
  var TYPES = {   //      cowl  roof from..to  glass ends  hood  belt  deck
    Sedan:     { a: .285, b: .435, c: .665, d: .855, hood: .55, belt: .62, deck: .64 },
    Coupe:     { a: .315, b: .475, c: .640, d: .900, hood: .55, belt: .62, deck: .64 },
    Convertible: { a: .315, b: .475, c: .620, d: .850, hood: .55, belt: .62, deck: .62 },
    Hatchback: { a: .245, b: .400, c: .820, d: .965, hood: .56, belt: .62, deck: .62 },
    Wagon:     { a: .270, b: .410, c: .870, d: .972, hood: .55, belt: .61, deck: .61 },
    SUV:       { a: .255, b: .380, c: .860, d: .965, hood: .60, belt: .64, deck: .64 },
    Minivan:   { a: .175, b: .345, c: .890, d: .970, hood: .52, belt: .58, deck: .58 },
    Van:       { a: .150, b: .300, c: .920, d: .975, hood: .52, belt: .58, deck: .58 },
    Pickup:    { a: .255, b: .360, c: .540, d: .590, hood: .61, belt: .66, deck: .63 }
  };
  function shape(d) {   // the numbers behind one car, in metres
    var L = d.l / 1000, H = d.h / 1000, g = d.g / 1000, W = (d.w || 1850) / 1000, t = TYPES[d.body], k;
    if (!t) {           // no body type: low and long = sedan, short = hatchback, tall = SUV, blended so nothing jumps
      var tall = ease((H - 1.46) / .16), short = ease((4.45 - L) / .3), lowT = {};
      for (k in TYPES.Sedan) { lowT[k] = mix(TYPES.Sedan[k], TYPES.Hatchback[k], short); }
      t = {};
      for (k in lowT) t[k] = mix(lowT[k], TYPES.SUV[k], tall);
    }
    var B = H - g, R = clamp(.315 + (H - 1.45) * .11 + (g - .15) * .22, .29, .43), wb = d.wb ? d.wb / 1000 : L * .585;
    var fx = -L / 2 + clamp((L - wb) * .46, R + .12, L * .24), s = { L: L, H: H, g: g, W: W, B: B, R: R, wb: wb, front: fx, rear: Math.min(fx + wb, L / 2 - R - .1), t: t };
    s.x = function (u) { return -L / 2 + L * u; };
    s.y = function (v) { return g + B * v; };
    return s;
  }
  function curve(pts, x) {   // a smooth line through [x, y] points that never overshoots (monotone cubic)
    var n = pts.length, i, m = pts.m;
    if (!m) {
      var d = []; m = pts.m = [];
      for (i = 0; i < n - 1; i++) d.push((pts[i + 1][1] - pts[i][1]) / Math.max(1e-6, pts[i + 1][0] - pts[i][0]));
      for (i = 0; i < n; i++) m.push(i === 0 ? d[0] : i === n - 1 ? d[n - 2] : d[i - 1] * d[i] <= 0 ? 0 : 2 * d[i - 1] * d[i] / (d[i - 1] + d[i]));
    }
    if (x <= pts[0][0]) return pts[0][1];
    for (i = 1; i < n; i++) if (x <= pts[i][0]) {
      var h = pts[i][0] - pts[i - 1][0], t = (x - pts[i - 1][0]) / h, a = 1 - t;
      return pts[i - 1][1] * (1 + 2 * t) * a * a + m[i - 1] * h * t * a * a + pts[i][1] * t * t * (3 - 2 * t) + m[i] * h * t * t * (t - 1);
    }
    return pts[n - 1][1];
  }
  function topLine(s) {   // hood, belt line, trunk
    var t = s.t;
    return [[0, s.y(t.hood * .72)], [.035, s.y(t.hood * .88)], [t.a * .55, s.y(t.hood)], [t.a, s.y(t.belt * .97)], [.6, s.y(t.belt)], [t.d, s.y(t.deck * 1.02)], [.975, s.y(t.deck * .985)], [1, s.y(t.deck * .86)]];
  }
  function roofLine(s) {
    var t = s.t, e = s.H - .012;
    return [[t.a, s.y(t.belt * .95)], [mix(t.a, t.b, .55), mix(s.y(t.belt), s.H, .66)], [t.b, e - .012], [mix(t.b, t.c, .4), s.H], [t.c, e - .02], [mix(t.c, t.d, .6), mix(s.y(t.deck), s.H, .55)], [t.d, s.y(t.deck * .95)]];
  }
  CC.outline = function (d) {
    var s = shape(d), up = topLine(s), roof = roofLine(s), out = [], i, x, y, n = 90, f = function (v) { return (v * 1000).toFixed(0); };
    for (i = 0; i <= n; i++) {
      x = i / n; y = curve(up, x);
      if (x >= s.t.a && x <= s.t.d) y = Math.max(y, curve(roof, x));
      out.push((i ? 'L' : 'M') + f(x * s.L) + ' ' + f(-y));
    }
    var R = s.R * 1.13, bottom = s.g + .02;
    function arch(cx) { var c = cx + s.L / 2, dx = Math.sqrt(Math.max(0, R * R - Math.pow(s.R - bottom, 2))); return 'L' + f(c + dx) + ' ' + f(-bottom) + 'A' + f(R) + ' ' + f(R) + ' 0 0 0 ' + f(c - dx) + ' ' + f(-bottom); }
    out.push('L' + f(s.L - .05) + ' ' + f(-(bottom + .1)) + arch(s.rear) + arch(s.front) + 'L' + f(.05) + ' ' + f(-(bottom + .06)) + 'Z');
    var win = [], a = s.t.a + .035, b = s.t.d - (s.t.d > .92 ? .045 : .05);
    for (i = 0; i <= 40; i++) { x = mix(a, b, i / 40); y = curve(roof, x) - .075; win.push([x * s.L, Math.max(y, s.y(s.t.belt) + .03)]); }
    var glass = 'M' + win.map(function (p) { return f(p[0]) + ' ' + f(-p[1]); }).join('L') + 'L' + f(b * s.L) + ' ' + f(-(s.y(s.t.belt) + .03)) + 'L' + f(a * s.L) + ' ' + f(-(s.y(s.t.belt) + .03)) + 'Z';
    return { body: out.join(''), glass: glass, wheels: [[(s.front + s.L / 2) * 1000, s.R * 1000], [(s.rear + s.L / 2) * 1000, s.R * 1000]] };
  };
  function draw2d(d, cls) {
    var o = CC.outline(d);
    return '<g class="' + (cls || '') + '"><path class="cz-body" d="' + o.body + '"/><path class="cz-glass" d="' + o.glass + '"/>' + o.wheels.map(function (w) {
      return '<circle class="cz-tyre" cx="' + w[0].toFixed(0) + '" cy="' + (-w[1]).toFixed(0) + '" r="' + w[1].toFixed(0) + '"/><circle class="cz-rim" cx="' + w[0].toFixed(0) + '" cy="' + (-w[1]).toFixed(0) + '" r="' + (w[1] * .6).toFixed(0) + '"/>';
    }).join('') + '</g>';
  }

  // ------------------------------------------------------------------ Compare: true to size
  CC.silhouettes = function (el, json) {
    var data = JSON.parse(json), cars = data.cars, imp = data.imperial, maxL = 0, maxH = 0;
    cars = cars.filter(function (c) { return c.l && c.h && c.g; });
    if (!cars.length) { el.innerHTML = ''; return; }
    cars.forEach(function (c) { maxL = Math.max(maxL, c.l); maxH = Math.max(maxH, c.h); });
    function m(mm) { return imp ? (mm / 25.4).toFixed(0) + ' in' : (mm / 1000).toFixed(2) + ' m'; }
    function small(mm) { return imp ? (mm / 25.4).toFixed(1) + ' in' : Math.round(mm) + ' mm'; }
    var W = maxL + 200, H = maxH + 240;
    el.innerHTML = cars.map(function (c) {
      var lines = '';
      for (var x = 0; x <= maxL; x += 1000) lines += '<path class="cz-grid" d="M' + x + ' 60V' + (-maxH - 60) + '"/>';
      return '<figure class="cz-fig"><svg viewBox="-100 ' + (-maxH - 100) + ' ' + W + ' ' + H + '" role="img" aria-label="' + esc(c.name + ': ' + m(c.l) + ' long, ' + m(c.h) + ' high, ' + small(c.g) + ' off the ground') + '">' + lines +
        '<path class="cz-ground" d="M-100 0H' + (maxL + 100) + '"/>' + draw2d(c) + '<path class="cz-dim" d="M0 70V120M' + c.l + ' 70V120M0 95H' + c.l + '"/></svg>' +
        '<figcaption><b>' + (c.href ? '<a href="' + esc(c.href) + '">' + esc(c.name) + '</a>' : esc(c.name)) + '</b><span>' + m(c.l) + ' long</span><span>' + m(c.h) + ' high</span><span>' + small(c.g) + ' clearance</span></figcaption></figure>';
    }).join('');
  };

  // ------------------------------------------------------------------ the 3D car
  function tube(T, NS, NP, uv) {   // an empty grid: NS stations along the car, NP points around it
    var geo = new T.BufferGeometry(), n = (NS + 1) * (NP + 1), idx = [], i, j, a;
    geo.setAttribute('position', new T.BufferAttribute(new Float32Array(n * 3), 3));
    geo.setAttribute('uv', new T.BufferAttribute(new Float32Array(n * 2), 2));
    for (i = 0; i < NS; i++) for (j = 0; j < NP; j++) { a = i * (NP + 1) + j; idx.push(a, a + NP + 1, a + 1, a + 1, a + NP + 1, a + NP + 2); }
    geo.setIndex(idx);
    return geo;
  }
  function sgnpow(v, p) { return (v < 0 ? -1 : 1) * Math.pow(Math.abs(v), p); }
  function fill(geo, NS, NP, at) {   // at(u) -> {x, y0, y1, w, tum, p}: underside, top, half width, how much narrower on top
    var P = geo.attributes.position.array, U = geo.attributes.uv.array, k = 0, q = 0;
    for (var i = 0; i <= NS; i++) {
      var u = .5 - .5 * Math.cos(Math.PI * i / NS), s = at(u), my = (s.y0 + s.y1) / 2, hy = (s.y1 - s.y0) / 2;
      for (var j = 0; j <= NP; j++) {
        var f = j / NP * Math.PI * 2, c = sgnpow(Math.cos(f), s.p), v = sgnpow(Math.sin(f), s.p), up = (v + 1) / 2;
        P[k++] = s.x + (s.bow || 0) * c * c; P[k++] = my + hy * v; P[k++] = c * s.w * (1 - s.tum * up * up - (s.sill || 0) * (1 - up) * (1 - up));
        U[q++] = u; U[q++] = 1 - j / NP;
      }
    }
    geo.attributes.position.needsUpdate = geo.attributes.uv.needsUpdate = true;
    geo.computeVertexNormals();
    // the seam (first and last point around) shares its normal, or a line shows along the side
    var N = geo.attributes.normal.array, w = (NP + 1) * 3;
    for (i = 0; i <= NS; i++) for (j = 0; j < 3; j++) { var m = (N[i * w + j] + N[i * w + NP * 3 + j]) / 2; N[i * w + j] = N[i * w + NP * 3 + j] = m; }
    geo.computeBoundingSphere();
  }
  function room(ctx) {   // soft studio light for the paint: a few bright panels, no picture file
    var T = ctx.THREE, sc = new T.Scene(), g = new T.PMREMGenerator(ctx.renderer);
    sc.background = new T.Color(0x8d989f);
    function panel(x, y, z, w, h, c) { var m = new T.Mesh(new T.PlaneGeometry(w, h), new T.MeshBasicMaterial({ color: new T.Color(c, c, c), side: T.DoubleSide })); m.position.set(x, y, z); m.lookAt(0, 0, 0); sc.add(m); }
    panel(0, 9, 1, 16, 5, 6); panel(-9, 4, 7, 5, 7, 3); panel(9, 3, 6, 3, 8, 2.2); panel(0, -7, 0, 30, 30, .22); panel(0, 3, -10, 22, 3, 1.4);
    var tex = g.fromScene(sc, .03).texture; g.dispose();
    return tex;
  }
  function Car(ctx) {
    var T = ctx.THREE, NS = 72, NP = 48, group = new T.Group(), self = { group: group, wheels: [] };
    var bodyGeo = tube(T, NS, NP), cabGeo = tube(T, 56, NP);
    var paintCv = document.createElement('canvas'), cabCv = document.createElement('canvas');
    paintCv.width = cabCv.width = 1024; paintCv.height = cabCv.height = 512;
    function tex(cv) { var t = new T.CanvasTexture(cv); t.colorSpace = T.SRGBColorSpace; t.anisotropy = 4; return t; }
    var pt = tex(paintCv), ct = tex(cabCv);
    var paint = new T.MeshPhysicalMaterial({ map: pt, roughness: .42, metalness: .15, clearcoat: .8, clearcoatRoughness: .16, envMapIntensity: .75 });
    var cab = new T.MeshPhysicalMaterial({ map: ct, roughness: .22, metalness: .1, clearcoat: 1, clearcoatRoughness: .06, envMapIntensity: .95 });
    var rubber = new T.MeshStandardMaterial({ color: 0x17191b, roughness: .92 }), dark = new T.MeshStandardMaterial({ color: 0x0b0d0e, roughness: 1 });
    var alloy = new T.MeshStandardMaterial({ color: 0xc4cbd0, roughness: .32, metalness: .75 }), driven = new T.MeshStandardMaterial({ color: 0xd9541e, roughness: .4, metalness: .35 });
    var trim = new T.MeshStandardMaterial({ color: 0x24292d, roughness: .8 });
    group.add(new T.Mesh(bodyGeo, paint), new T.Mesh(cabGeo, cab));
    var lamp = new T.MeshStandardMaterial({ color: 0xf4f8fa, emissive: 0xdfeaf0, emissiveIntensity: .7, roughness: .2 }), tail = new T.MeshStandardMaterial({ color: 0xb3241a, emissive: 0x7d130c, emissiveIntensity: .7, roughness: .3 });
    var box = new T.BoxGeometry(1, 1, 1), bits = {}; [['f0', lamp], ['f1', lamp], ['r0', tail], ['r1', tail], ['grille', dark], ['rear', dark]].forEach(function (b) { var m = new T.Mesh(box, b[1]); group.add(m); bits[b[0]] = m; });
    // wheels, built once at radius 1
    var tyreG = new T.TorusGeometry(.8, .2, 14, 44), faceG = new T.CylinderGeometry(.66, .66, .12, 40), hubG = new T.CylinderGeometry(.13, .15, .2, 20), lipG = new T.TorusGeometry(.655, .035, 8, 44);
    faceG.rotateX(Math.PI / 2); hubG.rotateX(Math.PI / 2);
    var spoke = new T.BoxGeometry(.1, .56, .08), archG = new T.CircleGeometry(1.15, 40, -.1 * Math.PI, 1.2 * Math.PI), flareG = new T.TorusGeometry(1.15, .055, 8, 30, Math.PI * 1.02);
    [0, 1, 2, 3].forEach(function (i) {
      var side = i % 2 ? 1 : -1, w = new T.Group(), spin = new T.Group(), front = i < 2;
      var tyre = new T.Mesh(tyreG, rubber); tyre.scale.z = 1.05;
      spin.add(tyre, new T.Mesh(faceG, dark));
      var rim = [];
      for (var s = 0; s < 5; s++) { var m = new T.Mesh(spoke, alloy); m.position.set(Math.sin(s * 1.2566) * .33, Math.cos(s * 1.2566) * .33, side * .15); m.rotation.z = -s * 1.2566; spin.add(m); rim.push(m); }
      var hub = new T.Mesh(hubG, alloy), lip = new T.Mesh(lipG, alloy); hub.position.z = side * .12; lip.position.z = side * .17; rim.push(hub, lip); spin.add(hub, lip);
      w.add(spin);
      var arch = new T.Mesh(archG, dark), flare = new T.Mesh(flareG, trim); if (side < 0) arch.rotation.y = Math.PI;
      flare.rotation.z = -.03;
      group.add(w, arch, flare);
      self.wheels.push({ g: w, spin: spin, rim: rim, side: side, front: front, arch: arch, flare: flare });
    });
    function paintIt(s, color, glass) {   // doors, lights and windows, drawn on the unrolled skin (x = along the car, y = around it)
      var c = paintCv.getContext('2d'), k = cabCv.getContext('2d'), W = 1024, H = 512, t = s.t;
      function row(deg) { return deg / 360 * H; }
      c.fillStyle = color; c.fillRect(0, 0, W, H);
      var clad = mix(218, 196, ease((s.g - .15) / .07)); c.fillStyle = '#262b2f'; c.fillRect(0, row(clad), W, row(540 - 2 * clad));
      [0, 1].forEach(function (far) {   // both sides: 0 = around 0 degrees, 1 = around 180
        function y(deg) { return far ? row(180 - deg) : row((deg + 360) % 360); }
        c.strokeStyle = 'rgba(0,0,0,.5)'; c.lineWidth = 2.4;
        var a = t.a + .06, b = Math.min(t.d - .06, (s.rear + s.L / 2) / s.L - .015), mid = (a + b) / 2 + .01;
        if (t.d < .7) b = t.d - .005;
        [a, mid, b].forEach(function (u) { [[2, 40], [-34, -1]].forEach(function (r) { c.beginPath(); c.moveTo(u * W, y(r[0])); c.lineTo(u * W, y(r[1])); c.stroke(); }); });
        c.fillStyle = 'rgba(0,0,0,.45)';
        [mid - .035, b - .035].forEach(function (u) { var q = y(16); c.fillRect(u * W - 6, q - 2, 24, 4); });
      });
      k.fillStyle = color; k.fillRect(0, 0, W, H);
      var A = t.a, D = t.d, uu = function (x) { return clamp((x - A) / (D - A), 0, 1); }, r1 = uu(t.b), r2 = uu(t.c);
      k.fillStyle = glass;
      function quad(u0, u1, u2, u3, d0, d1) { [0, 1, 2].forEach(function (far) { var y0 = far === 1 ? row(180 - d0) : row(d0) + (far ? H : 0), y1 = far === 1 ? row(180 - d1) : row(d1) + (far ? H : 0); k.beginPath(); k.moveTo(u0 * W, y0); k.lineTo(u1 * W, y1); k.lineTo(u2 * W, y1); k.lineTo(u3 * W, y0); k.closePath(); k.fill(); }); }
      k.fillRect(.0, row(50), (r1 - .015) * W, row(80));                       // windshield
      k.fillRect((r2 + .02) * W, row(50), (1 - r2) * W, row(80));              // rear window
      var p1 = r1 * .5, end = Math.min(.95, r2 + (1 - r2) * .42), half = mix(p1, end, .52);
      quad(p1 * .55, p1 + .07, half - .012, half - .012, -7, 38);               // side windows, a pillar between them
      quad(half + .012, half + .012, end - .04, end + .02, -7, 38);
      pt.needsUpdate = ct.needsUpdate = true;
    }
    self.colors = function (color, glass, accent) { self.c = [color, glass]; driven.color.set(accent); if (self.s) paintIt(self.s, color, glass); };
    self.set = function (d) {
      var s = self.s = shape(d), up = topLine(s), roof = roofLine(s), t = s.t;
      fill(bodyGeo, NS, NP, function (u) {
        var end = Math.pow(Math.max(0, 1 - Math.pow(Math.abs(2 * u - 1), 9)), .3), lift = .1 * Math.pow(Math.abs(2 * u - 1), 6), top = curve(up, u), bot = s.g + lift;
        return { x: s.x(u), y0: bot, y1: Math.max(bot + .1, top), w: s.W / 2 * mix(.72, 1, end) * (u === 0 || u === 1 ? .0 : 1), tum: .07, sill: .1, p: .46, bow: (u < .5 ? 1 : -.7) * .17 * Math.pow(Math.abs(2 * u - 1), 5) };
      });
      fill(cabGeo, 56, NP, function (u) {
        var x = mix(t.a, t.d, u), top = curve(roof, x), base = s.y(t.belt) - .1;
        return { x: s.x(x), y0: base, y1: Math.max(base + .02, top), w: s.W / 2 * .93 * mix(.9, 1, ease(Math.min(u, 1 - u) * 5)), tum: .2, p: .5 };
      });
      [-1, 1].forEach(function (d, i) {
        var f = bits['f' + i], q = bits['r' + i], lh = s.B * .055;
        f.scale.set(.05, lh, s.W * .17); f.position.set(-s.L / 2 + .068, s.y(t.hood * .74), d * s.W * .235); f.rotation.y = d * .3;
        q.scale.set(.05, lh, s.W * .17); q.position.set(s.L / 2 - .046, s.y(t.deck * .8), d * s.W * .24); q.rotation.y = -d * .22;
      });
      bits.grille.scale.set(.06, s.B * .1, s.W * .34); bits.grille.position.set(-s.L / 2 + .028, s.y(.2), 0);
      bits.rear.scale.set(.06, s.B * .08, s.W * .3); bits.rear.position.set(s.L / 2 - .028, s.y(.15), 0);
      self.wheels.forEach(function (w) {
        var x = w.front ? s.front : s.rear, z = w.side * (s.W / 2 - s.R * .1);
        w.g.position.set(x, s.R, z); w.g.scale.setScalar(s.R);
        w.arch.position.set(x, s.R + .01, w.side * (s.W / 2 - .006)); w.arch.scale.setScalar(s.R);
        w.flare.position.set(x, s.R + .01, w.side * (s.W / 2 - .006)); w.flare.scale.set(s.R, s.R, s.R);
      });
      var sig = [t.a, t.b, t.c, t.d, s.rear / s.L].map(function (v) { return v.toFixed(2); }).join();
      if (self.c && sig !== self.sig) { self.sig = sig; paintIt(s, self.c[0], self.c[1]); }
      return s;
    };
    self.drive = function (kind) {   // the driven wheels wear the accent colour
      self.wheels.forEach(function (w) { var on = kind === 'AWD' || kind === '4WD' || (kind === 'FWD' && w.front) || (kind === 'RWD' && !w.front); w.on = on; w.rim.forEach(function (m) { m.material = on ? driven : alloy; }); });
    };
    self.roll = function (a) { self.wheels.forEach(function (w) { w.spin.rotation.z = a; }); };
    return self;
  }

  // the scene both pages use: car, road, snow, slope, and measuring lines that belong to the drawing
  function scene(host, opt) {
    var st = { want: opt.dims, now: null, drive: opt.drive || '', snow: false, steep: false, speed: 0, roll: 0, tilt: 0, yaw: opt.yaw === undefined ? .5 : opt.yaw, drag: 0, snowAmt: 0, t: 0 }, handle, api = {};
    var labels = {};
    ['l', 'h', 'g'].forEach(function (k) { var e = document.createElement('span'); e.className = 'cz-lab cz-lab-' + k; e.setAttribute('aria-hidden', 'true'); host.appendChild(e); labels[k] = e; });
    handle = window.ND.stage(host, { fov: 27, camera: [0, 2.1, 11], look: [0, .74, 0], build: function (ctx) {
      var T = ctx.THREE, world = new T.Group(), car = Car(ctx), sc = ctx.scene;
      sc.environment = room(ctx);
      sc.add(world); world.add(car.group);
      var key = new T.DirectionalLight(0xffffff, 1.9), rim = new T.DirectionalLight(0xbfd9ee, 1.1), amb = new T.HemisphereLight(0xffffff, 0x8b9298, .55);
      key.position.set(-4, 7, 6); rim.position.set(5, 4, -6); sc.add(key, rim, amb);
      // contact shadow
      var cv = document.createElement('canvas'); cv.width = 256; cv.height = 128; var g = cv.getContext('2d'), gr = g.createRadialGradient(64, 64, 6, 64, 64, 62);
      gr.addColorStop(0, 'rgba(8,12,15,.62)'); gr.addColorStop(.55, 'rgba(8,12,15,.4)'); gr.addColorStop(1, 'rgba(8,12,15,0)'); g.scale(2, 1); g.fillStyle = gr; g.fillRect(0, 0, 128, 128);
      var shadow = new T.Mesh(new T.PlaneGeometry(1, 1), new T.MeshBasicMaterial({ map: new T.CanvasTexture(cv), transparent: true, depthWrite: false })); shadow.rotation.x = -Math.PI / 2; shadow.position.y = .006; shadow.renderOrder = 2; world.add(shadow);
      // the road: a slab with a real edge, dashes and posts that pass by
      var roadM = new T.MeshStandardMaterial({ color: 0xd9dcd5, roughness: .95 }), slab = new T.Mesh(new T.BoxGeometry(15, .12, 3.6), roadM); slab.position.y = -.062; world.add(slab);
      var dashM = new T.MeshStandardMaterial({ color: 0xffffff, roughness: .8 }), dashes = [], i;
      for (i = 0; i < 9; i++) { var ds = new T.Mesh(new T.BoxGeometry(.8, .006, .08), dashM); ds.position.set(i * 1.7 - 6.8, .002, 1.45); world.add(ds); dashes.push(ds); }
      var postM = new T.MeshStandardMaterial({ color: 0xd9541e, roughness: .6 }), posts = [];
      for (i = 0; i < 4; i++) { var ps = new T.Mesh(new T.CylinderGeometry(.03, .035, .85, 10), postM); ps.position.set(i * 3.8 - 6.6, .42, -1.62); world.add(ps); posts.push(ps); }
      // snow: a white layer that grows, flakes, and what the driven wheels throw up
      var snowM = new T.MeshStandardMaterial({ color: 0xffffff, roughness: 1, transparent: true, opacity: 0 }), layer = new T.Mesh(new T.BoxGeometry(15, .05, 3.6), snowM); layer.position.y = -.02; world.add(layer);
      var N = ctx.small ? 160 : 320, fp = new Float32Array(N * 3), seed = []; for (i = 0; i < N; i++) { seed.push([Math.random(), Math.random(), Math.random()]); }
      var dotC = document.createElement('canvas'); dotC.width = dotC.height = 32; var dg = dotC.getContext('2d'), dr = dg.createRadialGradient(16, 16, 1, 16, 16, 15); dr.addColorStop(0, '#fff'); dr.addColorStop(.6, 'rgba(255,255,255,.9)'); dr.addColorStop(1, 'rgba(255,255,255,0)'); dg.fillStyle = dr; dg.fillRect(0, 0, 32, 32);
      var dotT = new T.CanvasTexture(dotC), fg = new T.BufferGeometry(); fg.setAttribute('position', new T.BufferAttribute(fp, 3));
      var flakes = new T.Points(fg, new T.PointsMaterial({ map: dotT, size: .055, transparent: true, depthWrite: false, opacity: 0, color: 0xffffff })); flakes.frustumCulled = false; sc.add(flakes);
      var M = 70, pp = new Float32Array(M * 3), puffs = []; for (i = 0; i < M; i++) { puffs.push({ life: 0 }); pp[i * 3 + 1] = -9; }
      var pg = new T.BufferGeometry(); pg.setAttribute('position', new T.BufferAttribute(pp, 3)); var spray = new T.Points(pg, new T.PointsMaterial({ map: dotT, size: .13, transparent: true, depthWrite: false, opacity: .85, color: 0xffffff })); spray.frustumCulled = false; world.add(spray);
      // measuring lines
      var lineM = new T.LineBasicMaterial({ color: 0x50585e }), hotM = new T.LineBasicMaterial({ color: 0xd9541e }), lg = new T.BufferGeometry(), hg = new T.BufferGeometry();
      lg.setAttribute('position', new T.BufferAttribute(new Float32Array(12 * 3), 3)); hg.setAttribute('position', new T.BufferAttribute(new Float32Array(6 * 3), 3));
      var lines = new T.LineSegments(lg, lineM), hot = new T.LineSegments(hg, hotM); lines.frustumCulled = hot.frustumCulled = false; world.add(lines, hot);
      function measure(s) {
        var a = lg.attributes.position.array, b = hg.attributes.position.array, z = s.W / 2 + .42, x0 = -s.L / 2, x1 = s.L / 2, xh = x1 + .38, i = 0;
        [x0, .02, z, x1, .02, z, x0, .02, z - .12, x0, .02, z + .12, x1, .02, z - .12, x1, .02, z + .12, xh, 0, z - .42, xh, s.H, z - .42, xh - .14, s.H, z - .42, xh + .1, s.H, z - .42, xh - .1, 0, z - .42, xh + .1, 0, z - .42].forEach(function (v) { a[i++] = v; });
        i = 0; var gx = (s.front + s.rear) / 2, gz = s.W / 2 + .03;
        [gx, 0, gz, gx, s.g, gz, gx - .5, s.g, gz, gx + .5, s.g, gz, gx - .5, .004, gz, gx + .5, .004, gz].forEach(function (v) { b[i++] = v; });
        lg.attributes.position.needsUpdate = hg.attributes.position.needsUpdate = true;
        st.at = { l: new T.Vector3(-s.L * (host.clientWidth < 560 ? .4 : .27), .02, z + .1), h: new T.Vector3(xh + .06, s.H * .62, z - .42), g: new T.Vector3(gx, s.g * .5, gz + .02) };
      }
      function tint() {
        var dk = document.documentElement.getAttribute('data-theme') === 'dark' || (document.documentElement.getAttribute('data-theme') !== 'light' && window.matchMedia('(prefers-color-scheme: dark)').matches);
        st.dark = dk;
        car.colors(dk ? '#3b7cae' : '#25689a', '#0e151a', dk ? '#f07a45' : '#d9541e');
        roadM.color.set(dk ? 0x2a3238 : 0xd3d7cf); dashM.color.set(dk ? 0x6b777f : 0xffffff); lineM.color.set(dk ? 0xa5adb2 : 0x50585e); hotM.color.set(dk ? 0xf07a45 : 0xc7470f); postM.color.copy(hotM.color);
        snowM.color.set(dk ? 0xc9d6de : 0xfbfdfd); flakes.material.color.set(dk ? 0xffffff : 0x9fb3c0); spray.material.color.set(dk ? 0xffffff : 0xb9c9d3); ctx.renderer.toneMappingExposure = dk ? .92 : 1.02;
      }
      ctx.renderer.toneMapping = T.ACESFilmicToneMapping; ctx.renderer.outputColorSpace = T.SRGBColorSpace;
      tint(); var obs = new MutationObserver(function () { tint(); handle.redraw(); }); obs.observe(document.documentElement, { attributes: true, attributeFilter: ['data-theme'] });
      var v3 = new T.Vector3(), dist = 11, lastDrive = null;
      function place(name, on) {
        var e = labels[name], p = st.at && st.at[name]; if (!p) return;
        v3.copy(p); world.localToWorld(v3); v3.project(ctx.camera);
        e.style.transform = 'translate(-50%,-50%) translate(' + ((v3.x * .5 + .5) * host.clientWidth).toFixed(1) + 'px,' + ((-v3.y * .5 + .5) * host.clientHeight).toFixed(1) + 'px)';
        e.style.opacity = on ? 1 : 0;
      }
      function step(dt) {
        var moving = !ctx.still && (st.snow || st.steep), k = ctx.still ? 1 : 1 - Math.exp(-dt * 9), d = st.want, n = st.now, changed = !n, key;
        if (!n) n = st.now = { l: d.l, w: d.w, h: d.h, g: d.g, wb: d.wb, body: d.body };
        ['l', 'w', 'h', 'g', 'wb'].forEach(function (key) { if (d[key] === undefined || d[key] === null) return; var v = mix(n[key] || d[key], d[key], k); if (Math.abs(v - d[key]) < .6) v = d[key]; if (v !== n[key]) { n[key] = v; changed = true; } });
        if (n.body !== d.body) { n.body = d.body; changed = true; }
        if (changed) { var s = car.set(n); measure(s); shadow.scale.set(s.L * 1.12, s.W * 1.7, 1); st.s = s; }
        if (st.drive !== lastDrive) { car.drive(st.drive); lastDrive = st.drive; }
        st.speed = mix(st.speed, moving ? (st.steep ? 1.5 : 2.4) : 0, 1 - Math.exp(-dt * 1.8)); if (!moving && st.speed < .01) st.speed = 0;
        st.tilt = mix(st.tilt, st.steep ? -.19 : 0, ctx.still ? 1 : 1 - Math.exp(-dt * 3)); st.snowAmt = mix(st.snowAmt, st.snow ? 1 : 0, ctx.still ? 1 : 1 - Math.exp(-dt * 2.5));
        st.roll += st.speed * dt / st.s.R; car.roll(st.roll);
        st.t += dt;
        var bob = st.speed * .004; car.group.position.y = Math.sin(st.t * 9) * bob; car.group.rotation.z = Math.sin(st.t * 5.3) * bob * .5 + st.speed * .004;
        dashes.forEach(function (m) { m.position.x += st.speed * dt; if (m.position.x > 7) m.position.x -= 15.3; m.visible = st.snowAmt < .6; });
        posts.forEach(function (m) { m.position.x += st.speed * dt; if (m.position.x > 7.2) m.position.x -= 15.2; });
        snowM.opacity = st.snowAmt; layer.visible = st.snowAmt > .02; layer.position.y = -.05 + st.snowAmt * .045;
        flakes.material.opacity = st.snowAmt * .95; flakes.visible = st.snowAmt > .02;
        if (flakes.visible) { for (var i = 0; i < N; i++) { var q = seed[i], y = (q[1] + st.t * (.1 + q[2] * .07)) % 1; fp[i * 3] = ((q[0] + st.t * (.012 + st.speed * .02)) % 1 - .5) * 12 + Math.sin(st.t + q[2] * 9) * .12; fp[i * 3 + 1] = 3.6 - y * 3.7; fp[i * 3 + 2] = (q[2] - .5) * 5; } fg.attributes.position.needsUpdate = true; }
        spray.visible = st.snowAmt > .3 && st.speed > .4;
        if (spray.visible) {
          for (i = 0; i < M; i++) {
            var pu = puffs[i];
            if (pu.life <= 0) { if (Math.random() < dt * 2.2) { var on = car.wheels.filter(function (w) { return w.on; }), w = on[Math.floor(Math.random() * on.length)]; if (w) { pu.life = .7 + Math.random() * .5; pu.x = w.g.position.x + st.s.R * .7; pu.y = .06; pu.z = w.g.position.z + w.side * .08 + (Math.random() - .5) * .16; pu.vx = 1.1 + Math.random() * 1.2; pu.vy = .7 + Math.random() * .8; } } }
            else { pu.life -= dt; pu.vy -= 2.6 * dt; pu.x += (pu.vx + st.speed * .3) * dt; pu.y += pu.vy * dt; if (pu.y < 0) pu.life = 0; }
            pp[i * 3] = pu.x || 0; pp[i * 3 + 1] = pu.life > 0 ? pu.y : -9; pp[i * 3 + 2] = pu.z || 0;
          }
          pg.attributes.position.needsUpdate = true;
        }
        var show = st.speed < .25 && !st.steep; lines.visible = hot.visible = show;
        world.rotation.z = st.tilt; world.rotation.y = st.yaw + st.drag + (ctx.still || opt.quiet ? 0 : Math.sin(st.t * .35) * .035);
        world.updateMatrixWorld(true);
        place('l', show); place('h', show); place('g', show);
      }
      function fit(w, h) {   // the car (up to 6 m) stays whole at any window shape
        var half = 3.35, need = half / Math.tan(ctx.camera.fov * Math.PI / 360) / Math.min(1.9, w / h) * 1.04; dist = clamp(need, 7.6, 24);
        ctx.camera.position.set(0, dist * .23 + .5, dist); ctx.camera.lookAt(0, .78, 0); ctx.camera.updateMatrixWorld();
      }
      return { frame: function (t, dt) { step(dt); }, resize: fit, dispose: function () { obs.disconnect(); } };
    } });
    // drag sideways to look around; up and down still scrolls the page
    var from = null;
    function down(e) { from = [e.clientX, st.drag]; }
    function move(e) { if (!from) return; st.drag = clamp(from[1] + (e.clientX - from[0]) * .006, -1.6, 1.6); if (calm() && handle) handle.redraw(); }
    function up() { from = null; }
    host.addEventListener('pointerdown', down); window.addEventListener('pointermove', move); window.addEventListener('pointerup', up); window.addEventListener('pointercancel', up);
    api.set = function (k, v) { st[k] = v; if (handle) handle.redraw(); };
    api.label = function (k, text) { labels[k].textContent = text; };
    api.destroy = function () { window.removeEventListener('pointermove', move); window.removeEventListener('pointerup', up); window.removeEventListener('pointercancel', up); if (handle) handle.dispose(); };
    return api;
  }
  function still(d) {   // the flat drawing that stands there until 3D runs, and for good without it
    return '<div class="nd-still cz-still"><svg viewBox="-250 ' + (-d.h - 350) + ' ' + (d.l + 500) + ' ' + (d.h + 600) + '" aria-hidden="true"><path class="cz-ground" d="M-250 0H' + (d.l + 250) + '"/>' + draw2d(d) + '</svg></div>';
  }
  function metric() { try { return window.localStorage.getItem('cc.units') !== 'imperial'; } catch (e) { return true; } }
  function long(mm) { return metric() ? (mm / 1000).toFixed(2) + ' m' : (mm / 25.4 / 12).toFixed(1) + ' ft'; }
  function short(mm) { return metric() ? Math.round(mm) + ' mm' : (mm / 25.4).toFixed(1) + ' in'; }

  // ------------------------------------------------------------------ the landing page's shaper
  CC.shaper = function (el, open) {
    var S = { l: 4700, h: 1640, g: 180, drive: '', on: {} }, cars = null, alive = true;
    var F = { l: { name: 'Length', lo: 3600, hi: 5950, word: 'up to', step: 10, fmt: long, key: 'length' }, h: { name: 'Height', lo: 1290, hi: 2050, word: 'up to', step: 5, fmt: long, key: 'height' }, g: { name: 'Ground clearance', lo: 95, hi: 280, word: 'at least', step: 1, fmt: short, key: 'ground' } };
    function width() { return mix(1700, 2010, clamp((S.l - 3600) / 2200, 0, 1)); }
    function dims() { return { l: S.l, h: Math.max(S.h, S.g + 1080), g: S.g, w: width(), wb: null, body: '' }; }
    el.innerHTML = '<div class="cz-stage nd-stage">' + still(dims()) + '<div class="cz-modes" role="group" aria-label="Where it drives"><button type="button" data-m="snow" aria-pressed="false">Snow</button><button type="button" data-m="steep" aria-pressed="false">Steep street</button></div></div>' +
      '<div class="cz-panel"><div class="cz-count"><p role="status" aria-live="polite"><b>268</b> <span>models in the table</span></p><button type="button" class="ui-btn primary cz-go">Show all the cars</button></div><div class="cz-controls">' +
      Object.keys(F).map(function (k) { var f = F[k]; return '<label class="cz-field" data-k="' + k + '"><span class="cz-name">' + f.name + '</span><output></output><input type="range" min="' + f.lo + '" max="' + f.hi + '" step="' + f.step + '" value="' + S[k] + '" aria-label="' + f.name + ', ' + f.word + '"></label>'; }).join('') +
      '<div class="cz-field"><span class="cz-name" id="cz-dr">Driven wheels</span><div class="cz-seg" role="group" aria-labelledby="cz-dr">' + [['', 'Any'], ['FWD', 'Front'], ['RWD', 'Rear'], ['AWD', 'All four']].map(function (d) { return '<button type="button" data-d="' + d[0] + '" aria-pressed="' + (d[0] ? 'false' : 'true') + '">' + d[1] + '</button>'; }).join('') + '</div></div></div>' +
      '<p class="cz-names"></p></div>';
    var stage = scene(el.querySelector('.cz-stage'), { dims: dims(), drive: '' }), num = el.querySelector('.cz-count b'), word = el.querySelector('.cz-count span'), go = el.querySelector('.cz-go'), names = el.querySelector('.cz-names');
    function fits(c) {
      var s = c.s;
      if (S.on.l && !(s.length <= S.l)) return false;
      if (S.on.h && !(s.height <= S.h)) return false;
      if (S.on.g && !(s.ground >= S.g)) return false;
      if (S.drive) { var d = s.drive || []; if (S.drive === 'AWD' ? d.indexOf('AWD') < 0 && d.indexOf('4WD') < 0 : d.indexOf(S.drive) < 0) return false; }
      return true;
    }
    function draw() {
      var any = S.drive || S.on.l || S.on.h || S.on.g, hit = cars ? cars.filter(fits) : null, n = hit ? hit.length : 268;
      Object.keys(F).forEach(function (k) { var b = el.querySelector('[data-k="' + k + '"]'); b.classList.toggle('on', !!S.on[k]); b.querySelector('output').textContent = S.on[k] ? F[k].word + ' ' + F[k].fmt(S[k]) : 'any'; b.querySelector('input').setAttribute('aria-valuetext', F[k].word + ' ' + F[k].fmt(S[k])); });
      num.textContent = n; word.textContent = any ? (n === 1 ? 'real model fits' : 'real models fit') : 'models in the table';
      go.textContent = !any ? 'Show all the cars' : n ? 'Show ' + (n === 1 ? 'this car' : 'these ' + n + ' cars') : 'Nothing fits: start again'; go.disabled = !cars && any;
      names.textContent = !any ? 'Drag a slider. This car has no brand: it only takes the size you give it.' : !hit ? 'Loading the table…' : n ? hit.slice().sort(function (a, b) { return (a.s.price || 9e9) - (b.s.price || 9e9); }).slice(0, 4).map(function (c) { return c.s.make + ' ' + c.s.model; }).join(', ') + (n > 4 ? ' and ' + (n - 4) + ' more' : '') : 'No real car is that short, low and high off the ground at once.';
      stage.set('want', dims()); stage.set('drive', S.drive);
      stage.label('l', long(S.l)); stage.label('h', long(S.h)); stage.label('g', short(S.g));
    }
    el.addEventListener('input', function (e) { var b = e.target.closest('[data-k]'); if (!b) return; var k = b.getAttribute('data-k'); S[k] = +e.target.value; S.on[k] = true; draw(); });
    el.addEventListener('click', function (e) {
      var m = e.target.closest('[data-m]'), d = e.target.closest('[data-d]');
      if (m) { var on = m.getAttribute('aria-pressed') !== 'true'; m.setAttribute('aria-pressed', on ? 'true' : 'false'); stage.set(m.getAttribute('data-m'), on); }
      if (d) { S.drive = d.getAttribute('data-d'); el.querySelectorAll('[data-d]').forEach(function (b) { b.setAttribute('aria-pressed', b === d ? 'true' : 'false'); }); draw(); }
      if (e.target.closest('.cz-go')) {
        var hit = cars ? cars.filter(fits).length : 1;
        if (!hit) { S = { l: 4700, h: 1640, g: 180, drive: '', on: {} }; Object.keys(F).forEach(function (k) { el.querySelector('[data-k="' + k + '"] input').value = S[k]; }); el.querySelectorAll('[data-d]').forEach(function (b) { b.setAttribute('aria-pressed', b.getAttribute('data-d') ? 'false' : 'true'); }); draw(); return; }
        var f = {}; if (S.on.l) f.length = [null, S.l]; if (S.on.h) f.height = [null, S.h]; if (S.on.g) f.ground = [S.g, null]; if (S.drive) f.drive = S.drive === 'AWD' ? ['AWD', '4WD'] : [S.drive];
        open(Object.keys(f).length ? CC.encodeState({ f: f, cols: ['body', 'price', 'length', 'height', 'ground', 'drive', 'fuel'] }) : '');
      }
    });
    draw();
    return { data: function (json) { if (!alive) return; try { cars = JSON.parse(json).cars; } catch (e) { return; } draw(); }, destroy: function () { alive = false; stage.destroy(); } };
  };

  CC.carStage = function (el, json) {
    var d = JSON.parse(json); el.classList.add('nd-stage', 'cz-stage'); el.innerHTML = still(d);
    var s = scene(el, { dims: d, drive: d.drive || '', quiet: true });
    s.label('l', long(d.l)); s.label('h', long(d.h)); s.label('g', short(d.g));
    return s;
  };
})();
