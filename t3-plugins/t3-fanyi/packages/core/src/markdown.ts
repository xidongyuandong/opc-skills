// Ported from fanyi (MIT, https://github.com/JrCx7scC/claude-code-fanyi) mcp/markdown.mjs.
// Splits Markdown into the prose a machine translator should see and puts translations back.
// Code blocks, inline code, link targets, URLs, list markers, headings, quotes and table pipes
// never reach the translator.

const FENCE = /^\s*(```|~~~)/;
const PREFIX = /^(?:\s*(?:[-*+]\s+\[[ xX]\]\s+|[-*+]\s+|\d+[.)]\s+|#{1,6}\s+|>\s?))*/;
const PROTECTED = /`[^`\n]+`|\]\([^)\s]+\)|https?:\/\/[^\s)>\]]+/g;
const HAS_LETTER = /\p{L}/u;
const PLACEHOLDER = /⟦\s*(\d+)\s*⟧/g;
const placeholder = (index: number): string => `⟦${index}⟧`;

type Part =
  | { readonly literal: string }
  | {
      readonly segment: number;
      readonly lead: string;
      readonly trail: string;
      readonly kept: readonly string[];
    };

export interface SplitMarkdown {
  readonly segments: readonly string[];
  readonly rebuild: (translated: readonly string[]) => string;
}

export function splitMarkdown(text: string): SplitMarkdown {
  const segments: string[] = [];
  const lines: Part[][] = [];
  let inFence = false;

  const prose = (source: string): Part => {
    const kept: string[] = [];
    const masked = source.replace(PROTECTED, (match) => {
      kept.push(match);
      return placeholder(kept.length - 1);
    });
    if (!HAS_LETTER.test(masked.replace(PLACEHOLDER, ""))) return { literal: source };
    const [, lead = "", body = "", trail = ""] = masked.match(/^(\s*)([\s\S]*?)(\s*)$/) ?? [];
    segments.push(body);
    return { segment: segments.length - 1, lead, trail, kept };
  };

  for (const line of text.split("\n")) {
    if (FENCE.test(line)) {
      inFence = !inFence;
      lines.push([{ literal: line }]);
      continue;
    }
    if (inFence) {
      lines.push([{ literal: line }]);
      continue;
    }
    if (/^\s*\|.*\|\s*$/.test(line)) {
      const cells = line.split("|");
      lines.push(
        cells.flatMap((cell, index) => (index ? [{ literal: "|" }, prose(cell)] : [prose(cell)])),
      );
      continue;
    }
    const prefix = line.match(PREFIX)?.[0] ?? "";
    lines.push([{ literal: prefix }, prose(line.slice(prefix.length))]);
  }

  const rebuild = (translated: readonly string[]): string =>
    lines
      .map((parts) =>
        parts
          .map((part) => {
            if ("literal" in part) return part.literal;
            const source = translated[part.segment] ?? segments[part.segment] ?? "";
            const restored = source.replace(
              PLACEHOLDER,
              (match, index: string) => part.kept[Number(index)] ?? match,
            );
            return part.lead + restored.trim() + part.trail;
          })
          .join(""),
      )
      .join("\n");

  return { segments, rebuild };
}

/** The prose of a Markdown text, so identifiers and commands don't count as English. */
export function proseOf(text: string): string {
  let inFence = false;
  return text
    .split("\n")
    .filter((line) => {
      if (FENCE.test(line)) {
        inFence = !inFence;
        return false;
      }
      return !inFence;
    })
    .join("\n")
    .replace(PROTECTED, " ");
}
