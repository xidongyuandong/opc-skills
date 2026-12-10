import { dirname, basename, join } from "node:path";
import { fileURLToPath } from "node:url";

export const PLUGIN_ID = "local.fanyi";

/**
 * The host gives server plugins no data directory. Their code runs from a copied generation
 * under `<stateDir>/plugin-generations/…`, so the state directory is that folder's parent.
 */
export function stateDirFrom(moduleUrl: string): string {
  let dir = dirname(fileURLToPath(moduleUrl));
  while (dir !== dirname(dir)) {
    if (basename(dir) === "plugin-generations") return dirname(dir);
    dir = dirname(dir);
  }
  throw new Error("t3-fanyi: not running from a T3 plugin generation; cannot locate the state directory.");
}

export function dataDirFor(stateDir: string): string {
  return join(stateDir, "plugin-data", PLUGIN_ID);
}
