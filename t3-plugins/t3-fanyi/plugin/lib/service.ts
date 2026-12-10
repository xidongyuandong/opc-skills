import {
  createTranslator,
  isCommand,
  joinTurnText,
  needsTranslation,
  splitTurnText,
  type Direction,
  type Translator,
  type TranslatorConfig,
} from "../core/index.ts";
import type { FanyiSettings, PublicSettings, SettingsStore } from "./settings.ts";
import type { TranslationRecord, TranslationStore } from "./store.ts";

export interface Logger {
  readonly warn: (message: string, detail?: unknown) => void;
}

export interface PromptTurn {
  readonly messageId: string;
  readonly text: string;
  readonly inlineContextLength?: number;
  readonly createdBy: string;
  readonly resume?: boolean;
}

export interface ConversationMessage {
  readonly id: string;
  readonly role: string;
  readonly text: string;
  readonly streaming: boolean;
}

export interface RecordView {
  readonly status: TranslationRecord["status"];
  readonly text: string;
  readonly error?: string;
}

export interface MessageTranslations {
  readonly local?: RecordView;
  readonly en?: RecordView;
}

export interface FanyiServiceDeps {
  readonly store: TranslationStore;
  readonly settings: SettingsStore;
  readonly logger: Logger;
  readonly makeTranslator?: (config: TranslatorConfig) => Translator;
  readonly sleep?: (ms: number) => Promise<void>;
  readonly now?: () => number;
}

const MAX_CONCURRENT = 3;
const RETRY_DELAYS_MS = [2_000, 6_000];
/** A prompt waits for its translation; past this the original is sent. */
const PROMPT_TIMEOUT_MS = 30_000;
/** A failed reply is tried again on a later lookup once this much time has passed. */
const FAILED_RETRY_AFTER_MS = 60_000;
const MAX_LOOKUP_ITEMS = 200;
const MAX_TEXT_LENGTH = 200_000;

const defaultSleep = (ms: number): Promise<void> => new Promise((r) => setTimeout(r, ms));

function withTimeout<T>(promise: Promise<T>, ms: number): Promise<T> {
  let timer: ReturnType<typeof setTimeout> | undefined;
  const timeout = new Promise<never>((_, reject) => {
    timer = setTimeout(() => reject(new Error(`Timed out after ${ms} ms`)), ms);
  });
  return Promise.race([promise, timeout]).finally(() => clearTimeout(timer));
}

const errorMessage = (error: unknown): string =>
  error instanceof Error ? error.message : String(error);

/** At most `limit` tasks run at once; the rest wait in order. */
class Limiter {
  private running = 0;
  private readonly waiting: (() => void)[] = [];
  private readonly limit: number;

  constructor(limit: number) {
    this.limit = limit;
  }

  async run<T>(task: () => Promise<T>): Promise<T> {
    if (this.running >= this.limit) await new Promise<void>((r) => this.waiting.push(r));
    this.running += 1;
    try {
      return await task();
    } finally {
      this.running -= 1;
      this.waiting.shift()?.();
    }
  }
}

export class FanyiService {
  private readonly deps: FanyiServiceDeps;
  private readonly limiter = new Limiter(MAX_CONCURRENT);
  private readonly translators = new Map<string, Translator>();
  private readonly inflight = new Set<Promise<void>>();
  private readonly sleep: (ms: number) => Promise<void>;
  private readonly now: () => number;

  constructor(deps: FanyiServiceDeps) {
    this.deps = deps;
    this.sleep = deps.sleep ?? defaultSleep;
    this.now = deps.now ?? Date.now;
  }

  private get settings(): FanyiSettings {
    return this.deps.settings.settings;
  }

  /** One translator per configuration, so learned model quirks survive between calls. */
  private translator(): Translator {
    const s = this.settings;
    const config: TranslatorConfig = {
      language: s.language,
      baseUrl: s.baseUrl,
      model: s.model,
      apiKey: this.deps.settings.apiKey(),
      disableThinking: s.disableThinking,
    };
    const key = JSON.stringify(config);
    let translator = this.translators.get(key);
    if (!translator) {
      translator = (this.deps.makeTranslator ?? createTranslator)(config);
      this.translators.clear();
      this.translators.set(key, translator);
    }
    return translator;
  }

  private put(
    messageId: string,
    direction: Direction,
    sourceLength: number,
    status: TranslationRecord["status"],
    text: string,
    error?: string,
  ): void {
    this.deps.store.put({
      messageId,
      direction,
      language: this.settings.language,
      status,
      text,
      sourceLength,
      ...(error === undefined ? {} : { error }),
      updatedAt: this.now(),
    });
  }

  /**
   * The English text to send instead of what the user typed, or undefined to send it as typed.
   * Never throws: a failed translation must not stop the turn.
   */
  async translatePrompt(turn: PromptTurn): Promise<string | undefined> {
    const s = this.settings;
    if (!s.enabled || !s.translatePrompts || turn.resume || turn.createdBy !== "user") return;
    const parts = splitTurnText(turn.text, turn.inlineContextLength);
    const words = parts.words;
    if (!words.trim() || isCommand(words) || words.length > MAX_TEXT_LENGTH) return;
    if (needsTranslation(words, "en", s.language) === false) return;
    try {
      const result = await withTimeout(
        this.limiter.run(() =>
          this.translator().translate({ text: words, to: "en", session: turn.messageId }),
        ),
        PROMPT_TIMEOUT_MS,
      );
      if (result.kind === "skipped") {
        this.put(turn.messageId, "en", words.length, "skipped", "");
        return;
      }
      this.put(turn.messageId, "en", words.length, "done", result.text);
      return joinTurnText({ context: parts.context, words: result.text });
    } catch (error) {
      this.deps.logger.warn("t3-fanyi: prompt sent untranslated", errorMessage(error));
      this.put(turn.messageId, "en", words.length, "failed", "", errorMessage(error));
      return;
    }
  }

  onMessage(message: ConversationMessage): void {
    if (message.role !== "assistant" || message.streaming) return;
    this.ensureReply(message.id, message.text);
  }

  /** Starts a reply's translation unless it is current, running, or failed too recently. */
  private ensureReply(messageId: string, text: string): void {
    const s = this.settings;
    if (!s.enabled || !s.translateReplies || !text.trim() || text.length > MAX_TEXT_LENGTH) return;
    const existing = this.deps.store.get(messageId, "local", s.language);
    if (existing && existing.sourceLength === text.length) {
      if (existing.status !== "failed") return;
      if (this.now() - existing.updatedAt < FAILED_RETRY_AFTER_MS) return;
    }
    if (needsTranslation(text, "local", s.language) === false) {
      this.put(messageId, "local", text.length, "skipped", "");
      return;
    }
    this.put(messageId, "local", text.length, "pending", "");
    const job = this.limiter.run(() => this.translateReply(messageId, text));
    this.inflight.add(job);
    void job.finally(() => this.inflight.delete(job));
  }

  /** Resolves once every reply translation started so far has finished. */
  async whenIdle(): Promise<void> {
    while (this.inflight.size) await Promise.allSettled([...this.inflight]);
  }

  private async translateReply(messageId: string, text: string): Promise<void> {
    let lastError = "";
    for (let attempt = 0; attempt <= RETRY_DELAYS_MS.length; attempt += 1) {
      if (attempt > 0) await this.sleep(RETRY_DELAYS_MS[attempt - 1] ?? 0);
      try {
        const result = await this.translator().translate({
          text,
          to: "local",
          session: messageId,
          onPartial: (partial) => this.put(messageId, "local", text.length, "streaming", partial),
        });
        if (result.kind === "skipped") this.put(messageId, "local", text.length, "skipped", "");
        else this.put(messageId, "local", text.length, "done", result.text);
        return;
      } catch (error) {
        lastError = errorMessage(error);
      }
    }
    this.deps.logger.warn("t3-fanyi: reply translation failed", lastError);
    this.put(messageId, "local", text.length, "failed", "", lastError);
  }

  /**
   * Translations for the rows a client shows. An assistant row sent with its text starts a
   * translation when none exists, so replies from before the plugin ran are translated as seen.
   */
  lookup(input: unknown): Record<string, MessageTranslations> {
    const items = (input as { items?: unknown } | null)?.items;
    if (!Array.isArray(items) || items.length > MAX_LOOKUP_ITEMS) {
      throw new Error(`items must be an array of at most ${MAX_LOOKUP_ITEMS} entries.`);
    }
    const out: Record<string, MessageTranslations> = {};
    const language = this.settings.language;
    for (const item of items) {
      const { id, role, text } = (item ?? {}) as { id?: unknown; role?: unknown; text?: unknown };
      if (typeof id !== "string" || !id) throw new Error("Each item needs a string id.");
      if (role === "assistant" && typeof text === "string") this.ensureReply(id, text);
      const view = (direction: Direction): RecordView | undefined => {
        const r = this.deps.store.get(id, direction, language);
        if (!r) return undefined;
        return { status: r.status, text: r.text, ...(r.error ? { error: r.error } : {}) };
      };
      const local = view("local");
      const en = view("en");
      out[id] = { ...(local ? { local } : {}), ...(en ? { en } : {}) };
    }
    return out;
  }

  getSettings(): PublicSettings {
    return this.deps.settings.publicSettings();
  }

  updateSettings(patch: unknown): PublicSettings {
    this.deps.settings.update(patch);
    return this.deps.settings.publicSettings();
  }

  setApiKey(input: unknown): PublicSettings {
    this.deps.settings.setApiKey((input as { key?: unknown } | null)?.key);
    return this.deps.settings.publicSettings();
  }

  listModels(): Promise<readonly string[]> {
    return this.translator().listModels();
  }
}
