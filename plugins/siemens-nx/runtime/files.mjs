// Local project storage. User-controlled MCP arguments never select a directory or executable.
import fs from "node:fs";
import path from "node:path";
import { createHash, randomBytes } from "node:crypto";
import { fileURLToPath } from "node:url";

export const packageRoot = fileURLToPath(new URL("../", import.meta.url));
export const newId = () => randomBytes(16).toString("hex");
export const sha256 = data => createHash("sha256").update(data).digest("hex");
export const bytes = object => Buffer.from(JSON.stringify(object, null, 2) + "\n");
export const maxCAD = 256 * 1024 * 1024;

export class Refusal extends Error {}
export function requireThat(value, message) {
  if (!value) throw new Refusal(message);
}

export function parseJSON(input) {
  // Let the platform validate syntax. Check decoded keys separately so duplicated
  // authority or evidence fields can't be interpreted differently by another reader.
  let data;
  try {
    if (Buffer.isBuffer(input)) input = new TextDecoder("utf-8", { fatal: true }).decode(input);
    data = JSON.parse(input, (key, v) => {
      if (typeof v === "number" && !Number.isFinite(v)) throw new Error();
      return v;
    });
  } catch {
    throw new Refusal("Expected finite UTF-8 JSON.");
  }
  const scopes = [];
  for (const [token] of input.matchAll(/"(?:[^"\\]|\\.)*"\s*:?|[{}]/g)) {
    if (token === "{") scopes.push(new Set());
    else if (token === "}") scopes.pop();
    else if (token.endsWith(":")) {
      const key = JSON.parse(token.slice(0, -1));
      requireThat(!scopes.at(-1).has(key), "Duplicate JSON key.");
      scopes.at(-1).add(key);
    }
  }
  return data;
}

export function id(value) {
  requireThat(typeof value === "string" && /^[a-f0-9]{32}$/.test(value), "Expected a 32-character operation ID.");
  return value;
}

export function fileName(value, extension) {
  requireThat(typeof value === "string" && /^[a-zA-Z0-9][a-zA-Z0-9 _.-]{0,119}$/.test(value)
    && !/^(?:con|prn|aux|nul|com\d|lpt\d)(?:[ .]|$)/i.test(value)
    && !value.includes("..") && value.toLowerCase().endsWith(extension),
    "Use a simple local filename ending in " + extension + " with no directory.");
  return value;
}

export function directory(value) {
  requireThat(typeof value === "string" && path.isAbsolute(value) && !/^[\\/]{2}/.test(value),
    "Choose an existing absolute local directory.");
  const full = path.resolve(value);
  requireThat(full !== path.parse(full).root, "Use a dedicated directory, not a drive root.");
  const info = fs.lstatSync(full);
  requireThat(info.isDirectory() && !info.isSymbolicLink(), "Expected a regular directory without links.");
  const canonical = fs.realpathSync.native(full);
  requireThat(path.relative(canonical, full) === "", "Use the physical directory without symlinks or junctions.");
  return canonical;
}

function outsidePackage(root) {
  const relative = path.relative(fs.realpathSync(packageRoot), root);
  requireThat(relative.startsWith(".." + path.sep) || path.isAbsolute(relative), "Keep projects outside the installed plugin.");
  return root;
}

export function workspace(value) {
  requireThat(value, "Set SIEMENS_NX_WORKSPACE to a dedicated, existing local folder, then restart Codex.");
  return outsidePackage(directory(value));
}

export function subdir(parent, leaf, create = false) {
  const target = path.join(parent, leaf);
  if (create && !fs.existsSync(target)) fs.mkdirSync(target, { mode: 0o700 });
  return directory(target);
}

export function fresh(target) {
  const parent = directory(path.dirname(path.resolve(target)));
  const leaf = path.basename(path.resolve(target));
  requireThat(leaf && !/[<>:"|?*]/.test(leaf), "Invalid output directory.");
  const output = outsidePackage(path.join(parent, leaf));
  fs.mkdirSync(output, { mode: 0o700 });
  return directory(output);
}

export function read(file, limit = maxCAD) {
  const info = fs.lstatSync(file);
  requireThat(info.isFile() && info.nlink === 1 && info.size > 0 && info.size <= limit,
    "Expected a nonempty, bounded regular file without links.");
  const handle = fs.openSync(file, fs.constants.O_RDONLY | (fs.constants.O_NOFOLLOW || 0));
  try {
    const before = fs.fstatSync(handle);
    requireThat(before.dev === info.dev && before.ino === info.ino && before.size === info.size,
      "File changed before reading.");
    const buffer = fs.readFileSync(handle);
    const after = fs.fstatSync(handle);
    requireThat(after.size === buffer.length && after.size === before.size && after.mtimeMs === before.mtimeMs,
      "File changed during reading.");
    return buffer;
  } finally {
    fs.closeSync(handle);
  }
}

export const jsonFile = file => parseJSON(read(file, 8 * 1024 * 1024));
export const write = (file, data) => fs.writeFileSync(file, data, { flag: "wx", mode: 0o600 });
export const writeJSON = (file, obj) => write(file, bytes(obj));

export function diagnostic(error) {
  if (error instanceof Refusal) return error.message;
  const known = { ENOENT: "File or directory is missing.", EEXIST: "Destination already exists. Choose a fresh output.",
    ENOSPC: "Insufficient space for the staged copy.", EACCES: "Access denied.", EPERM: "Operation denied." };
  return known[error.code] || "Operation failed. Inspect the local configuration and any incomplete run before retrying.";
}
