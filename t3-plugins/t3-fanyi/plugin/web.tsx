// t3-fanyi web entry: draws each reply's translation under T3's own row, and the English that
// was sent under each prompt typed in another language.
import { useEffect, useState, useSyncExternalStore, type ComponentType, type ReactNode } from "react";
import { TranslationClient, type ClientSettings, type MessageTranslations } from "./lib/client.ts";
import { SettingsPage } from "./lib/SettingsPage.tsx";

const ASSISTANT_ROW = "component:components/chat/TimelineAssistantRows/AssistantTimelineRow";
const USER_ROW = "component:components/chat/TimelineUserMessageRow/UserTimelineRow";
const SETTINGS_ROUTE = "settings";

interface MessageRow {
  readonly message: { readonly id: string; readonly text: string; readonly streaming: boolean };
}
interface RowProps {
  readonly row: MessageRow;
}
interface MarkdownProps {
  readonly text: string;
  readonly cwd: string | undefined;
  readonly className?: string;
}

/** The subset of the #40222 WebPluginHost this plugin uses. */
interface Host {
  readonly builtin: <P extends object>(slot: string) => ComponentType<P>;
  readonly register: (
    contributions: readonly { readonly slot: string; readonly component: ComponentType<never> }[],
  ) => void;
  readonly style: (css: string) => void;
  readonly invoke: (method: string, input?: unknown) => Promise<unknown>;
  readonly routes: {
    readonly register: (
      routes: readonly { readonly id: string; readonly title: string; readonly component: ComponentType }[],
    ) => void;
    readonly path: (id: string) => string;
  };
  readonly navigation: {
    readonly register: (
      items: readonly { readonly id: string; readonly title: string; readonly path: string; readonly location?: string }[],
    ) => void;
  };
  readonly actions: {
    readonly register: (
      actions: readonly {
        readonly id: string;
        readonly title: string;
        readonly description?: string;
        readonly slashCommand?: string;
        readonly run: () => void | Promise<void>;
      }[],
    ) => void;
  };
  readonly onDispose: (dispose: () => void) => void;
}

const CSS = `
.fanyi-box { margin: 4px 4px 2px; padding: 6px 10px; border-left: 2px solid color-mix(in srgb, currentColor 25%, transparent); opacity: .72; font-size: .95em; }
.fanyi-note { margin: 2px 4px; opacity: .55; font-size: .85em; white-space: pre-wrap; }
.fanyi-status { opacity: .55; font-size: .85em; font-style: italic; }
`;

function useSettings(client: TranslationClient): ClientSettings | null {
  return useSyncExternalStore(client.subscribe, client.settingsSnapshot);
}

function useTranslation(
  client: TranslationClient,
  id: string,
  request: { readonly role: "user" | "assistant"; readonly text?: string } | null,
): MessageTranslations | undefined {
  useEffect(() => {
    if (request) client.request(id, request.role, request.text);
  }, [client, id, request?.role, request?.text]);
  return useSyncExternalStore(client.subscribe, () => client.translation(id));
}

export default function activate(host: Host): void {
  const client = new TranslationClient(host.invoke);
  host.onDispose(() => client.dispose());
  host.style(CSS);
  const Markdown = host.builtin<MarkdownProps>("markdown");
  const AssistantRow = host.builtin<RowProps>(ASSISTANT_ROW);
  const UserRow = host.builtin<RowProps>(USER_ROW);

  function ReplyTranslation({ row }: RowProps): ReactNode {
    const settings = useSettings(client);
    const active = Boolean(settings?.enabled && settings.translateReplies && !row.message.streaming);
    const t = useTranslation(
      client,
      row.message.id,
      active ? { role: "assistant", text: row.message.text } : null,
    );
    if (!active || !t?.local) return null;
    const { status, text, error } = t.local;
    if (status === "skipped") return null;
    if (status === "failed") {
      return <div className="fanyi-box fanyi-status">Translation failed: {error ?? "unknown error"}</div>;
    }
    if (!text) return <div className="fanyi-box fanyi-status">Translating…</div>;
    return (
      <div className="fanyi-box" lang={settings?.language}>
        <Markdown text={text} cwd={undefined} />
      </div>
    );
  }

  function SentEnglish({ row }: RowProps): ReactNode {
    const settings = useSettings(client);
    const active = Boolean(settings?.enabled && settings.translatePrompts);
    const t = useTranslation(client, row.message.id, active ? { role: "user" } : null);
    if (!active || t?.en?.status !== "done") return null;
    return <div className="fanyi-note" lang="en">↳ {t.en.text}</div>;
  }

  function TranslatedAssistantRow(props: RowProps): ReactNode {
    return (
      <>
        <AssistantRow {...props} />
        <ReplyTranslation row={props.row} />
      </>
    );
  }

  function TranslatedUserRow(props: RowProps): ReactNode {
    return (
      <>
        <UserRow {...props} />
        <SentEnglish row={props.row} />
      </>
    );
  }

  // No id: each replaces its slot's default and draws the original inside.
  host.register([
    { slot: ASSISTANT_ROW, component: TranslatedAssistantRow as ComponentType<never> },
    { slot: USER_ROW, component: TranslatedUserRow as ComponentType<never> },
  ]);

  function Settings(): ReactNode {
    const settings = useSettings(client);
    const [, rerender] = useState(0);
    return <SettingsPage client={client} settings={settings} onChange={() => rerender((n) => n + 1)} />;
  }

  host.routes.register([{ id: SETTINGS_ROUTE, title: "Translation", component: Settings }]);
  host.navigation.register([
    { id: "settings", title: "Translation", path: host.routes.path(SETTINGS_ROUTE), location: "settings" },
  ]);
  host.actions.register([
    {
      id: "toggle",
      title: "Toggle translation",
      description: "Translate prompts to English and replies to your language",
      slashCommand: "fanyi",
      run: () => client.toggle(),
    },
  ]);
}
