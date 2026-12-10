import { chmodSync, existsSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { join } from "node:path";

export interface FanyiSettings {
  readonly enabled: boolean;
  readonly translatePrompts: boolean;
  readonly translateReplies: boolean;
  readonly language: string;
  readonly baseUrl: string;
  readonly model: string;
  readonly disableThinking: boolean;
}

export interface PublicSettings extends FanyiSettings {
  readonly hasApiKey: boolean;
  /** Last four characters only; the key itself never leaves the server. */
  readonly apiKeyTail: string | null;
}

export const DEFAULT_SETTINGS: FanyiSettings = {
  enabled: false,
  translatePrompts: true,
  translateReplies: true,
  language: "zh-Hans",
  baseUrl: "https://opencode.ai/zen/go/v1",
  model: "deepseek-v4.1-flash",
  disableThinking: true,
};

const SETTINGS_FILE = "settings.json";
const KEY_FILE = "api-key";
const MAX_FIELD = 2048;

function validString(value: unknown, field: string): string {
  if (typeof value !== "string" || !value.trim() || value.length > MAX_FIELD) {
    throw new Error(`Invalid ${field}.`);
  }
  return value.trim();
}

function validUrl(value: unknown): string {
  const url = validString(value, "API host");
  const parsed = URL.parse(url);
  if (!parsed || (parsed.protocol !== "https:" && parsed.protocol !== "http:")) {
    throw new Error("The API host must be an http(s) URL.");
  }
  return url.replace(/\/+$/, "");
}

function validLanguage(value: unknown): string {
  const language = validString(value, "language");
  try {
    new Intl.Locale(language);
  } catch {
    throw new Error("The language must be a BCP 47 tag such as zh-Hans, ja or es.");
  }
  return language;
}

/** Applies a client's patch: only known fields, each validated; unknown keys are rejected. */
export function applyPatch(current: FanyiSettings, patch: unknown): FanyiSettings {
  if (typeof patch !== "object" || patch === null || Array.isArray(patch)) {
    throw new Error("Settings must be an object.");
  }
  const next: Record<string, unknown> = { ...current };
  for (const [key, value] of Object.entries(patch)) {
    switch (key) {
      case "enabled":
      case "translatePrompts":
      case "translateReplies":
      case "disableThinking":
        if (typeof value !== "boolean") throw new Error(`Invalid ${key}.`);
        next[key] = value;
        break;
      case "language":
        next[key] = validLanguage(value);
        break;
      case "baseUrl":
        next[key] = validUrl(value);
        break;
      case "model":
        next[key] = validString(value, "model");
        break;
      default:
        throw new Error(`Unknown setting '${key}'.`);
    }
  }
  return next as unknown as FanyiSettings;
}

export class SettingsStore {
  private readonly settingsPath: string;
  private readonly keyPath: string;
  private readonly envKey: string | undefined;
  private current: FanyiSettings;

  constructor(dataDir: string, envKey: string | undefined = process.env.FANYI_API_KEY) {
    this.envKey = envKey;
    this.settingsPath = join(dataDir, SETTINGS_FILE);
    this.keyPath = join(dataDir, KEY_FILE);
    this.current = this.load();
  }

  private load(): FanyiSettings {
    if (!existsSync(this.settingsPath)) return DEFAULT_SETTINGS;
    try {
      return applyPatch(DEFAULT_SETTINGS, JSON.parse(readFileSync(this.settingsPath, "utf8")));
    } catch {
      return DEFAULT_SETTINGS;
    }
  }

  get settings(): FanyiSettings {
    return this.current;
  }

  update(patch: unknown): FanyiSettings {
    const next = applyPatch(this.current, patch);
    writeFileSync(this.settingsPath, `${JSON.stringify(next, null, 2)}\n`, { mode: 0o600 });
    this.current = next;
    return next;
  }

  apiKey(): string {
    if (existsSync(this.keyPath)) {
      const saved = readFileSync(this.keyPath, "utf8").trim();
      if (saved) return saved;
    }
    return this.envKey?.trim() ?? "";
  }

  /** An empty key removes the saved one. */
  setApiKey(key: unknown): void {
    if (typeof key !== "string" || key.length > MAX_FIELD) throw new Error("Invalid API key.");
    const trimmed = key.trim();
    if (!trimmed) {
      rmSync(this.keyPath, { force: true });
      return;
    }
    writeFileSync(this.keyPath, trimmed, { mode: 0o600 });
    chmodSync(this.keyPath, 0o600);
  }

  publicSettings(): PublicSettings {
    const key = this.apiKey();
    return { ...this.current, hasApiKey: key.length > 0, apiKeyTail: key ? key.slice(-4) : null };
  }
}
