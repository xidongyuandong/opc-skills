// Client-side state for t3-fanyi: batches lookups, re-polls only while a visible translation is
// still running, and caches finished ones. The host offers request/response calls only.

export interface RecordView {
  readonly status: "pending" | "streaming" | "done" | "skipped" | "failed";
  readonly text: string;
  readonly error?: string;
}

export interface MessageTranslations {
  readonly local?: RecordView;
  readonly en?: RecordView;
}

export interface ClientSettings {
  readonly enabled: boolean;
  readonly translatePrompts: boolean;
  readonly translateReplies: boolean;
  readonly language: string;
  readonly baseUrl: string;
  readonly model: string;
  readonly disableThinking: boolean;
  readonly hasApiKey: boolean;
  readonly apiKeyTail: string | null;
}

type Invoke = (method: string, input?: unknown) => Promise<unknown>;
type Role = "user" | "assistant";

const BATCH_DELAY_MS = 50;
const POLL_MS = 1_000;
const MAX_BATCH = 200;
const MAX_EMPTY_POLLS = 10;

const isRunning = (view: RecordView | undefined): boolean =>
  view?.status === "pending" || view?.status === "streaming";

export class TranslationClient {
  private readonly invoke: Invoke;
  private readonly listeners = new Set<() => void>();
  private readonly cache = new Map<string, MessageTranslations>();
  private readonly wanted = new Map<string, { role: Role; text?: string }>();
  private readonly queued = new Set<string>();
  private readonly emptyTries = new Map<string, number>();
  private settings: ClientSettings | null = null;
  private timer: ReturnType<typeof setTimeout> | undefined;
  private disposed = false;

  constructor(invoke: Invoke) {
    this.invoke = invoke;
    void this.refreshSettings();
  }

  readonly subscribe = (listener: () => void): (() => void) => {
    this.listeners.add(listener);
    return () => this.listeners.delete(listener);
  };

  readonly settingsSnapshot = (): ClientSettings | null => this.settings;

  translation(id: string): MessageTranslations | undefined {
    return this.cache.get(id);
  }

  private emit(): void {
    for (const listener of this.listeners) listener();
  }

  request(id: string, role: Role, text?: string): void {
    const previous = this.wanted.get(id);
    this.wanted.set(id, { role, ...(text === undefined ? {} : { text }) });
    const cached = this.cache.get(id);
    const finished = role === "assistant" ? cached?.local && !isRunning(cached.local) : cached;
    if (finished && previous?.text === text) return;
    this.queued.add(id);
    this.schedule(BATCH_DELAY_MS);
  }

  /** A row with no record yet (a prompt still being translated, or the plugin off) is re-asked a few times. */
  private retryMissing(id: string): boolean {
    const tries = (this.emptyTries.get(id) ?? 0) + 1;
    this.emptyTries.set(id, tries);
    return tries <= MAX_EMPTY_POLLS;
  }

  private schedule(delay: number): void {
    if (this.disposed || this.timer !== undefined) return;
    this.timer = setTimeout(() => {
      this.timer = undefined;
      void this.flush();
    }, delay);
  }

  private async flush(): Promise<void> {
    const ids = [...this.queued].slice(0, MAX_BATCH);
    if (!ids.length) return;
    for (const id of ids) this.queued.delete(id);
    const items = ids.map((id) => ({ id, ...this.wanted.get(id) }));
    try {
      const result = (await this.invoke("translations.get", { items })) as Record<
        string,
        MessageTranslations
      >;
      for (const id of ids) {
        const value = result[id] ?? {};
        this.cache.set(id, value);
        const role = this.wanted.get(id)?.role;
        const view = role === "assistant" ? value.local : value.en;
        if (isRunning(view)) this.queued.add(id);
        else if (!view && this.retryMissing(id)) this.queued.add(id);
      }
      this.emit();
    } catch {
      for (const id of ids) this.queued.add(id);
    }
    if (this.queued.size) this.schedule(POLL_MS);
  }

  async refreshSettings(): Promise<void> {
    try {
      this.settings = (await this.invoke("settings.get")) as ClientSettings;
      this.emit();
    } catch {
      this.settings = null;
    }
  }

  async updateSettings(patch: Partial<ClientSettings>): Promise<void> {
    this.settings = (await this.invoke("settings.update", patch)) as ClientSettings;
    this.cache.clear();
    this.emptyTries.clear();
    for (const id of this.wanted.keys()) this.queued.add(id);
    this.schedule(BATCH_DELAY_MS);
    this.emit();
  }

  async setApiKey(key: string): Promise<void> {
    this.settings = (await this.invoke("apiKey.set", { key })) as ClientSettings;
    this.emit();
  }

  async listModels(): Promise<readonly string[]> {
    return (await this.invoke("models.list")) as readonly string[];
  }

  async toggle(): Promise<void> {
    if (!this.settings) await this.refreshSettings();
    await this.updateSettings({ enabled: !this.settings?.enabled });
  }

  dispose(): void {
    this.disposed = true;
    if (this.timer !== undefined) clearTimeout(this.timer);
    this.listeners.clear();
  }
}
