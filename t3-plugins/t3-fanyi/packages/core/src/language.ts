// Ported from fanyi (MIT) mcp/translator.mjs: language description and the cheap checks that
// decide, without a model call, whether a text needs translating.
import { proseOf } from "./markdown.ts";

export type Direction = "en" | "local";

export interface LanguageInfo {
  readonly name: string;
  readonly tag: string | null;
  readonly base: string | null;
  readonly isEnglish: boolean;
  /** Matches the language's own script; null for Latin-script languages. */
  readonly pattern: RegExp | null;
}

const SCRIPT_ALIASES: Readonly<Record<string, string>> = {
  Hans: "Han",
  Hant: "Han",
  Jpan: "Han|Hiragana|Katakana",
  Kore: "Hangul|Han",
};

const cache = new Map<string, LanguageInfo>();

/** A BCP 47 tag such as zh-Hans, or a plain language name. */
export function describeLanguage(value: string): LanguageInfo {
  const cached = cache.get(value);
  if (cached) return cached;
  let info: LanguageInfo;
  try {
    const locale = new Intl.Locale(value).maximize();
    const name = new Intl.DisplayNames(["en"], { type: "language" }).of(value) ?? value;
    const script = locale.script ?? "Latn";
    const scripts = SCRIPT_ALIASES[script] ?? script;
    const pattern =
      script === "Latn"
        ? null
        : new RegExp(
            scripts
              .split("|")
              .map((s) => `\\p{Script=${s}}`)
              .join("|"),
            "gu",
          );
    info = { name, tag: value, base: locale.language, isEnglish: locale.language === "en", pattern };
  } catch {
    info = { name: value, tag: null, base: null, isEnglish: false, pattern: null };
  }
  cache.set(value, info);
  return info;
}

/**
 * true or false when the script decides; null when only a model can tell (Latin-script
 * languages). Toward English: any text in the user's script. Toward the user's language: text
 * that is mostly something else, so an English reply quoting one of their words is still translated.
 */
export function needsTranslation(text: string, to: Direction, language: string): boolean | null {
  const lang = describeLanguage(language);
  if (lang.isEnglish) return false;
  const prose = proseOf(text);
  if (!/\p{L}/u.test(prose)) return false;
  if (!lang.pattern) return null;
  const local = prose.match(lang.pattern)?.length ?? 0;
  if (to === "en") return local > 0;
  const letters = prose.match(/\p{L}/gu)?.length ?? 0;
  return letters > 0 && local / letters < 0.5;
}

/** Prompts that start with these are commands, never translated. */
export function isCommand(text: string): boolean {
  return /^\s*[/!]/.test(text);
}
