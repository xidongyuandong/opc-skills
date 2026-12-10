import { useState, type ReactNode } from "react";
import type { ClientSettings, TranslationClient } from "./client.ts";

interface SettingsPageProps {
  readonly client: TranslationClient;
  readonly settings: ClientSettings | null;
  readonly onChange: () => void;
}

const LANGUAGES = ["zh-Hans", "zh-Hant", "ja", "ko", "es", "fr", "de", "pt-BR", "ru", "pl", "sv"];

export function SettingsPage({ client, settings, onChange }: SettingsPageProps): ReactNode {
  const [error, setError] = useState<string | null>(null);
  const [models, setModels] = useState<readonly string[]>([]);
  const [keyDraft, setKeyDraft] = useState("");

  if (!settings) return <p style={{ padding: 24 }}>Loading translation settings…</p>;

  const run = async (action: () => Promise<unknown>): Promise<void> => {
    try {
      setError(null);
      await action();
      onChange();
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : String(cause));
    }
  };
  const update = (patch: Partial<ClientSettings>): Promise<void> =>
    run(() => client.updateSettings(patch));
  const toggle = (field: "enabled" | "translatePrompts" | "translateReplies" | "disableThinking") => (
    <label style={{ display: "flex", gap: 8, alignItems: "center" }}>
      <input
        type="checkbox"
        checked={settings[field]}
        onChange={(e) => void update({ [field]: e.currentTarget.checked })}
      />
      {LABELS[field]}
    </label>
  );

  return (
    <div style={{ display: "grid", gap: 14, maxWidth: 560, padding: 24 }}>
      <h2 style={{ fontSize: 18, fontWeight: 600 }}>Translation</h2>
      <p style={{ opacity: 0.7 }}>
        Prompts in your language reach the agent in English. Replies get a translation under
        them; the conversation the agent reads stays English.
      </p>
      {toggle("enabled")}
      {toggle("translatePrompts")}
      {toggle("translateReplies")}
      <label>
        Your language{" "}
        <select value={settings.language} onChange={(e) => void update({ language: e.currentTarget.value })}>
          {[...new Set([settings.language, ...LANGUAGES])].map((tag) => (
            <option key={tag} value={tag}>
              {tag}
            </option>
          ))}
        </select>
      </label>
      <label>
        API host{" "}
        <input
          defaultValue={settings.baseUrl}
          style={{ width: "100%" }}
          onBlur={(e) => {
            if (e.currentTarget.value !== settings.baseUrl) void update({ baseUrl: e.currentTarget.value });
          }}
        />
      </label>
      <form
        onSubmit={(e) => {
          e.preventDefault();
          void run(() => client.setApiKey(keyDraft)).then(() => setKeyDraft(""));
        }}
      >
        API key{" "}
        <input
          type="password"
          autoComplete="off"
          placeholder={settings.hasApiKey ? `…${settings.apiKeyTail ?? ""} (enter to replace, empty to remove)` : "Paste and press Enter"}
          value={keyDraft}
          onChange={(e) => setKeyDraft(e.currentTarget.value)}
          style={{ width: "100%" }}
        />
      </form>
      <label>
        Model{" "}
        {models.length ? (
          <select value={settings.model} onChange={(e) => void update({ model: e.currentTarget.value })}>
            {[...new Set([settings.model, ...models])].map((m) => (
              <option key={m} value={m}>
                {m}
              </option>
            ))}
          </select>
        ) : (
          <input
            defaultValue={settings.model}
            onBlur={(e) => {
              if (e.currentTarget.value !== settings.model) void update({ model: e.currentTarget.value });
            }}
          />
        )}{" "}
        <button type="button" onClick={() => void run(async () => setModels(await client.listModels()))}>
          ↻ Load models
        </button>
      </label>
      {toggle("disableThinking")}
      {error ? <p role="alert" style={{ color: "var(--destructive, #d33)" }}>{error}</p> : null}
    </div>
  );
}

const LABELS = {
  enabled: "Translation on",
  translatePrompts: "Translate my prompts to English",
  translateReplies: "Translate replies to my language",
  disableThinking: "Disable model reasoning (faster; turn off if the API rejects it)",
} as const;
