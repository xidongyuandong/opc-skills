import assert from "node:assert/strict";
import { spawnSync } from "node:child_process";
import { existsSync, mkdirSync, mkdtempSync, readFileSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join, resolve } from "node:path";
import { test } from "node:test";

const ROOT = resolve(import.meta.dirname, "..");
const INSTALL = join(ROOT, "scripts", "install.mjs");

function run(args: readonly string[], home: string) {
  const result = spawnSync(process.execPath, [INSTALL, ...args], {
    encoding: "utf8",
    env: { ...process.env, HOME: home },
  });
  return { code: result.status, out: result.stdout + result.stderr };
}

function fixture() {
  const home = mkdtempSync(join(tmpdir(), "t3-fanyi-home-"));
  const stateDir = join(home, "isolated", "userdata");
  mkdirSync(stateDir, { recursive: true });
  return { home, stateDir, target: join(stateDir, "plugins", "local.fanyi") };
}

test("install copies the build, check verifies it, and a changed file fails the check", () => {
  const { home, stateDir, target } = fixture();
  const installed = run(["--state-dir", stateDir], home);
  assert.equal(installed.code, 0, installed.out);
  assert.match(installed.out, /no plugins-state\.json/);
  assert.equal(JSON.parse(readFileSync(join(target, "plugin.json"), "utf8")).id, "local.fanyi");
  assert.ok(existsSync(join(target, "core", "translator.ts")));

  const ok = run(["--state-dir", stateDir, "--check"], home);
  assert.equal(ok.code, 0, ok.out);
  writeFileSync(join(target, "server.ts"), "// changed\n");
  const bad = run(["--state-dir", stateDir, "--check"], home);
  assert.equal(bad.code, 1);
  assert.match(bad.out, /differs from the build: server\.ts/);
});

test("settings are seeded only when asked, merged, and validated", () => {
  const { home, stateDir } = fixture();
  const settingsPath = join(stateDir, "plugin-data", "local.fanyi", "settings.json");
  assert.equal(run(["--state-dir", stateDir], home).code, 0);
  assert.equal(existsSync(settingsPath), false);
  assert.equal(run(["--state-dir", stateDir, "--language", "ja"], home).code, 0);
  assert.equal(run(["--state-dir", stateDir, "--enable-translation"], home).code, 0);
  assert.deepEqual(JSON.parse(readFileSync(settingsPath, "utf8")), { language: "ja", enabled: true });
  const invalid = run(["--state-dir", stateDir, "--language", "not a tag!"], home);
  assert.equal(invalid.code, 2);
});

test("the live install is refused unless allowed; dry runs change nothing", () => {
  const { home } = fixture();
  const live = join(home, ".t3", "userdata");
  mkdirSync(live, { recursive: true });
  const refused = run(["--state-dir", live], home);
  assert.equal(refused.code, 2);
  assert.match(refused.out, /Refusing to install into the live T3 install/);
  assert.equal(run(["--state-dir", live, "--uninstall"], home).code, 2);

  const dry = run(["--state-dir", live, "--allow-live-install", "--dry-run"], home);
  assert.equal(dry.code, 0, dry.out);
  assert.equal(existsSync(join(live, "plugins")), false);
  assert.equal(run(["--state-dir", live, "--allow-live-install"], home).code, 0);
  assert.ok(existsSync(join(live, "plugins", "local.fanyi", "plugin.json")));
});

test("uninstall removes the plugin, keeps data unless purged, and never touches a foreign folder", () => {
  const { home, stateDir, target } = fixture();
  assert.equal(run(["--state-dir", stateDir, "--language", "es"], home).code, 0);
  const dataDir = join(stateDir, "plugin-data", "local.fanyi");
  assert.equal(run(["--state-dir", stateDir, "--uninstall"], home).code, 0);
  assert.equal(existsSync(target), false);
  assert.ok(existsSync(dataDir));
  assert.equal(run(["--state-dir", stateDir, "--uninstall", "--purge-data"], home).code, 0);
  assert.equal(existsSync(dataDir), false);

  mkdirSync(target, { recursive: true });
  writeFileSync(join(target, "plugin.json"), JSON.stringify({ id: "someone.else" }));
  assert.equal(run(["--state-dir", stateDir], home).code, 1);
  assert.equal(run(["--state-dir", stateDir, "--uninstall"], home).code, 1);
  assert.equal(JSON.parse(readFileSync(join(target, "plugin.json"), "utf8")).id, "someone.else");
});

test("a missing state directory and missing arguments are usage errors", () => {
  const { home } = fixture();
  assert.equal(run([], home).code, 2);
  assert.equal(run(["--state-dir", join(home, "nope")], home).code, 2);
  assert.equal(run(["--state-dir", home, "--check", "--uninstall"], home).code, 2);
});
