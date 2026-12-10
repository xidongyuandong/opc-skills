import assert from "node:assert/strict";
import { cpSync, mkdirSync, mkdtempSync, rmSync, writeFileSync, existsSync, readFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join, resolve } from "node:path";
import { pathToFileURL } from "node:url";
import { test } from "node:test";
import { Effect, Option } from "effect";
import type { Translator, TranslatorConfig, TranslateInput } from "../packages/core/src/index.ts";
import { FanyiService } from "../dist/local.fanyi/lib/service.ts";
import { SettingsStore, applyPatch, DEFAULT_SETTINGS } from "../dist/local.fanyi/lib/settings.ts";
import { TranslationStore } from "../dist/local.fanyi/lib/store.ts";
import { stateDirFrom } from "../dist/local.fanyi/lib/paths.ts";

const ROOT = resolve(import.meta.dirname, "..");

function tempDir(): string {
  return mkdtempSync(join(tmpdir(), "t3-fanyi-"));
}

type Script = (input: TranslateInput) => Promise<string | null>;

/** A translator whose replies the test scripts; null means "no translation needed". */
function fakeTranslator(script: Script, calls: TranslateInput[] = []): () => Translator {
  return () => ({
    translate: async (input) => {
      calls.push(input);
      const out = await script(input);
      if (out === null) return { kind: "skipped" };
      input.onPartial?.(out.slice(0, 1));
      input.onPartial?.(out);
      return { kind: "translated", text: out };
    },
    listModels: async () => ["m"],
  });
}

function makeService(script: Script, options: { enabled?: boolean } = {}) {
  const dir = tempDir();
  const settings = new SettingsStore(dir, "env-key-1234");
  settings.update({ enabled: options.enabled ?? true });
  const store = new TranslationStore(dir);
  const warnings: string[] = [];
  const calls: TranslateInput[] = [];
  const service = new FanyiService({
    store,
    settings,
    logger: { warn: (m) => warnings.push(m) },
    makeTranslator: fakeTranslator(script, calls) as (c: TranslatorConfig) => Translator,
    sleep: async () => {},
  });
  return { dir, service, store, settings, warnings, calls };
}

const userTurn = (text: string, extra: object = {}) => ({
  messageId: "m1",
  text,
  createdBy: "user",
  ...extra,
});

test("a prompt in the user's language is sent in English, handoff context untouched", async () => {
  const { service, store, calls } = makeService(async () => "Fix the login");
  assert.equal(
    await service.translatePrompt(userTurn("CTX:修一下登录", { inlineContextLength: 4 })),
    "CTX:Fix the login",
  );
  assert.equal(calls[0]?.text, "修一下登录");
  assert.equal(calls[0]?.to, "en");
  assert.equal(store.get("m1", "en", "zh-Hans")?.text, "Fix the login");
});

test("prompts that must be sent as typed are never translated", async () => {
  const { service, calls } = makeService(async () => "x");
  for (const turn of [
    userTurn("Already English"),
    userTurn("/compact 一下"),
    userTurn("修一下", { createdBy: "agent" }),
    userTurn("", { resume: true }),
    userTurn("CTX", { inlineContextLength: 3 }),
  ]) {
    assert.equal(await service.translatePrompt(turn), undefined);
  }
  assert.equal(calls.length, 0);
  const off = makeService(async () => "x", { enabled: false });
  assert.equal(await off.service.translatePrompt(userTurn("修一下")), undefined);
});

test("a failed prompt translation sends the original and says why", async () => {
  const { service, store, warnings } = makeService(async () => {
    throw new Error("HTTP 401");
  });
  assert.equal(await service.translatePrompt(userTurn("修一下")), undefined);
  assert.deepEqual(warnings, ["t3-fanyi: prompt sent untranslated"]);
  assert.equal(store.get("m1", "en", "zh-Hans")?.status, "failed");
});

test("a finished reply is translated; streaming snapshots and user messages are not", async () => {
  const { service, store, calls } = makeService(async () => "你好");
  service.onMessage({ id: "a1", role: "assistant", text: "Hello", streaming: true });
  service.onMessage({ id: "u1", role: "user", text: "Hello", streaming: false });
  assert.equal(calls.length, 0);

  service.onMessage({ id: "a1", role: "assistant", text: "Hello", streaming: false });
  assert.equal(store.get("a1", "local", "zh-Hans")?.status, "pending");
  await service.whenIdle();
  assert.deepEqual(service.lookup({ items: [{ id: "a1" }] }), {
    a1: { local: { status: "done", text: "你好" } },
  });

  service.onMessage({ id: "a1", role: "assistant", text: "Hello", streaming: false });
  await service.whenIdle();
  assert.equal(calls.length, 1, "a current translation is not redone");
});

test("a reply already in the user's language is skipped without an API call", async () => {
  const { service, calls } = makeService(async () => "x");
  service.onMessage({ id: "a1", role: "assistant", text: "已经是中文了", streaming: false });
  await service.whenIdle();
  assert.equal(calls.length, 0);
  assert.equal(service.lookup({ items: [{ id: "a1" }] }).a1?.local?.status, "skipped");
});

test("a reply translation is retried twice, then recorded as failed", async () => {
  const { service, calls, warnings } = makeService(async () => {
    throw new Error("HTTP 503");
  });
  service.onMessage({ id: "a1", role: "assistant", text: "Hello", streaming: false });
  await service.whenIdle();
  assert.equal(calls.length, 3);
  assert.deepEqual(service.lookup({ items: [{ id: "a1" }] }).a1?.local, {
    status: "failed",
    text: "",
    error: "HTTP 503",
  });
  assert.deepEqual(warnings, ["t3-fanyi: reply translation failed"]);
});

test("a lookup with an assistant row's text translates a reply seen for the first time", async () => {
  const { service } = makeService(async () => "旧的回复");
  assert.equal(
    service.lookup({ items: [{ id: "old", role: "assistant", text: "Old reply" }] }).old?.local
      ?.status,
    "pending",
  );
  await service.whenIdle();
  assert.equal(service.lookup({ items: [{ id: "old" }] }).old?.local?.text, "旧的回复");
  assert.throws(() => service.lookup({ items: "nope" }), /items must be an array/);
  assert.throws(() => service.lookup({ items: [{}] }), /string id/);
  assert.throws(
    () => service.lookup({ items: Array.from({ length: 201 }, (_, i) => ({ id: String(i) })) }),
    /at most 200/,
  );
});

test("settings are validated and the API key never leaves whole", () => {
  assert.throws(() => applyPatch(DEFAULT_SETTINGS, { evil: true }), /Unknown setting/);
  assert.throws(() => applyPatch(DEFAULT_SETTINGS, { baseUrl: "file:///etc" }), /http\(s\)/);
  assert.throws(() => applyPatch(DEFAULT_SETTINGS, { enabled: "yes" }), /Invalid enabled/);
  assert.throws(() => applyPatch(DEFAULT_SETTINGS, { language: "not a tag!" }), /BCP 47/);
  assert.equal(applyPatch(DEFAULT_SETTINGS, { baseUrl: "https://x.test/v1/" }).baseUrl, "https://x.test/v1");

  const dir = tempDir();
  const settings = new SettingsStore(dir, undefined);
  assert.deepEqual(
    { hasApiKey: settings.publicSettings().hasApiKey, tail: settings.publicSettings().apiKeyTail },
    { hasApiKey: false, tail: null },
  );
  settings.setApiKey("sk-secret-abcd");
  const visible = settings.publicSettings();
  assert.equal(visible.apiKeyTail, "abcd");
  assert.ok(!JSON.stringify(visible).includes("sk-secret"));
  settings.setApiKey("");
  assert.equal(settings.publicSettings().hasApiKey, false);
});

test("only finished translations survive a restart", () => {
  const dir = tempDir();
  const store = new TranslationStore(dir);
  const base = { direction: "local" as const, language: "zh-Hans", sourceLength: 5, updatedAt: 1 };
  store.put({ ...base, messageId: "a", status: "done", text: "你好" });
  store.put({ ...base, messageId: "b", status: "streaming", text: "你" });
  const reloaded = new TranslationStore(dir);
  assert.equal(reloaded.get("a", "local", "zh-Hans")?.text, "你好");
  assert.equal(reloaded.get("b", "local", "zh-Hans"), undefined);
});

test("the state directory is found from a plugin generation path", () => {
  assert.equal(
    stateDirFrom(pathToFileURL("/x/userdata/plugin-generations/local.fanyi/3/server.ts").href),
    "/x/userdata",
  );
  assert.throws(() => stateDirFrom(pathToFileURL("/x/elsewhere/server.ts").href), /state directory/);
});

test("the server entry wraps provider sessions so every turn reaches the provider in English", async () => {
  // A generation inside the repo, so `effect` resolves from this project's node_modules.
  const stateDir = join(ROOT, ".test-state", "userdata");
  const generation = join(stateDir, "plugin-generations", "local.fanyi", "1");
  rmSync(join(ROOT, ".test-state"), { recursive: true, force: true });
  mkdirSync(generation, { recursive: true });
  cpSync(join(ROOT, "dist", "local.fanyi"), generation, { recursive: true });
  const dataDir = join(stateDir, "plugin-data", "local.fanyi");
  mkdirSync(dataDir, { recursive: true });
  writeFileSync(join(dataDir, "settings.json"), JSON.stringify({ enabled: true }));
  writeFileSync(join(dataDir, "api-key"), "k");

  const realFetch = globalThis.fetch;
  globalThis.fetch = (async () =>
    new Response(JSON.stringify({ choices: [{ message: { content: "Fix the login" } }] }))) as typeof fetch;
  try {
    const wraps = new Map<string, (args: readonly unknown[], next: () => unknown) => unknown>();
    const commands = new Map<string, (input: unknown) => unknown>();
    let eventType: string | undefined;
    const module = await import(pathToFileURL(join(generation, "server.ts")).href);
    module.activate({
      services: {
        list: () => [{ key: "t3/orchestration-v2/ProviderSessionManager/ProviderSessionManagerV2" }],
        wrap: (_key: string, member: string, run: (a: readonly unknown[], n: () => unknown) => unknown) =>
          wraps.set(member, run),
      },
      events: { on: (filter: { eventType?: string }) => (eventType = filter.eventType) },
      commands: { register: (name: string, c: { run: (i: unknown) => unknown }) => commands.set(name, c.run) },
    });
    assert.deepEqual([...wraps.keys()].sort(), ["get", "open"]);
    assert.equal(eventType, "message.updated");
    assert.deepEqual([...commands.keys()].sort(), [
      "apiKey.set",
      "models.list",
      "settings.get",
      "settings.update",
      "translations.get",
    ]);

    const sent: string[] = [];
    const runtime = {
      startTurn: (input: { message: { text: string } }) => Effect.sync(() => sent.push(input.message.text)),
      steerTurn: (input: { message: { text: string } }) => Effect.sync(() => sent.push(input.message.text)),
      interrupt: () => Effect.void,
    };
    const turn = { message: { messageId: "m1", text: "修一下登录", createdBy: "user" } };

    const opened = await Effect.runPromise(
      wraps.get("open")!([], () => Effect.succeed(runtime)) as Effect.Effect<typeof runtime>,
    );
    assert.equal(opened.interrupt, runtime.interrupt, "other members are kept");
    await Effect.runPromise(opened.startTurn(turn));

    const found = await Effect.runPromise(
      wraps.get("get")!([], () => Effect.succeed(Option.some(runtime))) as Effect.Effect<
        Option.Option<typeof runtime>
      >,
    );
    await Effect.runPromise(Option.getOrThrow(found).steerTurn(turn));
    const missing = await Effect.runPromise(
      wraps.get("get")!([], () => Effect.succeed(Option.none())) as Effect.Effect<Option.Option<unknown>>,
    );

    assert.deepEqual(sent, ["Fix the login", "Fix the login"]);
    assert.equal(Option.isNone(missing), true);
    const settings = commands.get("settings.get")!(undefined) as { apiKeyTail: string; enabled: boolean };
    assert.deepEqual({ enabled: settings.enabled, tail: settings.apiKeyTail }, { enabled: true, tail: "k" });
    assert.ok(existsSync(join(dataDir, "translations.jsonl")));
    assert.match(readFileSync(join(dataDir, "translations.jsonl"), "utf8"), /Fix the login/);
  } finally {
    globalThis.fetch = realFetch;
    rmSync(join(ROOT, ".test-state"), { recursive: true, force: true });
  }
});
