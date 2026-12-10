// Ported from fanyi (MIT) mcp/translator.mjs: the OpenAI-compatible Chat Completions engine.
import { describeLanguage, needsTranslation, type Direction } from "./language.ts";

export const SKIP_MARKER = "<<NO_TRANSLATION_NEEDED>>";
const USER_AGENT = "t3-fanyi/0.1.0";
const REQUEST_TIMEOUT_MS = 120_000;
const MAX_TOKENS = 8192;

export interface TranslatorConfig {
  readonly language: string;
  readonly baseUrl: string;
  readonly model: string;
  readonly apiKey: string;
  readonly disableThinking: boolean;
}

export type TranslationResult =
  | { readonly kind: "skipped" }
  | { readonly kind: "translated"; readonly text: string };

export interface TranslateInput {
  readonly text: string;
  readonly to: Direction;
  readonly session?: string;
  /** Called with the whole translation so far as it streams. */
  readonly onPartial?: (text: string) => void;
}

export interface Translator {
  readonly translate: (input: TranslateInput) => Promise<TranslationResult>;
  readonly listModels: () => Promise<readonly string[]>;
}

type FetchLike = (url: string, init: RequestInit) => Promise<Response>;

export function systemPrompt(language: string, to: Direction): string {
  const lang = describeLanguage(language);
  const rules = `Keep code, file paths, commands, identifiers and markdown unchanged. Output only the translation. If the text is already written entirely in the target language, output exactly ${SKIP_MARKER} and nothing else.`;
  return to === "en"
    ? `The user of a coding assistant writes in ${lang.name}. Translate the text into natural English for the assistant. ${rules}`
    : `Translate the text into ${lang.name}. ${rules}`;
}

const trimSlash = (url: string): string => url.replace(/\/+$/, "");

function httpError(status: number, body: string): Error {
  const detail = /^\s*</.test(body) ? "" : ` ${body.slice(0, 200)}`;
  return new Error(`HTTP ${status}${detail}`);
}

/** Reads `data:` lines of an SSE body and yields each content delta. */
async function* contentDeltas(body: ReadableStream<Uint8Array>): AsyncGenerator<string> {
  const decoder = new TextDecoder();
  let buffer = "";
  for await (const chunk of body) {
    buffer += decoder.decode(chunk, { stream: true });
    const lines = buffer.split("\n");
    buffer = lines.pop() ?? "";
    for (const line of lines) {
      if (!line.startsWith("data:")) continue;
      const data = line.slice(5).trim();
      if (!data || data === "[DONE]") continue;
      const delta: unknown = JSON.parse(data)?.choices?.[0]?.delta?.content;
      if (typeof delta === "string" && delta) yield delta;
    }
  }
}

export function createTranslator(
  config: TranslatorConfig,
  fetchImpl: FetchLike = fetch,
): Translator {
  // Models that refuse `thinking: disabled`, learned on their first refusal.
  const mustThink = new Set<string>();

  const headers = (session: string | undefined): Record<string, string> => {
    if (!config.apiKey) throw new Error("No translation API key is set.");
    return {
      "Content-Type": "application/json",
      Authorization: `Bearer ${config.apiKey}`,
      "User-Agent": USER_AGENT,
      // OpenCode Go requires a stable per-conversation session id; others ignore it.
      "x-opencode-session": session ?? "t3-fanyi",
    };
  };

  const request = (input: TranslateInput, stream: boolean): Promise<Response> =>
    fetchImpl(`${trimSlash(config.baseUrl)}/chat/completions`, {
      method: "POST",
      headers: headers(input.session),
      body: JSON.stringify({
        model: config.model,
        stream,
        ...(config.disableThinking && !mustThink.has(config.model)
          ? { thinking: { type: "disabled" } }
          : {}),
        max_tokens: MAX_TOKENS,
        messages: [
          { role: "system", content: systemPrompt(config.language, input.to) },
          { role: "user", content: input.text },
        ],
      }),
      signal: AbortSignal.timeout(REQUEST_TIMEOUT_MS),
    });

  const chat = async (input: TranslateInput, stream: boolean): Promise<Response> => {
    let response = await request(input, stream);
    if (response.status === 400 && config.disableThinking && !mustThink.has(config.model)) {
      const body = await response.text();
      if (!/think|reason/i.test(body)) throw httpError(response.status, body);
      mustThink.add(config.model);
      response = await request(input, stream);
    }
    if (!response.ok) throw httpError(response.status, await response.text());
    return response;
  };

  const translate = async (input: TranslateInput): Promise<TranslationResult> => {
    if (needsTranslation(input.text, input.to, config.language) === false) {
      return { kind: "skipped" };
    }
    let out = "";
    if (input.onPartial) {
      const response = await chat(input, true);
      if (!response.body) throw new Error("The API returned no body");
      for await (const delta of contentDeltas(response.body)) {
        out += delta;
        if (!SKIP_MARKER.startsWith(out.trim())) input.onPartial(out);
      }
    } else {
      const response = await chat(input, false);
      const body: unknown = await response.json();
      const content = (body as { choices?: { message?: { content?: unknown } }[] })?.choices?.[0]
        ?.message?.content;
      out = typeof content === "string" ? content : "";
    }
    const trimmed = out.trim();
    // A model asked to judge sometimes copies the text back instead of answering with the marker.
    if (trimmed === SKIP_MARKER || trimmed === input.text.trim()) return { kind: "skipped" };
    if (!trimmed) throw new Error("The translation came back empty");
    return { kind: "translated", text: trimmed };
  };

  const listModels = async (): Promise<readonly string[]> => {
    const response = await fetchImpl(`${trimSlash(config.baseUrl)}/models`, {
      headers: headers(undefined),
      signal: AbortSignal.timeout(30_000),
    });
    const body = await response.text();
    if (!response.ok) throw httpError(response.status, body);
    const data: unknown = JSON.parse(body)?.data;
    const ids = Array.isArray(data)
      ? data.map((m: { id?: unknown }) => m?.id).filter((id): id is string => typeof id === "string")
      : [];
    if (!ids.length) throw new Error("The API listed no models");
    return [...new Set(ids)].sort();
  };

  return { translate, listModels };
}
