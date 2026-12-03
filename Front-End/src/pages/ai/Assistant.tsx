import { useQuery, useQueryClient } from "@tanstack/react-query";
import { AnimatePresence, motion } from "framer-motion";
import {
  BarChart3, BookOpen, Compass, Lightbulb, MessageSquarePlus, PanelLeft, PenLine, Send, Sparkles, Square, Trash2,
} from "lucide-react";
import { type FormEvent, type KeyboardEvent, useEffect, useRef, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { Spinner } from "@/components/ui";
import { api, stream } from "@/lib/api";
import { notifyError } from "@/lib/hooks";
import { useLang, useT } from "@/lib/i18n";
import { cn, renderMarkdown, timeAgo } from "@/lib/utils";

const MODES = [
  { value: "guide", icon: Compass, color: "from-brand-500 to-indigo-500" },
  { value: "tutor", icon: BookOpen, color: "from-emerald-500 to-teal-500" },
  { value: "ideas", icon: Lightbulb, color: "from-amber-400 to-orange-500" },
  { value: "copywriter", icon: PenLine, color: "from-fuchsia-500 to-pink-500" },
  { value: "analyst", icon: BarChart3, color: "from-aqua-500 to-sky-600" },
];

interface Msg { id: string; role: "user" | "assistant"; content: string; suggestions?: string[]; is_fallback?: boolean; streaming?: boolean }

export default function Assistant() {
  const t = useT();
  const lang = useLang();
  const qc = useQueryClient();
  const [params, setParams] = useSearchParams();
  const [threadId, setThreadId] = useState<string | null>(params.get("thread"));
  const [mode, setMode] = useState(params.get("mode") || "guide");
  const [messages, setMessages] = useState<Msg[]>([]);
  const [input, setInput] = useState("");
  const [busy, setBusy] = useState(false);
  const [sidebar, setSidebar] = useState(false);
  const abort = useRef<AbortController | null>(null);
  const scroller = useRef<HTMLDivElement>(null);
  const textarea = useRef<HTMLTextAreaElement>(null);

  const { data: threads } = useQuery({ queryKey: ["threads"], queryFn: () => api.get("/ai/assistant/threads/", { page_size: 50 }) });
  const { data: suggestions } = useQuery({
    queryKey: ["suggestions", mode, lang], queryFn: () => api.get("/ai/assistant/suggestions/", { mode }),
  });

  const created = useRef<string | null>(null);
  useEffect(() => {
    if (!threadId) { setMessages([]); return; }
    if (created.current === threadId) return; // thread was just created by send(): keep the live messages
    let alive = true;
    api.get(`/ai/assistant/threads/${threadId}/messages/`).then((rows: any) => {
      if (!alive) return;
      const list = Array.isArray(rows) ? rows : rows.results ?? [];
      setMessages(list.filter((m: any) => m.role !== "system"));
    }).catch(notifyError);
    return () => { alive = false; };
  }, [threadId]);

  useEffect(() => { scroller.current?.scrollTo({ top: scroller.current.scrollHeight, behavior: "smooth" }); }, [messages]);

  const openThread = (id: string | null, m?: string) => {
    abort.current?.abort();
    created.current = null;
    setThreadId(id);
    if (m) setMode(m);
    setParams(id ? { thread: id } : {});
    setSidebar(false);
  };

  const send = async (text: string) => {
    const content = text.trim();
    if (!content || busy) return;
    setInput("");
    setBusy(true);
    let id = threadId;
    try {
      if (!id) {
        const thread = await api.post("/ai/assistant/threads/", { mode, language: lang });
        id = thread.id as string;
        created.current = id;
        setThreadId(id);
        setParams({ thread: id });
      }
      const replyId = crypto.randomUUID();
      setMessages((list) => [...list, { id: crypto.randomUUID(), role: "user", content },
        { id: replyId, role: "assistant", content: "", streaming: true }]);
      const update = (patch: Partial<Msg> | ((m: Msg) => Partial<Msg>)) =>
        setMessages((list) => list.map((m) => (m.id === replyId ? { ...m, ...(typeof patch === "function" ? patch(m) : patch) } : m)));
      abort.current = new AbortController();
      await stream(`/ai/assistant/threads/${id}/messages/`, { content, stream: true }, (event, data) => {
        if (event === "delta") update((m) => ({ content: m.content + (data?.text ?? "") }));
        if (event === "done") update({ content: data.content, suggestions: data.suggestions, is_fallback: data.fallback, streaming: false });
        if (event === "error") update({ content: data?.message || t("common.error"), streaming: false });
      }, abort.current.signal);
      update({ streaming: false });
      qc.invalidateQueries({ queryKey: ["threads"] });
    } catch (e: any) {
      if (e?.name !== "AbortError") notifyError(e);
      setMessages((list) => list.map((m) => (m.streaming ? { ...m, streaming: false } : m)));
    } finally {
      setBusy(false);
      abort.current = null;
      textarea.current?.focus();
    }
  };

  const submit = (e: FormEvent) => { e.preventDefault(); send(input); };
  const onKey = (e: KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); send(input); }
  };

  const currentMode = MODES.find((m) => m.value === mode) ?? MODES[0];
  const starters: string[] = suggestions?.[0]?.suggestions ?? [];
  const last = messages[messages.length - 1];

  const threadList = (
    <div className="flex h-full flex-col">
      <button className="btn-primary mb-3 w-full" onClick={() => openThread(null)}><MessageSquarePlus className="h-4 w-4" />{t("assistant.newChat")}</button>
      <div className="mb-2 px-1 text-xs font-semibold uppercase tracking-wider text-slate-500">{t("assistant.history")}</div>
      <div className="-mx-1 flex-1 space-y-1 overflow-y-auto px-1">
        {(threads?.results ?? []).map((th: any) => {
          const M = MODES.find((m) => m.value === th.mode) ?? MODES[0];
          return (
            <div key={th.id} className={cn("group flex items-center gap-2 rounded-xl px-2.5 py-2 transition", threadId === th.id ? "bg-white/[0.1]" : "hover:bg-white/[0.05]")}>
              <button className="flex min-w-0 flex-1 items-center gap-2.5 text-left" onClick={() => openThread(th.id, th.mode)}>
                <span className={cn("grid h-7 w-7 shrink-0 place-items-center rounded-lg bg-gradient-to-br text-white", M.color)}><M.icon className="h-3.5 w-3.5" /></span>
                <span className="min-w-0">
                  <span className="block truncate text-sm text-slate-200">{th.title || t(`assistant.modes.${th.mode}`)}</span>
                  <span className="block text-[11px] text-slate-500">{timeAgo(th.last_message_at || th.created_at, lang)}</span>
                </span>
              </button>
              <button className="opacity-0 transition group-hover:opacity-100" onClick={async () => {
                await api.del(`/ai/assistant/threads/${th.id}/`);
                if (threadId === th.id) openThread(null);
                qc.invalidateQueries({ queryKey: ["threads"] });
              }}><Trash2 className="h-3.5 w-3.5 text-slate-500 hover:text-rose-300" /></button>
            </div>
          );
        })}
      </div>
    </div>
  );

  return (
    <div className="grid h-[calc(100vh-130px)] min-h-[600px] gap-5 lg:grid-cols-[270px_1fr]">
      <aside className="glass hidden p-4 lg:block">{threadList}</aside>
      <AnimatePresence>
        {sidebar && (
          <motion.div className="fixed inset-0 z-50 lg:hidden" initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }}>
            <div className="absolute inset-0 bg-ink-950/70 backdrop-blur-sm" onClick={() => setSidebar(false)} />
            <motion.div initial={{ x: -300 }} animate={{ x: 0 }} exit={{ x: -300 }} className="glass-strong absolute inset-y-0 left-0 w-72 p-4">{threadList}</motion.div>
          </motion.div>
        )}
      </AnimatePresence>

      <section className="glass-strong glass-shine flex min-h-0 flex-col overflow-hidden rounded-[2rem]">
        <header className="flex items-center gap-3 border-b border-white/[0.08] px-4 py-3">
          <button className="btn-icon btn-ghost lg:hidden" onClick={() => setSidebar(true)}><PanelLeft className="h-4 w-4" /></button>
          <div className="flex flex-1 gap-1.5 overflow-x-auto">
            {MODES.map((m) => (
              <button key={m.value} disabled={!!threadId && messages.length > 0} onClick={() => setMode(m.value)}
                className={cn("flex shrink-0 items-center gap-1.5 rounded-full px-3 py-1.5 text-xs font-medium transition disabled:cursor-not-allowed",
                  mode === m.value ? `bg-gradient-to-r ${m.color} text-white shadow-glow` : "text-slate-400 hover:bg-white/[0.06] hover:text-white disabled:opacity-40")}>
                <m.icon className="h-3.5 w-3.5" />{t(`assistant.modes.${m.value}`)}
              </button>
            ))}
          </div>
        </header>

        <div ref={scroller} className="flex-1 overflow-y-auto px-4 py-6 md:px-8">
          {!messages.length ? (
            <div className="mx-auto flex h-full max-w-2xl flex-col items-center justify-center text-center">
              <motion.div initial={{ scale: 0.8, opacity: 0 }} animate={{ scale: 1, opacity: 1 }}
                className={cn("mb-6 grid h-20 w-20 place-items-center rounded-[1.75rem] bg-gradient-to-br text-white shadow-glow animate-float", currentMode.color)}>
                <currentMode.icon className="h-9 w-9" />
              </motion.div>
              <h2 className="text-2xl font-bold text-white md:text-3xl">{t("assistant.empty")}</h2>
              <p className="mt-2 text-sm text-slate-400">{t("assistant.subtitle")}</p>
              <div className="mt-8 grid w-full gap-2.5 sm:grid-cols-2">
                {starters.slice(0, 4).map((s, i) => (
                  <motion.button key={s} initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: 0.05 * i }}
                    onClick={() => send(s)} className="glass glass-hover p-4 text-left text-sm text-slate-200">
                    <Sparkles className="mb-2 h-4 w-4 text-brand-300" />{s}
                  </motion.button>
                ))}
              </div>
            </div>
          ) : (
            <div className="mx-auto max-w-3xl space-y-6">
              {messages.map((m) => (
                <motion.div key={m.id} initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} className={cn("flex gap-3", m.role === "user" && "justify-end")}>
                  {m.role === "assistant" && (
                    <span className={cn("mt-1 grid h-8 w-8 shrink-0 place-items-center rounded-xl bg-gradient-to-br text-white", currentMode.color)}><Sparkles className="h-4 w-4" /></span>
                  )}
                  <div className={cn("min-w-0", m.role === "user" ? "max-w-[80%] rounded-3xl rounded-br-md bg-gradient-to-br from-brand-500 to-brand-700 px-4 py-2.5 text-sm text-white" : "flex-1")}>
                    {m.role === "user" ? <div className="whitespace-pre-wrap">{m.content}</div> : (
                      <>
                        {m.content ? <div className="prose-chat text-[15px] leading-relaxed text-slate-100" dangerouslySetInnerHTML={{ __html: renderMarkdown(m.content) }} />
                          : <div className="flex items-center gap-2 text-sm text-slate-400"><Spinner />{t("assistant.thinking")}</div>}
                        {m.streaming && m.content && <span className="ml-0.5 inline-block h-4 w-1.5 animate-pulse rounded-sm bg-brand-300 align-middle" />}
                        {m.is_fallback && <div className="mt-2 text-[11px] text-amber-300/80">⚡ {t("assistant.offline")}</div>}
                      </>
                    )}
                  </div>
                </motion.div>
              ))}
              {last?.role === "assistant" && !busy && !!last.suggestions?.length && (
                <div className="flex flex-wrap gap-2 pl-11">
                  {last.suggestions.map((s) => <button key={s} onClick={() => send(s)} className="chip py-1.5 transition hover:bg-white/10">{s}</button>)}
                </div>
              )}
            </div>
          )}
        </div>

        <form onSubmit={submit} className="border-t border-white/[0.08] p-3 md:p-4">
          <div className="mx-auto flex max-w-3xl items-end gap-2 rounded-3xl border border-white/10 bg-white/[0.05] p-2 focus-within:border-brand-400/50">
            <textarea ref={textarea} rows={1} value={input} onChange={(e) => setInput(e.target.value)} onKeyDown={onKey}
              placeholder={t("assistant.placeholder")} className="max-h-40 min-h-[40px] flex-1 resize-none bg-transparent px-3 py-2 text-sm text-white outline-none placeholder:text-slate-500"
              style={{ height: Math.min(160, 40 + Math.max(0, input.split("\n").length - 1) * 20) }} />
            {busy ? (
              <button type="button" className="btn-glass btn-icon h-10 w-10" onClick={() => abort.current?.abort()}><Square className="h-4 w-4" /></button>
            ) : (
              <button className="btn-primary btn-icon h-10 w-10" disabled={!input.trim()}><Send className="h-4 w-4" /></button>
            )}
          </div>
        </form>
      </section>
    </div>
  );
}
