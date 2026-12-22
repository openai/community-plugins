import assert from "node:assert/strict";
import fs from "node:fs";
import test from "node:test";

const repo = new URL("../../../", import.meta.url);
const media = "docs/media/physical-engineering/lantern-65-studio";
const guide = "plugins/physical-engineering/references/simulation.md";
const clips = [
  [/preview/i, "lantern-course.jpg", "lantern-65-course.mp4"],
  [/wide/i, "lantern-wide.jpg", "lantern-65-uncut.mp4"],
];

for (const file of [guide, `${media}/README.md`]) {
  test(`Lantern flight titles and posters open matching clips side by side in ${file}`, () => {
    const page = new URL(file, repo);
    const lines = fs.readFileSync(page, "utf8").replace(/^```[^\n]*\n[\s\S]*?^```/gm, "").split(/\r?\n/);
    const start = lines.findIndex(line => line.includes("|") && line.includes("lantern-65-course.mp4"));
    assert(start >= 0, "Missing flight table");
    const [titles, divider, posters] = lines.slice(start, start + 3).map(line => {
      const cells = line.trim().replace(/^\||\|$/g, "").split("|").map(cell => cell.trim());
      assert.equal(cells.length, 2, line);
      return cells;
    });
    for (const cell of divider) assert.match(cell, /^:?-+:?$/);

    for (const [column, [label, image, video]] of clips.entries()) {
      const title = titles[column].match(/\[([^\]]+)\]\(([^)]+)\)/);
      const poster = posters[column].match(/\[!\[[^\]]+\]\(([^)]+)\)\]\(([^)]+)\)/);
      assert(title && poster, `Expected a linked title and poster for ${video}`);
      assert.match(title[1], label);
      assert.equal(poster[2], title[2]);
      const asset = new URL(`plugins/physical-engineering/assets/${image}`, repo);
      assert.equal(new URL(poster[1], page).href, asset.href);
      assert(fs.statSync(asset).isFile());
      assert(fs.statSync(new URL(`${media}/${video}`, repo)).isFile());
      if (file === guide) {
        const raw = title[2].match(/^https:\/\/github\.com\/openai\/community-plugins\/raw\/[0-9a-f]{40}\/(.+)$/);
        assert.equal(raw?.[1], `${media}/${video}`);
      } else {
        assert.equal(title[2], video);
      }
    }
  });
}
