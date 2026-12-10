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

## Step 0 — Tools

```bash
git --version   # needs 2.25 or newer
node -v         # needs v18.3 or newer
```

Success: both print a version at or above the minimum. Otherwise stop: the installer needs both.

## Step 1 — Set `STATE_DIR`

`STATE_DIR` is the T3 server's data folder: the one that holds its `statev2.sqlite`. Every
later command uses it.

| Situation | `STATE_DIR` |
| --- | --- |
| Desktop app or `t3` command | `${T3CODE_HOME:-$HOME/.t3}/userdata` (the installer's default) |
| `vp run dev --home-dir <dir>` (source checkout) | `<dir>/userdata` |
| Other dev setups | whichever of `<home>/userdata` or `<home>/dev` holds `statev2.sqlite` |
| Trial in an isolated home `<home>` | `<home>/userdata` |

```bash
STATE_DIR="${T3CODE_HOME:-$HOME/.t3}/userdata"   # or the row above that applies
test -f "$STATE_DIR/statev2.sqlite" && echo "state dir ok: $STATE_DIR"
```

Success: `state dir ok: …`. If nothing prints, T3 has not run with that home yet or the path is
wrong; stop. If `STATE_DIR` is `~/.t3/userdata` (the user's live T3), ask the user before step 3.

## Step 2 — Does this T3 load plugins?

The plugin only runs in a T3 build that has the plugin API of
[pingdotgg/t3code#40222](https://github.com/pingdotgg/t3code/pull/40222) (marked experimental).
Stock T3 releases ignore it. Any one of these means yes:

- the app has **Settings > Plugins**;
- an agent running inside T3 has the MCP tools `plugins_list` and `plugins_set_enabled`;
- in a source checkout, `apps/server/src/plugins/PluginService.ts` exists;
- `$STATE_DIR/plugins-state.json` exists (written once such a server has run with this home).

Decide:

- **Yes** → continue.
- **No, and this is the user's real T3** → stop and tell the user this T3 cannot load plugins.
- **No, but this is a trial in an isolated home, or the user asked to stage the plugin for a
  plugin-capable T3 they will run with this home later** → continue. The installer prints
  `Note: no plugins-state.json here yet`; that is expected here. Steps 4–6 wait until that T3 runs
  with this home: `T3CODE_HOME=<home> t3` for the `t3` command, or `vp run dev --home-dir <home>`
  in a source checkout.

## Step 3 — Install from GitHub

**A. One command** (macOS, Linux, WSL):

```bash
curl -fsSL https://raw.githubusercontent.com/xidongyuandong/opc-skills/main/t3-plugins/t3-fanyi/scripts/install-from-github.sh \
  | bash -s -- --state-dir "$STATE_DIR" --language zh-Hans
```

Then verify the installed copy (path A's check command, written out in full):

```bash
curl -fsSL https://raw.githubusercontent.com/xidongyuandong/opc-skills/main/t3-plugins/t3-fanyi/scripts/install-from-github.sh \
  | bash -s -- --state-dir "$STATE_DIR" --check
```

The install already runs this check at its end; running it again is how you confirm later.
Options that pick the source (`--ref`, `--repo`, `--src-dir`) must be repeated on `--check`;
`--check` compares the installed copy with the build of that `--ref` (default `main`). Add
any option from the table below to both commands, e.g. `--src-dir "$HOME/src/opc-skills"`.

Installer options (path A):

| Option | Meaning |
| --- | --- |
| `--state-dir DIR` | where to install (default `${T3CODE_HOME:-~/.t3}/userdata`) |
| `--language TAG` | seed the translation language: `zh-Hans`, `zh-Hant`, `ja`, `ko`, `es`, … (BCP 47) |
| `--enable-translation` | seed translation as on (it still needs an API key, step 5) |
| `--allow-live-install` | required when `STATE_DIR` is `~/.t3/userdata`; add only after the user agrees |
| `--dry-run` | print what would change and change nothing in `STATE_DIR` |
| `--ref REF` | branch, tag or commit to install (default `main`) |
| `--repo URL` | repository (default `https://github.com/xidongyuandong/opc-skills.git`) |
| `--src-dir DIR` | where the sparse checkout is kept (default `${XDG_CACHE_HOME:-~/.cache}/t3-fanyi/opc-skills`) |
| `--check` | only verify an installed copy against the build of `--ref` |
| `--uninstall` [`--purge-data`] | remove the plugin [and its settings, key and saved translations] |

Settings are written only when `--language` or `--enable-translation` is given; installing,
upgrading or checking without them keeps the saved settings and API key.

Success output of the install ends with:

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

Success: the last command prints `OK: local.fanyi … files match the build.` `install.mjs`
takes the same `--state-dir`, `--language`, `--enable-translation`, `--allow-live-install`,
`--dry-run`, `--check`, `--uninstall` and `--purge-data` options.

Exit codes (both paths): `0` ok; `1` failed check or a conflicting folder (nothing was
overwritten); `2` usage error, missing state dir, or refused live install.

## Step 4 — Enable and trust the plugin in T3

New plugins start **disabled**. Either:

- **In the app:** Settings > Plugins → choose the environment → enable **Fanyi translation** →
  **Trust this version** (each web or desktop client approves the code once).
- **As an agent inside T3** (needs a full-access thread): call `plugins_set_enabled` with
  `{"id": "local.fanyi", "enabled": true}`, then `plugins_list` and confirm `local.fanyi` shows
  `status: "active"` with no `error`. The **Trust this version** click in each client is still
  the user's; tell them to do it.

If T3 was running during step 3 and the plugin is not listed, call `plugins_reload` with
`{"id": "local.fanyi"}`, or use **Refresh** in Settings > Plugins.

## Step 5 — Configure

Open the **Translation** settings page (the plugin adds it to Settings), then:

1. turn **Translation on** (or install with `--enable-translation`);
2. set **Your language**, **API host** (default `https://opencode.ai/zen/go/v1`) and **Model**
   (default `deepseek-v4.1-flash`; **↻ Load models** lists the host's models);
3. the user pastes the **API key** and presses Enter. Only its last four characters are shown
   again. It is stored at `<state-dir>/plugin-data/local.fanyi/api-key` (mode 0600).

Any OpenAI-compatible Chat Completions API works.

## Step 6 — Verify it works

As an agent inside T3, call `plugins_invoke` with
`{"id": "local.fanyi", "method": "settings.get"}`. Expected: `enabled: true`, your `language`,
and `hasApiKey: true`. The key itself is never returned.

Then the user sends a prompt in their language in any thread:

- under the prompt, the English that was sent appears (`↳ …`);
- under the reply, a dim box shows its translation (`Translating…` first).

## Upgrade, check, uninstall

```bash
URL=https://raw.githubusercontent.com/xidongyuandong/opc-skills/main/t3-plugins/t3-fanyi/scripts/install-from-github.sh
# upgrade to the latest main (add --ref <tag|commit> to pin); keeps settings and the key
curl -fsSL "$URL" | bash -s -- --state-dir "$STATE_DIR"
# verify the installed copy against main's build
curl -fsSL "$URL" | bash -s -- --state-dir "$STATE_DIR" --check
# remove the plugin (add --purge-data to also delete settings, key and saved translations)
curl -fsSL "$URL" | bash -s -- --state-dir "$STATE_DIR" --uninstall
```

Add `--allow-live-install` to upgrade or uninstall when `STATE_DIR` is `~/.t3/userdata`. After
an upgrade, T3 asks each client to trust the new version again. The installed repo, ref and
commit are recorded in `$STATE_DIR/plugin-data/local.fanyi/install.json`.

## Troubleshooting

| Symptom | Cause and fix |
| --- | --- |
| `Refusing to install into the live T3 install` | `STATE_DIR` is `~/.t3/userdata`. Get the user's agreement, add `--allow-live-install`. |
| `State directory does not exist` | Wrong row in step 1, or T3 never ran with that home. |
| `… exists and is not local.fanyi; not touching it.` | Another plugin uses the folder. Resolve by hand; the installer will not overwrite it. |
| `git clone` / `git fetch` fails (`Could not resolve host`, `Operation not permitted`) | No network to github.com, or the agent's sandbox blocks writing the checkout. Fix the environment (network, or run outside the sandbox / pick a writable `--src-dir`), delete the half-made `--src-dir`, rerun the same command. |
| `$REF not found` / `couldn't find remote ref` | The `--ref` does not exist on `--repo`. |
| `Note: no plugins-state.json here yet` | This T3 has not run with the plugin API with this home. Expected for a trial or staged install (step 2); otherwise check step 2. |
| Plugin `error` mentions compilation | The T3 build's plugin API changed. Report the error and the T3 commit. |
| Replies show `Translation failed: HTTP 401` | Wrong or missing API key (step 5). |
| `t3-fanyi: provider session service not found` in the server log | The T3 build lacks the service this plugin wraps; prompts are sent as typed, replies still translate. |

## What this does not do

- It only supports T3 builds with the #40222 plugin API, which is experimental and may change.
- Mobile clients show no translations.
- It does not install T3, Node or git, and it never handles the API key.
