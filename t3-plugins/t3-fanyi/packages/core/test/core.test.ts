import assert from "node:assert/strict";
import { test } from "node:test";
import {
  createTranslator,
  isCommand,
  joinTurnText,
  needsTranslation,
  proseOf,
  SKIP_MARKER,
  splitMarkdown,
  splitTurnText,
} from "../src/index.ts";

const config = {
  language: "zh-Hans",
  baseUrl: "https://api.example.test/v1/",
  model: "m",
  apiKey: "k",
  disableThinking: true,
};

function jsonResponse(content: string): Response {
  return new Response(JSON.stringify({ choices: [{ message: { content } }] }), { status: 200 });
}

function sseResponse(deltas: readonly string[]): Response {
  const body = deltas
    .map((d) => `data: ${JSON.stringify({ choices: [{ delta: { content: d } }] })}\n`)
    .concat("data: [DONE]\n")
    .join("");
  return new Response(body, { status: 200 });
}

test("markdown keeps code, inline code and URLs away from the translator", () => {
  const source = "# Title\n- use `npm i` at https://x.dev\n```\nconst a = 1\n```\n| a | b |";
  const { segments, rebuild } = splitMarkdown(source);
  assert.deepEqual(segments, ["Title", "use ⟦0⟧ at ⟦1⟧", "a", "b"]);
  const out = rebuild(["标题", "在 ⟦1⟧ 使用 ⟦0⟧", "甲", "乙"]);
  assert.equal(out, "# 标题\n- 在 https://x.dev 使用 `npm i`\n```\nconst a = 1\n```\n| 甲 | 乙 |");
});

test("prose excludes code so identifiers do not count as English", () => {
  assert.equal(proseOf("修复 `useEffect`\n```\nfoo()\n```").trim(), "修复");
});

test("the script decides direction for non-Latin languages", () => {
  assert.equal(needsTranslation("解释一下幂等", "en", "zh-Hans"), true);
  assert.equal(needsTranslation("Explain idempotency", "en", "zh-Hans"), false);
  assert.equal(needsTranslation("This reply is English", "local", "zh-Hans"), true);
  assert.equal(needsTranslation("这个回复已经是中文了", "local", "zh-Hans"), false);
  assert.equal(needsTranslation("`npm test`", "local", "zh-Hans"), false);
  assert.equal(needsTranslation("Hola", "en", "es"), null);
  assert.equal(needsTranslation("anything", "local", "en"), false);
});

test("slash and bang prompts are commands", () => {
  assert.equal(isCommand("/compact"), true);
  assert.equal(isCommand("  !ls"), true);
  assert.equal(isCommand("修复 /api"), false);
});

test("only the words after inline handoff context are split out", () => {
  const parts = splitTurnText("CTX修复", 3);
  assert.deepEqual(parts, { context: "CTX", words: "修复" });
  assert.equal(joinTurnText({ ...parts, words: "fix" }), "CTXfix");
  assert.deepEqual(splitTurnText("abc", 99), { context: "abc", words: "" });
  assert.deepEqual(splitTurnText("abc", undefined), { context: "", words: "abc" });
});

test("a text the script says needs nothing makes no API call", async () => {
  const translator = createTranslator(config, () => assert.fail("no request expected"));
  assert.deepEqual(await translator.translate({ text: "Already English", to: "en" }), {
    kind: "skipped",
  });
});

test("the marker and a copied-back text both mean skipped", async () => {
  for (const content of [SKIP_MARKER, "Hola"]) {
    const translator = createTranslator(
      { ...config, language: "es" },
      async () => jsonResponse(content),
    );
    assert.deepEqual(await translator.translate({ text: "Hola", to: "en" }), { kind: "skipped" });
  }
});

test("a prompt is translated and the request carries model, system prompt and no thinking", async () => {
  let body: Record<string, unknown> = {};
  let url = "";
  const translator = createTranslator(config, async (u, init) => {
    url = u;
    body = JSON.parse(String(init.body));
    return jsonResponse(" Explain idempotency ");
  });
  const result = await translator.translate({ text: "解释一下幂等", to: "en" });
  assert.deepEqual(result, { kind: "translated", text: "Explain idempotency" });
  assert.equal(url, "https://api.example.test/v1/chat/completions");
  assert.equal(body.model, "m");
  assert.deepEqual(body.thinking, { type: "disabled" });
});

test("streaming reports the growing translation and never the skip marker", async () => {
  const partials: string[] = [];
  const translator = createTranslator(config, async () => sseResponse(["你", "好"]));
  const result = await translator.translate({
    text: "Hello there",
    to: "local",
    onPartial: (t) => partials.push(t),
  });
  assert.deepEqual(result, { kind: "translated", text: "你好" });
  assert.deepEqual(partials, ["你", "你好"]);

  const hidden: string[] = [];
  const skipping = createTranslator(config, async () =>
    sseResponse([SKIP_MARKER.slice(0, 5), SKIP_MARKER.slice(5)]),
  );
  const skipped = await skipping.translate({
    text: "Hello there",
    to: "local",
    onPartial: (t) => hidden.push(t),
  });
  assert.deepEqual(skipped, { kind: "skipped" });
  assert.deepEqual(hidden, []);
});

test("a model that refuses disabled thinking is retried without it, once", async () => {
  const sent: unknown[] = [];
  const translator = createTranslator(config, async (_u, init) => {
    const body = JSON.parse(String(init.body));
    sent.push(body.thinking);
    return body.thinking
      ? new Response("reasoning cannot be disabled", { status: 400 })
      : jsonResponse("Fix it");
  });
  assert.deepEqual(await translator.translate({ text: "修一下", to: "en" }), {
    kind: "translated",
    text: "Fix it",
  });
  await translator.translate({ text: "修一下", to: "en" });
  assert.deepEqual(sent, [{ type: "disabled" }, undefined, undefined]);
});

test("HTTP failures and a missing key reject with a short message", async () => {
  const failing = createTranslator(config, async () => new Response("<html>", { status: 502 }));
  await assert.rejects(failing.translate({ text: "修一下", to: "en" }), /^Error: HTTP 502$/);
  const keyless = createTranslator({ ...config, apiKey: "" }, async () => jsonResponse("x"));
  await assert.rejects(keyless.translate({ text: "修一下", to: "en" }), /No translation API key/);
});

test("models are listed sorted and de-duplicated", async () => {
  const translator = createTranslator(config, async () =>
    new Response(JSON.stringify({ data: [{ id: "b" }, { id: "a" }, { id: "b" }, {}] })),
  );
  assert.deepEqual(await translator.listModels(), ["a", "b"]);
});
