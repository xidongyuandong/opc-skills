# Installing t3-fanyi (guide for agents and people)

t3-fanyi adds translation to [T3 Code](https://github.com/pingdotgg/t3code): prompts typed in
your language reach every provider in English, and each reply gets a translation under it.
This guide installs it from GitHub. Each step says what to run, what success looks like, and
when to stop. An agent can follow it from top to bottom.

- Source: `https://github.com/xidongyuandong/opc-skills`, folder `t3-plugins/t3-fanyi`
- Plugin id: `local.fanyi` (installed folder `<state-dir>/plugins/local.fanyi`)
- Installer: [`scripts/install-from-github.sh`](scripts/install-from-github.sh), which wraps
  [`scripts/build.mjs`](scripts/build.mjs) and [`scripts/install.mjs`](scripts/install.mjs)

## Rules for an agent

1. **Never put an API key in a command, file, log or chat.** The user enters it in T3's
   Translation settings page, or sets `FANYI_API_KEY` in the T3 server's environment.
2. **`~/.t3/userdata` is the user's live T3.** Install there only after the user agrees, by
   adding `--allow-live-install`. For a trial, use an isolated T3 home (step 1).
3. Run every check below and report its real output. If a step's success line does not
   appear, stop and report the step, the command and its error; do not work around it.

## Step 0 — Preconditions

Run:

```bash
git --version   # needs 2.25 or newer
node -v         # needs v18.3 or newer
```

T3 must be a build that **has the plugin API** of
[pingdotgg/t3code#40222](https://github.com/pingdotgg/t3code/pull/40222) (marked experimental).
Stock T3 releases do not load plugins. Ways to tell, any one is enough:

- the app has **Settings > Plugins**;
- an agent running inside T3 has the MCP tools `plugins_list` and `plugins_set_enabled`;
- in a source checkout, `apps/server/src/plugins/PluginService.ts` exists;
- `<state-dir>/plugins-state.json` exists (written once such a server has run).

If none holds, stop: tell the user this T3 cannot load plugins yet.

## Step 1 — Pick the state directory

The state directory is the T3 server's data folder: the one that holds its `statev2.sqlite`.

| How T3 runs | `--state-dir` |
| --- | --- |
| Desktop app or `t3` command | `${T3CODE_HOME:-$HOME/.t3}/userdata` (the installer's default) |
| `vp run dev --home-dir <dir>` (source checkout) | `<dir>/userdata` |
| Other dev setups | whichever of `<home>/userdata` or `<home>/dev` holds `statev2.sqlite` |

Check:

```bash
STATE_DIR="${T3CODE_HOME:-$HOME/.t3}/userdata"   # or the row above that applies
test -f "$STATE_DIR/statev2.sqlite" && echo "state dir ok: $STATE_DIR"
```

Success: `state dir ok: …`. If nothing prints, T3 has not run with that home yet, or the path
is wrong; stop. If it resolves to `~/.t3/userdata`, ask the user before step 2.

## Step 2 — Install from GitHub

**A. One command** (macOS, Linux, WSL):

```bash
curl -fsSL https://raw.githubusercontent.com/xidongyuandong/opc-skills/main/t3-plugins/t3-fanyi/scripts/install-from-github.sh \
  | bash -s -- --state-dir "$STATE_DIR" --language zh-Hans
```

Add `--allow-live-install` when `STATE_DIR` is `~/.t3/userdata` and the user agreed. Add
`--dry-run` first to see what would change. `--language` takes a BCP 47 tag (`zh-Hans`,
`zh-Hant`, `ja`, `ko`, `es`, …); leave it out to choose later in settings.

Success output ends with:

```
Installed local.fanyi to <state-dir>/plugins/local.fanyi.
…
OK: local.fanyi 0.1.0 installed at <state-dir>/plugins/local.fanyi (N files match the build).
```

**B. Same thing by hand** (any OS with git and Node; in PowerShell write the path in place of
`"$STATE_DIR"`):

```bash
git clone --depth 1 --filter=blob:none --sparse https://github.com/xidongyuandong/opc-skills.git opc-skills
cd opc-skills
git sparse-checkout set t3-plugins/t3-fanyi
node t3-plugins/t3-fanyi/scripts/build.mjs
node t3-plugins/t3-fanyi/scripts/install.mjs --state-dir "$STATE_DIR" --language zh-Hans
node t3-plugins/t3-fanyi/scripts/install.mjs --state-dir "$STATE_DIR" --check
```

Success: the last command prints `OK: local.fanyi … files match the build.`

Exit codes: `0` ok; `1` failed check or a conflicting folder (nothing was overwritten); `2`
usage error, missing state dir, or refused live install.

## Step 3 — Enable and trust the plugin in T3

New plugins start **disabled**. Either:

- **In the app:** Settings > Plugins → choose the environment → enable **Fanyi translation** →
  **Trust this version** (each web or desktop client approves the code once).
- **As an agent inside T3** (needs a full-access thread): call `plugins_set_enabled` with
  `{"id": "local.fanyi", "enabled": true}`, then `plugins_list` and confirm `local.fanyi` shows
  `status: "active"` with no `error`. The **Trust this version** click in each client is still
  the user's; tell them to do it.

If T3 was running during step 2 and the plugin is not listed, call `plugins_reload` with
`{"id": "local.fanyi"}`, or use **Refresh** in Settings > Plugins.

## Step 4 — Configure

Open the **Translation** settings page (the plugin adds it to Settings), then:

1. turn **Translation on** (or install with `--enable-translation`);
2. set **Your language**, **API host** (default `https://opencode.ai/zen/go/v1`) and **Model**
   (default `deepseek-v4.1-flash`; **↻ Load models** lists the host's models);
3. the user pastes the **API key** and presses Enter. Only its last four characters are shown
   again. It is stored at `<state-dir>/plugin-data/local.fanyi/api-key` (mode 0600).

Any OpenAI-compatible Chat Completions API works.

## Step 5 — Verify it works

As an agent inside T3, call `plugins_invoke` with
`{"id": "local.fanyi", "method": "settings.get"}`. Expected: `enabled: true`, your `language`,
and `hasApiKey: true`. The key itself is never returned.

Then the user sends a prompt in their language in any thread:

- under the prompt, the English that was sent appears (`↳ …`);
- under the reply, a dim box shows its translation (`Translating…` first).

## Upgrade, check, uninstall

```bash
# upgrade to the latest main (or --ref <tag|commit>); keeps settings and the key
curl -fsSL https://raw.githubusercontent.com/xidongyuandong/opc-skills/main/t3-plugins/t3-fanyi/scripts/install-from-github.sh | bash -s -- --state-dir "$STATE_DIR"
# verify the installed copy against a ref
… | bash -s -- --state-dir "$STATE_DIR" --check
# remove the plugin (add --purge-data to also delete settings, key and saved translations)
… | bash -s -- --state-dir "$STATE_DIR" --uninstall
```

After an upgrade, T3 asks each client to trust the new version again. The installed commit is
recorded in `<state-dir>/plugin-data/local.fanyi/install.json`.

## Troubleshooting

| Symptom | Cause and fix |
| --- | --- |
| `Refusing to install into the live T3 install` | `STATE_DIR` is `~/.t3/userdata`. Get the user's agreement, add `--allow-live-install`. |
| `State directory does not exist` | Wrong row in step 1, or T3 never ran with that home. |
| `… exists and is not local.fanyi; not touching it.` | Another plugin uses the folder. Resolve by hand; the installer will not overwrite it. |
| `Note: no plugins-state.json here yet` | This T3 has not run with the plugin API. Check step 0. |
| Plugin `error` mentions compilation | The T3 build's plugin API changed. Report the error and the T3 commit. |
| Replies show `Translation failed: HTTP 401` | Wrong or missing API key (step 4). |
| `t3-fanyi: provider session service not found` in the server log | The T3 build lacks the service this plugin wraps; prompts are sent as typed, replies still translate. |

## What this does not do

- It only supports T3 builds with the #40222 plugin API, which is experimental and may change.
- Mobile clients show no translations.
- It does not install T3, Node or git, and it never handles the API key.
