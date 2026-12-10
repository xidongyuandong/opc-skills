# t3-fanyi

Translation for [T3 Code](https://github.com/pingdotgg/t3code) as a T3 plugin, based on
[fanyi](https://github.com/JrCx7scC/claude-code-fanyi) (MIT), the Claude Code mod.

- **Your prompts:** text typed in your language reaches every provider (Claude, Codex, Cursor, …)
  in English. The thread keeps what you typed; the English that was sent shows under it.
- **Replies:** each finished assistant message gets a translation into your language, drawn
  under T3's own message row with T3's Markdown renderer. Translations are stored beside the
  conversation, never in it, so the history agents read stays English.

## Status

| Property | Value |
| --- | --- |
| Kind | Derived work. Translation logic ported from fanyi 0.13.0 (`mcp/translator.mjs`, `mcp/markdown.mjs`). |
| Target host | The plugin API of [pingdotgg/t3code#40222](https://github.com/pingdotgg/t3code/pull/40222) at `892e3afb`. That PR is labelled **experimental, DO NOT MERGE**; its API can change. |
| Engine | Any OpenAI-compatible Chat Completions API. fanyi's Apple on-device engine is not ported (a T3 server may be remote or not on macOS). |
| Clients | Web and desktop. Mobile is not done. |

## Layout

```
packages/core/      host-independent translation core (language checks, Markdown protection, API client)
plugin/plugin.json  manifest: id local.fanyi; permissions ui, routing, actions, server:events, server:services
plugin/server.ts    server entry: wraps provider sessions, listens for finished replies, registers commands
plugin/web.tsx      web entry: composes the assistant/user row slots, settings page, /fanyi toggle
plugin/lib/         service, settings, translation store, client cache, settings page
scripts/build.mjs   assembles dist/local.fanyi (core copied in; the host rejects symlinks)
scripts/install.mjs installs, checks (--check) or removes (--uninstall) the build in a T3 state directory
scripts/install-from-github.sh  sparse-clones this folder from GitHub, builds, installs, checks
INSTALL.md          the install guide
```

## How it attaches to T3

| Need | Extension point (#40222) |
| --- | --- |
| Prompt → English before any provider | `services.wrap` on `t3/orchestration-v2/ProviderSessionManager/ProviderSessionManagerV2` `open` and `get`. Wrappers can't change a call's arguments, only its result, so the returned session runtime is wrapped and its `startTurn`/`steerTurn` translate `message.text` first. Only `createdBy: "user"` text after `inlineContextLength` is translated; resumes, `/` and `!` commands are not. A failed or slow (30 s) translation sends the original. |
| Reply translation | `events.on({ eventType: "message.updated" })`, assistant messages with `streaming: false`. At most 3 run at once, retried after 2 s and 6 s, partial text kept while streaming. |
| Storage | `<stateDir>/plugin-data/local.fanyi/` (`translations.jsonl` ~3 MB newest, `settings.json`, `api-key` mode 0600). The host gives plugins no data directory; `stateDir` is derived from the server module's `plugin-generations` path. |
| Client data | Commands `translations.get`, `settings.get`, `settings.update`, `apiKey.set`, `models.list` through `host.invoke`. The host has no push channel for plugins, so the client polls once a second only while a visible translation is running. |
| Drawing | Slots `component:components/chat/TimelineAssistantRows/AssistantTimelineRow` and `…/TimelineUserMessageRow/UserTimelineRow`, each drawing `host.builtin(slot)` and then the translation. |

## Install

See **[INSTALL.md](INSTALL.md)**: install from GitHub with one command, check, upgrade and
uninstall, written so an agent can follow it step by step.

## Develop

```bash
npm ci                   # dev-only: effect, typescript and type packages
npm test                 # build, then 28 tests (core, plugin incl. server.ts on a fake host, installer)
npm run typecheck        # strict tsc over core, the built plugin, scripts and tests
node scripts/install.mjs --state-dir <isolated T3 home>/userdata
```

Building and installing need only Node 18.3+; the tests need Node 23.6+ (they run `.ts` directly).

## Verified and not verified (2026-12-10)

Verified here:

- 28 tests pass on Node 23.7 (`npm test`): 12 core, 11 plugin, 5 installer. They include the
  server entry activated from a real `plugin-generations` path: the wrapped `open`/`get` runtime sent
  "Fix the login" to the provider for "修一下登录" on both `startTurn` and `steerTurn`.
- `tsc` strict typecheck passes, including the web entry against React types.
- Manifest fields, permission names, service key, slot names, event and turn-input shapes were
  read from the #40222 source at `892e3afb`, as were the host modules a plugin may import
  (`effect` with `Effect`/`Option`, `react` with the hooks used) and the bundled-entry location.

Not verified (no T3 server was run; the branch needs Node 26.13.1, pnpm 12.14.0 and `vp`):

- That the kernel's service facade routes every caller of `ProviderSessionManagerV2` through the
  wrapper, and that spreading the session runtime keeps all of its members working.
- That the web entry loads, the rows render, and the settings route and `/fanyi` action appear.
- Performance of the 1 s polling with many visible rows; any real translation API call.
- Mobile (not implemented), and behavior once #40222 changes.

## Upstream asks

Two extension points would make this plugin stable instead of relying on internals:

1. A documented **turn-input hook** that may change the text sent to providers while keeping the
   stored message, instead of wrapping `ProviderSessionManagerV2`'s returned runtime.
2. An additive **message decoration slot** under a message's content, and a **push channel**
   from a plugin's server to its web code, instead of replacing whole row slots and polling.

## License

MIT. See [LICENSE](LICENSE); includes fanyi's copyright notice.
