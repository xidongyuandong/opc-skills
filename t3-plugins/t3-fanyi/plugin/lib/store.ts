import { appendFileSync, existsSync, mkdirSync, readFileSync, renameSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import type { Direction } from "../core/index.ts";

export type RecordStatus = "pending" | "streaming" | "done" | "skipped" | "failed";

export interface TranslationRecord {
  readonly messageId: string;
  readonly direction: Direction;
  readonly language: string;
  readonly status: RecordStatus;
  readonly text: string;
  /** Length of the source text; a reply whose text changed is translated again. */
  readonly sourceLength: number;
  readonly error?: string;
  readonly updatedAt: number;
}

const FILE = "translations.jsonl";
/** Like fanyi: keep about 3 MB of the newest finished translations. */
const MAX_BYTES = 3 * 1024 * 1024;

export const recordKey = (messageId: string, direction: Direction, language: string): string =>
  `${messageId}\u0000${direction}\u0000${language}`;

const isFinal = (status: RecordStatus): boolean => status === "done" || status === "skipped";

function parseRecord(line: string): TranslationRecord | undefined {
  try {
    const value: unknown = JSON.parse(line);
    if (typeof value !== "object" || value === null) return undefined;
    const r = value as Partial<TranslationRecord>;
    return typeof r.messageId === "string" &&
      (r.direction === "en" || r.direction === "local") &&
      typeof r.language === "string" &&
      (r.status === "done" || r.status === "skipped") &&
      typeof r.text === "string" &&
      typeof r.sourceLength === "number" &&
      typeof r.updatedAt === "number"
      ? (r as TranslationRecord)
      : undefined;
  } catch {
    return undefined;
  }
}

/** Translations live beside the conversation, never in it. Only finished ones are persisted. */
export class TranslationStore {
  private readonly records = new Map<string, TranslationRecord>();
  private readonly path: string;
  private bytes = 0;

  constructor(dataDir: string) {
    mkdirSync(dataDir, { recursive: true, mode: 0o700 });
    this.path = join(dataDir, FILE);
    if (existsSync(this.path)) {
      const raw = readFileSync(this.path, "utf8");
      this.bytes = Buffer.byteLength(raw);
      for (const line of raw.split("\n")) {
        const record = line ? parseRecord(line) : undefined;
        if (record) {
          this.records.set(recordKey(record.messageId, record.direction, record.language), record);
        }
      }
    }
  }

  get(messageId: string, direction: Direction, language: string): TranslationRecord | undefined {
    return this.records.get(recordKey(messageId, direction, language));
  }

  put(record: TranslationRecord): void {
    this.records.set(recordKey(record.messageId, record.direction, record.language), record);
    if (!isFinal(record.status)) return;
    const line = `${JSON.stringify(record)}\n`;
    appendFileSync(this.path, line, { mode: 0o600 });
    this.bytes += Buffer.byteLength(line);
    if (this.bytes > MAX_BYTES * 1.5) this.compact();
  }

  private compact(): void {
    const finals = [...this.records.values()]
      .filter((r) => isFinal(r.status))
      .sort((a, b) => b.updatedAt - a.updatedAt);
    const kept: string[] = [];
    let size = 0;
    for (const record of finals) {
      const line = `${JSON.stringify(record)}\n`;
      size += Buffer.byteLength(line);
      if (size > MAX_BYTES) {
        this.records.delete(recordKey(record.messageId, record.direction, record.language));
        continue;
      }
      kept.push(line);
    }
    const content = kept.reverse().join("");
    const temp = `${this.path}.tmp`;
    writeFileSync(temp, content, { mode: 0o600 });
    renameSync(temp, this.path);
    this.bytes = Buffer.byteLength(content);
  }
}
