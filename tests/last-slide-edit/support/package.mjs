import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

export const root = fileURLToPath(new URL("../../../", import.meta.url));
export const name = "last-slide-edit";
export const directory = path.join(root, "plugins", name);
export const text = (file) => fs.readFileSync(path.join(directory, file), "utf8").replaceAll("\r\n", "\n");
export const manifest = JSON.parse(text(".codex-plugin/plugin.json"));
export const servers = JSON.parse(text(".mcp.json"));
export const endpoint = "https://last-slide.com/api/mcp?preset=edit";
export const scopes = ["decks:read", "decks:write"];
export const skills = ["create", "edit", "last-slide", "poll", "review"];
