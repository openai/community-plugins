"use strict";

// Keep a compact, tested copy of the recorded measurements so the review works
// directly from disk, including browsers that block requests between file URLs.
// Each row is [id, panel, board, opening width, opening X, connector X,
// measured distance, overlap volume]. All lengths are mm and volumes are mm³.
const recorded = [
  ["baseline", "a", "a", 13, 0, 0, 1.5, 0],
  ["shifted", "a", "b", 13, 0, 2, 0, 4],
  ["corrected", "b", "b", 13, 2, 2, 1.5, 0],
  ["wide", "wide", "b", 16, 0, 2, 1, 0],
  ["limit", "limit", "b", 13, 1, 2, 0.5, 0],
  ["contact", "contact", "b", 13, 0.5, 2, 0, 0]
];
const cases = recorded.map(([id, panel, board, width, center, x, gap, overlap]) =>
  ({id, panel, board, width, center, x, gap, overlap}));
const labels = ["Original", "Shifted", "Recentered", "Wide panel", "At limit", "Contact"];
const panels = {a: "Panel A", b: "Panel B", wide: "Wide panel", limit: "+1 mm panel", contact: "+0.5 mm panel"};
const decisions = [
  "Board A fits Panel A. The 13 mm opening clears J1 by 1.50 mm on each side. Keep this as the reference.",
  "J1 overlaps the right wall by 4.00 mm³. Confirm the board change first. If J1 must stay here, compare the panel options.",
  "For a new panel, moving the cutout 2 mm restores the original gap. Board B and the mounting holes stay fixed.",
  "The 16 mm opening already clears Board B by 1.00 mm. Use this variant unchanged if the wider opening is allowed.",
  "A 1 mm cutout shift is the smallest move that passes with Board B. There is no margin for variation.",
  "Moving the cutout 0.50 mm eliminates the overlap, but J1 still touches the wall. The required gap is missing."
];
const minimum = 0.5;
const el = id => document.getElementById(id);
const fmt = v => v.toFixed(2);
const signed = v => (v > 0 ? "+" : "") + fmt(v);
const round = v => Math.round(v * 10000) / 10000;
const isFront = () => el("front").getAttribute("aria-pressed") === "true";
let active = 1;

// All strings passed to the SVG constructors are local constants or numbers.
const rect = (x, y, w, h, fill, r = 0, extra = "") =>
  `<rect x="${x}" y="${y}" width="${w}" height="${h}" rx="${r}" fill="${fill}" ${extra}/>`;
const circle = (x, y, r, fill, extra = "") =>
  `<circle cx="${x}" cy="${y}" r="${r}" fill="${fill}" ${extra}/>`;
const path = (d, fill = "none", stroke = "none", width = 1, extra = "") =>
  `<path d="${d}" fill="${fill}" stroke="${stroke}" stroke-width="${width}" ${extra}/>`;
const text = (x, y, label, size, color = "#263d47", anchor = "start", extra = "") =>
  `<text x="${x}" y="${y}" font-size="${size}" fill="${color}" text-anchor="${anchor}" ${extra}>${label}</text>`;
const color = name => `url(#${name})`;
const grad = (id, colors, direction = "x1='0' y1='0' x2='100%' y2='90%'") =>
  `<linearGradient id="${id}" ${direction}>` + colors.map((hex, i) =>
    `<stop offset="${100 * i / (colors.length - 1)}%" stop-color="${hex}"/>`).join("") + "</linearGradient>";

function materials() {
  return `<defs>
    ${grad("panel", ["#fefefe", "#dbe4ea", "#d5dfe5", "#e9eef2", "#ccd7df", "#b6c4cd"])}
    ${grad("side", ["#9fb0bc", "#c6d2d8", "#f2f7f9", "#e5edf2", "#a3b6c2", "#6b7e89", "#526671"])}
    ${grad("rim", ["#6f8795", "#e9f1f4", "#91a5b1"])}
    ${grad("bore", ["#455966", "#617887", "#d7e4e9", "#e1ebf0"])}
    ${grad("pcb", ["#128578","#096d65","#0a635c","#064c4f"])}
    ${grad("gold", ["#cd8546", "#ffe7a7", "#e4ad59", "#9e642d"])}
    ${grad("chip", ["#485558", "#223134", "#142327"])}
    ${grad("jack", ["#a0aeb8", "#f2f7f9", "#99aeb9", "#e5edf0", "#a5b5bd"])}
    ${grad("lid", ["#f6fafc", "#cfdae2", "#e7eef1"])}
    ${grad("inner", ["#506377","#182932","#102027"])}
    <filter id="soft" x="-30%" y="-35%" width="175%" height="190%"><feGaussianBlur stdDeviation="10"/></filter>
    <pattern id="hatch" width=".35" height=".35" patternUnits="userSpaceOnUse" patternTransform="rotate(35)">
      <rect width=".35" height=".35" fill="#ffd0b9"/>
      <path d="M0 0V.35" stroke="#d0391b" stroke-width=".24"/>
    </pattern>
  </defs>`;
}

// Axonometric projection. X points right, Y goes through the wall, Z points up.
// The front view uses the same object coordinates with the sight line along Y.
function project(front) {
  const az = front ? 0 : 28 * Math.PI / 180;
  const elev = front ? 0 : 43 * Math.PI / 180;
  const unit = front ? 13.3 : 11.35;
  const X = [unit * Math.cos(az), unit * Math.sin(az) * Math.sin(elev)];
  const Y = [unit * Math.sin(az), -unit * Math.cos(az) * Math.sin(elev)];
  const Z = [0, -unit * Math.cos(elev)];
  const origin = front ? [400, 236] : [356, 269];
  const at = (x, y, z) => origin.map((v, i) => round(v + x * X[i] + y * Y[i] + z * Z[i]));
  const group = (a, b, o) => content =>
    `<g transform="matrix(${[...a, ...b, ...o].map(round).join(" ")})">${content}</g>`;
  const down = [0, -Z[1]];
  return {
    at, front,
    face: y => group(X, down, at(0, y, 0)),
    top: z => group(X, Y, at(0, 0, z)),
    right: x => group(Y, down, at(x, 0, 0))
  };
}

function box(cam, x, y, z, w, d, h, top, front, right) {
  return cam.face(y)(rect(x, -z - h, w, h, front)) +
    (cam.front ? "" : cam.right(x + w)(rect(y, -z - h, d, h, right)) +
      cam.top(z + h)(rect(x, y, w, d, top)));
}

function pcb(cam, cx) {
  if (cam.front) return cam.face(6)(rect(-18, 2, 36, 1.6, "#0a645b"));
  let out = "";
  const substrate = rect(-18, 6, 36, 24, "#054942", 2);
  for (let i = 9; i >= 0; i--) out += cam.top(-2 - i * 1.6 / 9)(substrate);
  let surface = rect(-18, 6, 36, 24, color("pcb"), 2, 'stroke="#2b998a" stroke-width=".09"');
  // Decorative solder mask lines and labels give the populated board orientation.
  surface += rect(-17.5, 6.5, 35, 23, "none", 1.5, 'stroke="#78b5a8" stroke-width=".055"');
  for (const x of [-15, 15]) for (const y of [9, 27]) {
    surface += circle(x, y, 2.13, "none", 'stroke="#a1d2c8" stroke-width=".08"');
    surface += circle(x, y, 1.69, color("gold")) + circle(x, y, 1.2, "#143132");
    surface += circle(x, y + .27, .92, "#8ab0ae");
  }
  for (let i = 0; i < 6; i++) {
    const x = -3 + i;
    surface += path(`M${x} 23V${24.6 + i * .45}l-2 2h${-7 + i}`, "none", "#77bd9b", .115, 'opacity=".5"');
    surface += path(`M${x + cx} 13.2v.8l${-cx} 1.35V17`, "none", "#9dd9ac", .10, 'opacity=".5"');
  }
  for (let i = 0; i < 4; i++) {
    const y = 14 + i * 3;
    surface += path(`M-10 ${y}h3L-5 ${y + 2}H-2`, "none", "#5fbc96", .13);
    surface += circle(-10, y, .9, color("gold"));
  }
  for (let i = 0; i < 8; i++) {
    surface += rect(cx - 3.825 + i, 12.4, .65, 1.6, color("gold"));
  }
  surface += path("M-6 11.5V15h1.5M6 11.5V15H4.5 M-4.7 18v-2.7H-2.5M2.5 24.7h2.2V22", "none", "#a4ddd0", .12);
  surface += `<g transform="translate(5.3 27.5) scale(1 -1)">${text(0, 0, "I/O   01", 1.4, "#c6ede0", "start", 'class="technical"')}</g>`;
  out += cam.top(-2)(surface);
  out += box(cam, -4, 16, -2, 8, 8, 1.2, color("chip"), "#111c1d", "#192628");
  out += cam.top(-.8)(circle(-2.9, 17.1, .45, "#78888c") +
    rect(-3.78, 16.22, 7.56, 7.56, "none", .2, 'stroke="#5a6a6d" stroke-width=".07"'));
  for (const y of [16, 21]) {
    out += box(cam, 9, y - 1.6, -2, 2, 3.2, 1.4, "#dfbb8a", "#a47e52", "#987042");
    out += cam.top(-.6)(rect(9, y - 1.6, 2, .54, color("jack")) +
      rect(9, y + 1.06, 2, .54, color("jack")));
  }
  return out;
}

function panel(cam, center, w) {
  const a = center - w / 2;
  const outline = "M-21 -10H21a3 3 0 0 1 3 3V7a3 3 0 0 1-3 3H-21a3 3 0 0 1-3-3V-7a3 3 0 0 1 3-3Z";
  const hole = (x, z, r) => `M${x - r} ${-z}a${r} ${r} 0 1 1 ${r * 2} 0a${r} ${r} 0 1 1 ${-r * 2} 0Z`;
  const cut = `M${a} -4h${w}v8h${-w}Z`;
  const face = outline + cut + hole(-12, 6, 1) + hole(-19, 0, 2.8) + hole(19, 0, 2.8);
  const eo = 'fill-rule="evenodd"';
  let out = "";
  // Project the bored plate in thin depth slices to retain true circular edges.
  if (!cam.front) {
    for (let i = 18; i >= 1; i--) {
      const r = i / 9 < .6 ? 2.8 : 1.6;
      const body = outline + cut + hole(-12, 6, 1) + hole(-19, 0, r) + hole(19, 0, r);
      out += cam.face(i / 9)(path(body, color("side"), i === 18 ? "#869aa4" : "none", .07, eo));
    }
  }
  let surface = path(face, color("panel"), "#8196a2", .092, eo);
  surface += rect(-23.82, -9.82, 47.64, 19.64, "none", 2.85, 'stroke="#ffffff" stroke-width=".055" opacity=".85"');
  for (const x of [-19, 19]) {
    surface += circle(x, 0, 2.8, color("bore"), 'stroke="#81939d" stroke-width=".09"');
    surface += circle(x + (cam.front ? 0 : .18), cam.front ? 0 : -.24, 2.38, color("rim"));
    surface += circle(x, 0, 1.6, color("inner"), 'stroke="#a0aeb5" stroke-width=".06"');
    surface += circle(x + (cam.front ? 0 : .36), cam.front ? 0 : -.53, cam.front ? 1.47 : .97, "#e5edef");
  }
  surface += circle(-12, -6, 1, color("inner"), 'stroke="#899ca4" stroke-width=".08"');
  surface += circle(-11.83, -6.24, .60, "#e9f0f2");
  surface += rect(a, -4, w, 8, "none", 0, 'stroke="#596f7a" stroke-width=".12"');
  return out + cam.face(0)(surface);
}

function connector(cam, x) {
  const face = rect(x - 5, -2, 10, 4, color("jack"), 0, 'stroke="#405462" stroke-width=".085"') +
    rect(x - 4.4, -1.4, 8.8, 2.8, "#34464d", 1.2) +
    rect(x - 4.25, -1.26, 8.5, 2.52, color("inner"), 1.1) +
    rect(x - 3.4, -.25, 6.8, .5, "#849296", .06);
  return box(cam, x - 5, -1.8, -2, 10, 1.8, 4, color("lid"), color("jack"), "#7b929d") + cam.face(-1.8)(face);
}

function renderModel(c, x, left, right, good) {
  const cam = project(isFront());
  const gap = Math.min(left, right);
  const highlight = good ? "#078068" : "#bf3a1b";
  const sign = right <= left ? 1 : -1;
  const edge = x + sign * c.width / 2;
  const plugEdge = c.x + sign * 5;
  const leftEdge = Math.min(edge, plugEdge);
  const focus = [edge, 0, -2];
  const title = "Board and enclosure, " + (cam.front ? "front projection" : "axonometric projection");
  const desc = `Panel opening ${c.width} mm wide at X ${fmt(x)}. Connector center X ${fmt(c.x)}. ` +
    (gap < 0 ? `Penetration ${fmt(-gap)} mm.` : `Horizontal gap ${fmt(gap)} mm.`);
  let svg = `<title id="model-title">${title}</title><desc id="model-desc">${desc}</desc>` + materials();
  if (!cam.front) {
    svg += `<g filter="url(#soft)" opacity=".17">${cam.face(0)(
      rect(-23, -8, 47, 20, "#2e4953", 3))}${cam.top(-5)(rect(-17, 6, 35, 23, "#2e4953", 2))}</g>`;
  }
  svg += pcb(cam, c.x) + box(cam, c.x - 5, 0, -2, 10, 12, 4, color("lid"), "#dbe2e9", "#677980");
  svg += panel(cam, x, c.width);
  // Highlight the section at the plane of the wall, then the protruding plug.
  const zone = rect(leftEdge, -2, Math.abs(gap), 4, gap < 0 ? color("hatch") : good ? "#73e3bd" : "#ffc498",
    0, `stroke="${highlight}" stroke-width=".105"`);
  svg += cam.face(0)(zone) + connector(cam, c.x);
  if (gap <= 0) svg += cam.face(0)(zone);
  if (gap === 0) svg += cam.face(0)(path(`M${edge} -2V2`, "none", highlight, .22));

  const leader = (point, x1, x2, y, label, align, stroke) => {
    const [ax, ay] = cam.at(...point);
    return path(`M${ax} ${ay}L${x1} ${y}H${x2}`, "none", stroke, 1.35) +
      circle(ax, ay, 4, stroke, 'stroke="#fff" stroke-width="1.3"') +
      text(x2, y - 10, label, 16, stroke, align, 'font-weight="550"');
  };
  const tag = gap < 0 ? `${fmt(-gap)} mm intrusion` : gap === 0 ? "Wall contact" : `${fmt(gap)} mm side gap`;
  if (cam.front) {
    svg += leader(focus, 355, 80, 423, tag, "start", highlight);
    svg += leader([-12, 0, 6], 191, 80, 60, "Datum Ø2", "start", "#465d68");
    svg += leader([19, 0, 2.8], 675, 721, 76, "2 × Ø3.2", "end", "#465d68");
    svg += path("M400 79V390", "none", "#79909b", 1, 'stroke-dasharray="11 4 2 4"');
  } else {
    svg += leader(focus, 332, 52, 404, tag, "start", highlight);
    svg += leader([-10, 23, -1.92], 251, 52, 85, "Populated PCB", "start", "#465d68");
    svg += leader([19, 0, 2.8], 680, 749, 266, "2 × Ø3.2", "end", "#465d68");
  }
  el("model").innerHTML = svg;
  el("zone").innerHTML = `<i class="key ${good ? "clear" : "collision"}"></i>` +
    (gap < 0 ? "Interference" : gap === 0 ? "Contact" : good ? "Clearance" : "Below minimum");
}

function renderSection(c, x, left, right) {
  const unit = 14;
  const a = 166 - c.width / 2 * unit;
  const b = 332 - a;
  const start = a + unit * left;
  const end = b - unit * right;
  const line = "#435c66";
  const verdictColor = v => v < minimum ? "#b5371e" : "#056c60";
  const side = (v, label) => v < 0 ? `${label} · ${fmt(-v)} mm overlap` : `${label} · ${fmt(v)} mm gap`;
  // A view normal to the plate at Y = 1 mm. It shows the full height and
  // the intrusion in the actual wall, independently of the outside lip.
  let diagram = `<title>Section midway through the wall. Opening at X ${fmt(x)} mm. Dimensions in millimeters.</title>
    <defs>
      <pattern id="wall" width="5" height="5" patternUnits="userSpaceOnUse" patternTransform="rotate(35)">
        <rect width="5" height="5" fill="#e6edef"/>
        <path d="M0 0V5" stroke="#b8c8ce" stroke-width="1"/>
      </pattern>
      <pattern id="intrusion" width="4" height="4" patternUnits="userSpaceOnUse" patternTransform="rotate(35)">
        <rect width="4" height="4" fill="#ffc3a9"/>
        <path d="M0 0V4" stroke="#c43518" stroke-width="2"/>
      </pattern>
    </defs>`;
  const y = 43, h = 49;
  diagram += rect(0, y - 7, a, h + 14, color("wall")) +
    rect(b, y - 7, a, h + 14, color("wall"));
  diagram += path(`M${a} ${y - 7}v${h + 14}M${b} ${y - 7}v${h + 14}`, "none", line, 1.4);
  diagram += rect(start, y, end - start, h, "#d3e7e4", 0, 'stroke="#316b62" stroke-width="1.3"');
  diagram += text((start + end) / 2, 72, "J1   10.00", 13.5, "#164d48", "middle", 'class="technical"');
  diagram += path(`M${a} 31V18H${b}V31M${a - 3} 21l6 -6M${b - 3} 21l6 -6`, "none", line, 1.2);
  diagram += rect(113, 5, 106, 24, "white");
  diagram += text(166, 22.5, `${fmt(c.width)} mm`, 13.5, line, "middle", 'class="technical"');
  for (const [d, wall, plug, anchor, label] of [[left, a, start, 0, "L"], [right, b, end, 332, "R"]]) {
    const x0 = Math.min(wall, plug);
    const center = (wall + plug) / 2;
    const shade = verdictColor(d);
    if (d < 0) diagram += rect(x0, y, Math.abs(d) * unit, h, color("intrusion"));
    else if (d === 0) diagram += path(`M${wall} ${y}v${h}`, "none", shade, 2.6);
    else diagram += rect(x0, y, d * unit, h, d < minimum ? "#ffe1d0" : "#b0efd6");
    diagram += path(`M${center} 84V108H${anchor}`, "none", shade, 1.15) + circle(center, 84, 2.45, shade);
    diagram += text(anchor, 126, side(d, label), 13, shade, anchor ? "end" : "start", 'font-weight="550"');
  }
  el("section").innerHTML = diagram;
}

// Compare openings in front projection. Both rectangles run through the same
// 2 mm wall, at the same height. An old void outside the new opening must be
// filled. A new void outside the original one removes stock. Neither is J1.
function renderStock(width, x) {
  const original = [-6.5, 6.5];
  const current = [x - width / 2, x + width / 2];
  const added = "#5547b7", removed = "#b66308";
  const edge = "#546b76";
  const slot = (bounds, fill, extra = "") => rect(bounds[0], -4, bounds[1] - bounds[0], 8, fill, 0, extra);
  let plate = rect(-24, -10, 48, 20, "#dfe8ed", 3, 'stroke="#9bafba" stroke-width=".2"');
  for (const pos of [-19, 19]) {
    plate += circle(pos, 0, 2.8, "#c2cfd6") + circle(pos, 0, 1.6, "white");
  }
  plate += circle(-12, -6, 1, "white") + slot(current, "white");
  let add = 0, remove = 0;
  // Within the slider range both openings always intersect.
  for (const side of [0, 1]) {
    const delta = (current[side] - original[side]) * (side ? -1 : 1);
    if (delta === 0) continue;
    const volume = Math.abs(delta) * 8 * 2;
    if (delta > 0) add += volume;
    else remove += volume;
    plate += rect(Math.min(current[side], original[side]), -4, Math.abs(delta), 8, delta > 0 ? added : removed);
  }
  plate += slot(current, "none", 'stroke="#203a45" stroke-width=".2"');
  plate += slot(original, "none", 'stroke="' + edge + '" stroke-width=".35" stroke-dasharray=".75 .55"');
  el("difference").innerHTML = '<g transform="translate(108 45) scale(4.4)">' + plate + '</g>';
  el("added").textContent = fmt(add) + " mm³";
  el("removed").textContent = fmt(remove) + " mm³";
  el("stock-note").textContent = add > 0
    ? "No. The left edge needs material back. Cutting alone cannot make this opening."
    : remove > 0
      ? "This shape only removes material. Widening Panel A still needs design and manufacturing review."
      : "This is the original cutout. Move it to see whether removing material alone would work.";
}

function render() {
  const c = cases[active];
  const x = Number(el("offset").value);
  const preview = x !== c.center;
  const left = round((c.width - 10) / 2 + c.x - x);
  const right = round((c.width - 10) / 2 - c.x + x);
  // Once the wide opening is centered, the top and bottom faces limit
  // clearance. The illustrated side dimension can then exceed the true gap.
  const vertical = (8 - 4) / 2;
  const margin = Math.min(left, right, vertical);
  const gap = preview ? Math.max(0, margin) : c.gap;
  const pass = gap >= minimum;
  const panelName = panels[c.panel];
  const boardName = "Board " + c.board.toUpperCase();
  el("pair").textContent = boardName + "  /  " + (preview ? "Preview" : panelName);
  el("dimension").textContent = c.width === 13 ? "NX expression · port_center_x" : "Wide opening · center X";
  el("value").textContent = signed(x) + " mm";
  el("offset").setAttribute("aria-valuetext", signed(x) + " millimeters");
  el("verdict").parentElement.className = pass ? "pass" : "fail";
  el("verdict").textContent = (pass ? "Pass" : "Fail") + (preview ? "  /  Preview" : "  /  Recorded STEP");
  el("measure").textContent = margin < 0 ? "penetration into the wall" : "minimum clearance";
  el("amount").textContent = fmt(margin < 0 ? -margin : gap);
  el("decision").textContent = preview
    ? (Math.min(left, right) > vertical ? "The top and bottom edges now limit clearance to 2.00 mm."
      : pass ? "This offset clears the nominal requirement." : "This offset misses the 0.50 mm minimum.") +
      " Return to a measured case for STEP evidence."
    : decisions[active];
  el("next").firstElementChild.textContent = preview ? "Back to measured case" :
    ["See the board change", "Review the correction", "Check a wider cutout",
      "Test the limit", "Check wall contact", "Return to original"][active];
  el("record-note").textContent = (preview ? "Original record for " : "Measured case · ") +
    labels[active] + " / " + boardName + " / " + panelName + (preview ? ". The preview is excluded." : "");
  for (const [id, label, src] of [["panel", panelName, c.panel], ["board", boardName, c.board]]) {
    el(id + "-file").setAttribute("href", `step/${id}-${src}.step`);
    el(id + "-file").innerHTML = label + " <small>STEP</small>";
  }
  const facts = [["Connector X",signed(c.x)],["Opening X",signed(c.center)],["Opening width",fmt(c.width)],
    ["Measured gap",fmt(c.gap)],["J1 overlap",fmt(c.overlap)]];
  el("facts").innerHTML = facts.map(([label, value], index) =>
    `<dl><dt>${label}</dt><dd>${value} ${index === 4 ? "mm³" : "mm"}</dd></dl>`).join("");
  renderModel(c, x, left, right, pass);
  renderSection(c, x, left, right);
  renderStock(c.width, x);
}

function select(index) {
  active = index;
  el("offset").value = cases[index].center;
  Array.from(el("cases").children).forEach((b, i) =>
    b.setAttribute("aria-pressed", String(i === index)));
  render();
}

labels.forEach((label, i) => {
  const btn = document.createElement("button");
  btn.id = cases[i].id;
  btn.innerHTML = `<span class="case-name"><small>0${i + 1}</small>${label}</span>`;
  btn.addEventListener("click", () => select(i));
  el("cases").append(btn);
});
for (const id of ["assembly", "front"]) {
  el(id).addEventListener("click", () => {
    el("front").setAttribute("aria-pressed", String(id === "front"));
    el("assembly").setAttribute("aria-pressed", String(id === "assembly"));
    render();
  });
}
el("reset").addEventListener("click", () => select(active));
el("next").addEventListener("click", () => {
  select(Number(el("offset").value) === cases[active].center ? (active + 1) % cases.length : active);
});
el("offset").addEventListener("input", render);
select(active);
