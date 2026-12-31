// Exercise the shipped event handlers without a DOM dependency. Interactive
// browser layout and keyboard accessibility remain separate manual checks.
import fs from "node:fs";
import path from "node:path";
import vm from "node:vm";
import { fixture } from "./harness.mjs";

class Element {
  children = [];
  parentElement = {};
  firstElementChild = {};
  events = new Map();
  attributes = new Map();
  append(child) { this.children.push(child); }
  addEventListener(name, cb) { this.events.set(name, cb); }
  trigger(name = "click") { this.events.get(name)(); }
  setAttribute(name, value) { this.attributes.set(name, String(value)); }
  getAttribute(name) { return this.attributes.get(name); }
}

export function study() {
  const html = fs.readFileSync(path.join(fixture, "index.html"), "utf8");
  const js = fs.readFileSync(path.join(fixture, "review.js"), "utf8");
  const elements = new Map([...html.matchAll(/\bid="([^"]+)"/g)].map(m => [m[1], new Element()]));
  const element = id => elements.get(id);
  const document = { createElement: () => new Element(), getElementById: element };
  vm.runInNewContext(js, { document }, { timeout: 1000, filename: "review.js" });
  const select = id => element("cases").children.find(child => child.id === id).trigger();
  const move = x => { element("offset").value = x; element("offset").trigger("input"); };
  return { html, js, element, select, move };
}

// A static version of the actual illustration for Markdown readers.
export function preview() {
  const { element, select } = study();
  select("shifted");
  const scene = element("model").innerHTML;
  const before = element("section").innerHTML;
  select("corrected");
  const after = element("section").innerHTML.replaceAll('id="wall"', 'id="wall2"').replaceAll("url(#wall)", "url(#wall2)")
    .replaceAll('id="intrusion"', 'id="intrusion2"').replaceAll("url(#intrusion)", "url(#intrusion2)");
  return [
    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1200 654" width="1200" height="654" font-family="Arial, Helvetica, sans-serif" role="img">',
    '<title>The 2 mm shift. Can we keep the panels we already cut?</title>',
    '<desc>Board B overlaps the original panel by 4 cubic millimeters. Recentering restores a 1.50 millimeter gap and requires material on the left.</desc>',
    '<rect width="1200" height="654" rx="16" fill="#f1f5f6"/>',
    '<rect x="796" y="20" width="384" height="510" rx="12" fill="#fff" stroke="#d1dfe1"/>',
    '<text x="40" y="55" font-size="29" font-weight="bold" fill="#142d37">Can we keep the panels we already cut?</text>',
    '<text x="40" y="84" font-size="17" fill="#435968">Board B · J1 moved 2 mm to the right · 0.50 mm minimum clearance</text>',
    '<g transform="translate(5 71) scale(.97)">' + scene + '</g>',
    '<text x="822" y="61" font-size="19" font-weight="bold" fill="#162830">Original cutout</text>',
    '<text x="822" y="89" font-size="17" fill="#ae351b">Fail · 4.00 mm³ of interference</text>',
    '<g transform="translate(822 110)">' + before + '</g>',
    '<path stroke="#cddadb" d="M822 269H1154"/>',
    '<text x="822" y="311" font-size="19" font-weight="bold" fill="#162830">Recentered cutout</text>',
    '<text x="822" y="339" font-size="17" fill="#056c60">Pass · 1.50 mm minimum gap</text>',
    '<g transform="translate(822 359)">' + after + '</g>',
    '<rect x="20" y="548" width="1160" height="86" rx="12" fill="#fff" stroke="#d1dfe1"/>',
    '<g transform="translate(34 553) scale(.84)">' + element("difference").innerHTML + '</g>',
    '<text x="238" y="582" font-size="20" font-weight="bold" fill="#162830">Same volume. Different panel.</text>',
    '<text x="238" y="609" font-size="17" fill="#435968">Cutting alone cannot restore the left edge.</text>',
    '<rect x="797" y="568" width="13" height="13" rx="2" fill="#5547b7"/>',
    '<rect x="797" y="599" width="13" height="13" rx="2" fill="#b66308"/>',
    '<g font-size="18" fill="#162830"><text x="824" y="581">' + element("added").textContent + ' added on the left</text>',
    '<text x="824" y="612">' + element("removed").textContent + ' removed on the right</text></g>',
    '</svg>', '',
  ].join("\n");
}
