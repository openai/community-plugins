import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { join } from "node:path";

export const root = fileURLToPath(new URL("../../../", import.meta.url));
export const name = "taisly-video-publisher";
export const directory = join(root, "plugins", name);
export const read = (path) => readFileSync(join(directory, path), "utf8");
export const manifest = JSON.parse(read(".codex-plugin/plugin.json"));
export const skill = read("skills/cross-post-video/SKILL.md");
