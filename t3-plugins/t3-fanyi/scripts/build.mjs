// Assembles the self-contained plugin directory the T3 host loads: the plugin sources plus the
// core package copied in as ./core. The host rejects symlinks, so everything is a real copy.
import { cpSync, existsSync, mkdirSync, rmSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const root = dirname(dirname(fileURLToPath(import.meta.url)));
const out = join(root, "dist", "local.fanyi");

if (existsSync(out)) rmSync(out, { recursive: true });
mkdirSync(out, { recursive: true });
cpSync(join(root, "plugin"), out, { recursive: true, dereference: true });
cpSync(join(root, "packages", "core", "src"), join(out, "core"), { recursive: true, dereference: true });
cpSync(join(root, "LICENSE"), join(out, "LICENSE"));

process.stdout.write(`${out}\n`);
