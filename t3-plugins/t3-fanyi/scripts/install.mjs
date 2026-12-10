// Installs, checks or removes the built t3-fanyi plugin in a T3 state directory.
//
//   node scripts/install.mjs --state-dir <T3 userdata dir> [--allow-live-install] [--dry-run]
//                            [--language <BCP 47 tag>] [--enable-translation]
//   node scripts/install.mjs --state-dir <dir> --check
//   node scripts/install.mjs --state-dir <dir> --uninstall [--purge-data]
//
// Needs only Node 18.3+ (no npm packages). Refuses the live install (~/.t3/userdata) unless
// --allow-live-install is passed. Exit codes: 0 ok, 1 failed check or conflict, 2 usage error.
import { createHash } from "node:crypto";
import {
  cpSync,
  existsSync,
  lstatSync,
  mkdirSync,
  readFileSync,
  readdirSync,
  realpathSync,
  rmSync,
  writeFileSync,
} from "node:fs";
import { homedir } from "node:os";
import { dirname, join, relative, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { parseArgs } from "node:util";

const PLUGIN_ID = "local.fanyi";
const ROOT = dirname(dirname(fileURLToPath(import.meta.url)));
const SOURCE = join(ROOT, "dist", PLUGIN_ID);

function fail(message, code = 1) {
  process.stderr.write(`t3-fanyi: ${message}\n`);
  process.exit(code);
}

function say(message) {
  process.stdout.write(`${message}\n`);
}

let values;
try {
  ({ values } = parseArgs({
    options: {
      "state-dir": { type: "string" },
      "allow-live-install": { type: "boolean", default: false },
      "dry-run": { type: "boolean", default: false },
      check: { type: "boolean", default: false },
      uninstall: { type: "boolean", default: false },
      "purge-data": { type: "boolean", default: false },
      language: { type: "string" },
      "enable-translation": { type: "boolean", default: false },
    },
  }));
} catch (error) {
  fail(`${error.message}\nUsage: node scripts/install.mjs --state-dir <T3 userdata directory> [options]`, 2);
}

const stateDirArg = values["state-dir"];
if (!stateDirArg) fail("Usage: node scripts/install.mjs --state-dir <T3 userdata directory> [options]", 2);
const stateDir = resolve(stateDirArg);
if (!existsSync(stateDir)) {
  fail(`State directory does not exist: ${stateDir}. Start T3 once, or pass the right --state-dir.`, 2);
}
const target = join(stateDir, "plugins", PLUGIN_ID);
const dataDir = join(stateDir, "plugin-data", PLUGIN_ID);
const dryRun = values["dry-run"];

const live = resolve(homedir(), ".t3", "userdata");
const isLive = existsSync(live) && realpathSync(stateDir) === realpathSync(live);

/** Relative path → sha256 of every file under dir; rejects symlinks, which the host refuses. */
function digest(dir) {
  const out = new Map();
  const walk = (current) => {
    for (const name of readdirSync(current).sort()) {
      const path = join(current, name);
      const info = lstatSync(path);
      if (info.isSymbolicLink()) fail(`Symlink found at ${path}; the T3 host rejects symlinks.`);
      if (info.isDirectory()) walk(path);
      else out.set(relative(dir, path), createHash("sha256").update(readFileSync(path)).digest("hex"));
    }
  };
  walk(dir);
  return out;
}

function manifestId(dir) {
  const path = join(dir, "plugin.json");
  if (!existsSync(path)) return undefined;
  try {
    return JSON.parse(readFileSync(path, "utf8")).id;
  } catch {
    return undefined;
  }
}

function requireBuilt() {
  if (manifestId(SOURCE) !== PLUGIN_ID) fail("dist/local.fanyi is missing; run `node scripts/build.mjs` first.", 2);
}

function check() {
  requireBuilt();
  if (!existsSync(target)) fail(`Not installed: ${target} does not exist.`);
  if (manifestId(target) !== PLUGIN_ID) fail(`${target} is not ${PLUGIN_ID}.`);
  const manifest = JSON.parse(readFileSync(join(target, "plugin.json"), "utf8"));
  for (const entry of Object.values(manifest.entries ?? {})) {
    if (!existsSync(join(target, entry))) fail(`Entry file missing: ${entry}`);
  }
  const want = digest(SOURCE);
  const have = digest(target);
  const differing = [...new Set([...want.keys(), ...have.keys()])].filter((f) => want.get(f) !== have.get(f));
  if (differing.length) fail(`Installed copy differs from the build: ${differing.slice(0, 5).join(", ")}`);
  say(`OK: ${PLUGIN_ID} ${manifest.version} installed at ${target} (${have.size} files match the build).`);
}

function uninstall() {
  if (isLive && !values["allow-live-install"]) {
    fail(`Refusing to change the live T3 install (${live}) without --allow-live-install.`, 2);
  }
  if (!existsSync(target)) say(`Nothing to remove at ${target}.`);
  else if (manifestId(target) !== PLUGIN_ID) fail(`${target} is not ${PLUGIN_ID}; not touching it.`);
  else if (dryRun) say(`Would remove ${target}`);
  else {
    rmSync(target, { recursive: true });
    say(`Removed ${target}. Restart or refresh Settings > Plugins.`);
  }
  if (values["purge-data"] && existsSync(dataDir)) {
    if (dryRun) say(`Would remove ${dataDir} (settings, API key, saved translations)`);
    else {
      rmSync(dataDir, { recursive: true });
      say(`Removed ${dataDir}.`);
    }
  }
}

function validLanguage(tag) {
  try {
    new Intl.Locale(tag);
    return true;
  } catch {
    return false;
  }
}

/** Seeds plugin settings (read when the plugin activates). Never touches the API key. */
function writeSettings() {
  const language = values.language;
  const enable = values["enable-translation"];
  if (language === undefined && !enable) return;
  if (language !== undefined && !validLanguage(language)) {
    fail(`--language must be a BCP 47 tag such as zh-Hans, ja or es (got '${language}').`, 2);
  }
  const path = join(dataDir, "settings.json");
  let current = {};
  if (existsSync(path)) {
    try {
      current = JSON.parse(readFileSync(path, "utf8"));
    } catch {
      fail(`${path} is not valid JSON; fix or delete it first.`);
    }
  }
  const next = { ...current, ...(language ? { language } : {}), ...(enable ? { enabled: true } : {}) };
  if (dryRun) return say(`Would write ${path}: ${JSON.stringify(next)}`);
  mkdirSync(dataDir, { recursive: true, mode: 0o700 });
  writeFileSync(path, `${JSON.stringify(next, null, 2)}\n`, { mode: 0o600 });
  say(`Wrote ${path}: ${JSON.stringify(next)}`);
}

function install() {
  requireBuilt();
  if (isLive && !values["allow-live-install"]) {
    fail(
      `Refusing to install into the live T3 install (${live}). Pass --allow-live-install once the user agrees, or use an isolated --state-dir.`,
      2,
    );
  }
  if (existsSync(target) && manifestId(target) !== PLUGIN_ID) {
    fail(`${target} exists and is not ${PLUGIN_ID}; not touching it.`);
  }
  if (dryRun) {
    say(`Would ${existsSync(target) ? "replace" : "create"} ${target} from ${SOURCE}`);
  } else {
    if (existsSync(target)) rmSync(target, { recursive: true });
    mkdirSync(dirname(target), { recursive: true });
    cpSync(SOURCE, target, { recursive: true });
    say(`Installed ${PLUGIN_ID} to ${target}.`);
  }
  writeSettings();
  if (!existsSync(join(stateDir, "plugins-state.json"))) {
    say(
      "Note: no plugins-state.json here yet. This T3 server has not run with the plugin API (pingdotgg/t3code#40222), or has not started since; stock releases do not load plugins.",
    );
  }
  if (!dryRun) say("Next: Settings > Plugins → enable 'Fanyi translation' → Trust; then Translation settings.");
}

const modes = [values.check, values.uninstall].filter(Boolean).length;
if (modes > 1) fail("--check and --uninstall cannot be combined.", 2);
if (values.check) check();
else if (values.uninstall) uninstall();
else install();
