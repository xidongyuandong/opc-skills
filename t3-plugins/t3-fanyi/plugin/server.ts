// t3-fanyi server entry: prompts in your language reach every provider in English, and each
// finished reply gets a translation kept beside the conversation, never in it.
import { Effect, Option } from "effect";
import { dataDirFor, stateDirFrom } from "./lib/paths.ts";
import { FanyiService, type ConversationMessage } from "./lib/service.ts";
import { SettingsStore } from "./lib/settings.ts";
import { TranslationStore } from "./lib/store.ts";

const SESSION_MANAGER_KEY = "t3/orchestration-v2/ProviderSessionManager/ProviderSessionManagerV2";

interface TurnMessage {
  readonly messageId: string;
  readonly text: string;
  readonly createdBy: string;
}

interface TurnInput {
  readonly message: TurnMessage;
  readonly inlineContextLength?: number;
  readonly resume?: true;
}

type TurnMethod = (input: TurnInput) => Effect.Effect<unknown, unknown>;

interface SessionRuntime {
  readonly startTurn: TurnMethod;
  readonly steerTurn: TurnMethod;
}

interface StoredEvent {
  readonly event: { readonly type: string; readonly payload?: unknown };
}

/** The subset of the #40222 ServerPluginHost this plugin uses. */
interface Host {
  readonly events: {
    readonly on: (
      filter: { readonly eventType?: string },
      handler: (event: StoredEvent) => void,
    ) => void;
  };
  readonly services: {
    readonly list: () => readonly { readonly key: string }[];
    readonly wrap: (
      key: string,
      member: string,
      run: (args: readonly unknown[], next: () => unknown) => unknown,
    ) => void;
  };
  readonly commands: {
    readonly register: (
      name: string,
      command: { readonly run: (input: unknown) => unknown },
    ) => void;
  };
}

const logger = {
  warn: (message: string, detail?: unknown): void => {
    console.warn(message, detail ?? "");
  },
};

function isConversationMessage(value: unknown): value is ConversationMessage {
  const m = value as Partial<ConversationMessage> | null;
  return (
    typeof m?.id === "string" &&
    typeof m.role === "string" &&
    typeof m.text === "string" &&
    typeof m.streaming === "boolean"
  );
}

function translateTurn(service: FanyiService, method: TurnMethod): TurnMethod {
  return (input) =>
    Effect.flatMap(
      Effect.promise(() =>
        service.translatePrompt({
          messageId: input.message.messageId,
          text: input.message.text,
          createdBy: input.message.createdBy,
          ...(input.inlineContextLength === undefined
            ? {}
            : { inlineContextLength: input.inlineContextLength }),
          ...(input.resume ? { resume: true } : {}),
        }),
      ),
      (english) =>
        method(english === undefined ? input : { ...input, message: { ...input.message, text: english } }),
    );
}

/** The runtime the provider adapter returned, with its turn entry points translating first. */
function wrapRuntime(service: FanyiService, runtime: SessionRuntime): SessionRuntime {
  return {
    ...runtime,
    startTurn: translateTurn(service, runtime.startTurn),
    steerTurn: translateTurn(service, runtime.steerTurn),
  };
}

export function activate(host: Host): void {
  const dataDir = dataDirFor(stateDirFrom(import.meta.url));
  const service = new FanyiService({
    store: new TranslationStore(dataDir),
    settings: new SettingsStore(dataDir),
    logger,
  });

  if (host.services.list().some((s) => s.key === SESSION_MANAGER_KEY)) {
    // Wrappers cannot change a call's arguments, only its result, so the session runtime that
    // open/get return is wrapped instead. Every provider's turns pass through it.
    host.services.wrap(SESSION_MANAGER_KEY, "open", (_args, next) =>
      Effect.map(next() as Effect.Effect<SessionRuntime>, (runtime) => wrapRuntime(service, runtime)),
    );
    host.services.wrap(SESSION_MANAGER_KEY, "get", (_args, next) =>
      Effect.map(next() as Effect.Effect<Option.Option<SessionRuntime>>, (found) =>
        Option.map(found, (runtime) => wrapRuntime(service, runtime)),
      ),
    );
  } else {
    logger.warn("t3-fanyi: provider session service not found; prompts will not be translated");
  }

  host.events.on({ eventType: "message.updated" }, (stored) => {
    const payload = stored.event.payload;
    if (isConversationMessage(payload)) service.onMessage(payload);
  });

  host.commands.register("translations.get", { run: (input) => service.lookup(input) });
  host.commands.register("settings.get", { run: () => service.getSettings() });
  host.commands.register("settings.update", { run: (input) => service.updateSettings(input) });
  host.commands.register("apiKey.set", { run: (input) => service.setApiKey(input) });
  host.commands.register("models.list", { run: () => service.listModels() });
}
