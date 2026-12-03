import { useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowLeft, Bot as BotIcon, Hand, Headphones, Inbox as InboxIcon, RotateCcw, Search, Send, Sparkles } from "lucide-react";
import { type FormEvent, useEffect, useRef, useState } from "react";
import { useParams } from "react-router-dom";
import { Avatar, Badge, EmptyState, Segmented, Skeleton, Spinner } from "@/components/ui";
import { api } from "@/lib/api";
import { notifyError, useDebounced } from "@/lib/hooks";
import { useLang, useT } from "@/lib/i18n";
import { cn, formatDate, renderMarkdown, timeAgo } from "@/lib/utils";
import { channelIcon } from "./BotsList";

function Thread({ botId, id, onBack }: { botId: string; id: string; onBack: () => void }) {
  const t = useT();
  const lang = useLang();
  const qc = useQueryClient();
  const { data, refetch } = useQuery({
    queryKey: ["conversation", botId, id], queryFn: () => api.get(`/bots/${botId}/conversations/${id}/`), refetchInterval: 4000,
  });
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const scroller = useRef<HTMLDivElement>(null);
  const count = data?.messages?.length ?? 0;
  useEffect(() => { scroller.current?.scrollTo({ top: scroller.current.scrollHeight }); }, [count]);

  const act = async (path: string, body?: any) => {
    setBusy(true);
    try {
      await api.post(`/bots/${botId}/conversations/${id}/${path}/`, body ?? {});
      await refetch();
      qc.invalidateQueries({ queryKey: ["conversations", botId] });
    } catch (e) {
      notifyError(e);
    } finally {
      setBusy(false);
    }
  };

  const reply = async (e: FormEvent) => {
    e.preventDefault();
    if (!text.trim()) return;
    const value = text;
    setText("");
    await act("reply", { text: value });
  };

  if (!data) return <div className="flex h-full items-center justify-center"><Spinner className="h-6 w-6" /></div>;
  const contact = data.contact ?? {};
  const Icon = channelIcon[data.channel] ?? InboxIcon;

  return (
    <div className="flex h-full flex-col">
      <div className="flex items-center gap-3 border-b border-white/[0.08] px-4 py-3">
        <button className="btn-icon btn-ghost lg:hidden" onClick={onBack}><ArrowLeft className="h-4 w-4" /></button>
        <Avatar name={contact.display_name} size={40} />
        <div className="min-w-0 flex-1">
          <div className="truncate font-semibold text-white">{contact.display_name}</div>
          <div className="flex items-center gap-1.5 text-xs text-slate-400"><Icon className="h-3 w-3" />{data.channel}{contact.phone && ` · ${contact.phone}`}{contact.username && ` · @${contact.username}`}</div>
        </div>
        {data.needs_human ? (
          <button className="btn-glass btn-sm" disabled={busy} onClick={() => act("resolve")}><RotateCcw className="h-3.5 w-3.5" />{t("inbox.resolve")}</button>
        ) : (
          <button className="btn-primary btn-sm" disabled={busy} onClick={() => act("takeover")}><Hand className="h-3.5 w-3.5" />{t("inbox.takeover")}</button>
        )}
      </div>
      <div ref={scroller} className="flex-1 space-y-2.5 overflow-y-auto px-4 py-5">
        {data.messages.map((m: any) => {
          const mine = m.direction === "out";
          return (
            <div key={m.id} className={cn("flex flex-col", mine ? "items-end" : "items-start")}>
              <div className={cn("max-w-[80%] rounded-3xl px-4 py-2.5 text-sm leading-relaxed",
                !mine ? "rounded-bl-md bg-white/[0.08] text-slate-100"
                  : m.sender === "operator" ? "rounded-br-md bg-gradient-to-br from-aqua-500 to-sky-700 text-white"
                    : "rounded-br-md bg-gradient-to-br from-brand-500 to-brand-700 text-white")}>
                {m.kind && m.kind !== "text" && <div className="mb-1 text-xs opacity-75">📎 {m.kind}</div>}
                {m.text ? <div className="prose-chat" dangerouslySetInnerHTML={{ __html: renderMarkdown(m.text) }} /> : !m.kind && <span className="opacity-60">…</span>}
              </div>
              <div className="mt-1 flex items-center gap-1 px-2 text-[10px] text-slate-500">
                {m.sender === "operator" ? <><Headphones className="h-3 w-3" />{m.operator_email || t("inbox.operator")}</>
                  : m.sender === "bot" ? <>{m.ai_generated ? <Sparkles className="h-3 w-3 text-brand-300" /> : <BotIcon className="h-3 w-3" />}{t("inbox.bot")}</> : null}
                <span>· {formatDate(m.created_at, lang)}</span>
              </div>
            </div>
          );
        })}
      </div>
      <form onSubmit={reply} className="flex gap-2 border-t border-white/[0.08] p-3">
        <input className="input" value={text} onChange={(e) => setText(e.target.value)} placeholder={t("inbox.placeholder")} />
        <button className="btn-primary px-4" disabled={busy || !text.trim()}>{busy ? <Spinner /> : <Send className="h-4 w-4" />}</button>
      </form>
    </div>
  );
}

export default function Inbox() {
  const t = useT();
  const lang = useLang();
  const { botId = "" } = useParams();
  const [filter, setFilter] = useState<"all" | "human">("all");
  const [search, setSearch] = useState("");
  const [selected, setSelected] = useState<string | null>(null);
  const debounced = useDebounced(search);
  const { data, isLoading } = useQuery({
    queryKey: ["conversations", botId, filter, debounced],
    queryFn: () => api.get(`/bots/${botId}/conversations/`, { needs_human: filter === "human" ? "true" : undefined, search: debounced || undefined, page_size: 50 }),
    refetchInterval: 6000,
  });
  const list: any[] = data?.results ?? [];

  return (
    <div className="glass-strong grid h-[calc(100vh-230px)] min-h-[560px] overflow-hidden rounded-[2rem] lg:grid-cols-[360px_1fr]">
      <div className={cn("flex min-h-0 flex-col border-white/[0.08] lg:border-r", selected && "hidden lg:flex")}>
        <div className="space-y-3 border-b border-white/[0.08] p-4">
          <div className="flex items-center justify-between">
            <h2 className="font-sans text-lg font-semibold text-white">{t("inbox.title")}</h2>
            <Badge tone="brand">{data?.count ?? 0}</Badge>
          </div>
          <Segmented value={filter} onChange={setFilter} className="w-full" options={[
            { value: "all", label: t("inbox.all") }, { value: "human", label: <span className="flex items-center gap-1.5"><Hand className="h-3.5 w-3.5" />{t("inbox.needsHuman")}</span> },
          ]} />
          <div className="relative">
            <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-500" />
            <input className="input input-sm pl-9" placeholder={t("common.search")} value={search} onChange={(e) => setSearch(e.target.value)} />
          </div>
        </div>
        <div className="flex-1 overflow-y-auto p-2">
          {isLoading && [0, 1, 2, 3].map((i) => <Skeleton key={i} className="m-2 h-16 rounded-2xl" />)}
          {!isLoading && !list.length && <p className="p-6 text-center text-sm text-slate-500">{t("inbox.empty")}</p>}
          {list.map((c) => {
            const Icon = channelIcon[c.channel] ?? InboxIcon;
            return (
              <button key={c.id} onClick={() => setSelected(c.id)}
                className={cn("flex w-full items-start gap-3 rounded-2xl p-3 text-left transition", selected === c.id ? "bg-white/[0.1]" : "hover:bg-white/[0.05]")}>
                <div className="relative">
                  <Avatar name={c.contact?.display_name} size={42} />
                  <span className="absolute -bottom-0.5 -right-0.5 grid h-5 w-5 place-items-center rounded-full bg-ink-900 ring-2 ring-ink-900"><Icon className="h-3 w-3 text-slate-300" /></span>
                </div>
                <div className="min-w-0 flex-1">
                  <div className="flex items-center justify-between gap-2">
                    <span className="truncate font-medium text-white">{c.contact?.display_name}</span>
                    <span className="shrink-0 text-[11px] text-slate-500">{timeAgo(c.last_message_at, lang)}</span>
                  </div>
                  <div className="mt-0.5 flex items-center gap-2">
                    <span className="truncate text-xs text-slate-400">{c.last_message?.sender === "operator" ? "↪ " : ""}{c.last_message?.text}</span>
                    {c.needs_human && <span className="ml-auto h-2 w-2 shrink-0 animate-pulse rounded-full bg-amber-400" />}
                  </div>
                </div>
              </button>
            );
          })}
        </div>
      </div>
      <div className={cn("min-h-0", !selected && "hidden lg:block")}>
        {selected ? <Thread key={selected} botId={botId} id={selected} onBack={() => setSelected(null)} />
          : <div className="flex h-full items-center justify-center p-6"><EmptyState icon={<InboxIcon className="h-8 w-8" />} title={t("inbox.select")} /></div>}
      </div>
    </div>
  );
}
