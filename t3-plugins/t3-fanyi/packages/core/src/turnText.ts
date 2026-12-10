// T3 prepends handoff context to a turn's text and marks its length with inlineContextLength.
// Only the user's own words after it are translated.

export interface TurnTextParts {
  readonly context: string;
  readonly words: string;
}

export function splitTurnText(text: string, inlineContextLength: number | undefined): TurnTextParts {
  const length = Math.max(0, Math.min(inlineContextLength ?? 0, text.length));
  return { context: text.slice(0, length), words: text.slice(length) };
}

export function joinTurnText(parts: TurnTextParts): string {
  return parts.context + parts.words;
}
