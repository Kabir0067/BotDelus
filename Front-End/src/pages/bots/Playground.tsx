import { AnimatePresence, motion } from "framer-motion";
import { Bot, Camera, FileText, MapPin, Mic, Phone, RotateCcw, Send, Sparkles, Tag } from "lucide-react";
import { type FormEvent, useEffect, useRef, useState } from "react";
import { useParams } from "react-router-dom";
import { Card, Segmented, Spinner } from "@/components/ui";
import { api } from "@/lib/api";
import { notifyError } from "@/lib/hooks";
import { useT } from "@/lib/i18n";
import { cn, renderMarkdown } from "@/lib/utils";

interface ChatItem {
  id: string;
  me: boolean;
  text: string;
  buttons?: { id: string; label: string }[];
  links?: { label: string; url: string }[];
  image_url?: string;
  ai?: boolean;
  invoice?: any;
}

export default function Playground() {
  const t = useT();
  const { botId } = useParams();
  const [items, setItems] = useState<ChatItem[]>([]);
  const [state, setState] = useState<any>(null);
  const [trace, setTrace] = useState<any[]>([]);
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const [source, setSource] = useState<"draft" | "published">("draft");
  const scroller = useRef<HTMLDivElement>(null);

  useEffect(() => { scroller.current?.scrollTo({ top: scroller.current.scrollHeight, behavior: "smooth" }); }, [items, busy]);

  const send = async (payload: Record<string, any>, echo?: string) => {
    if (echo) setItems((list) => [...list, { id: crypto.randomUUID(), me: true, text: echo }]);
    setBusy(true);
    try {
      const res = await api.post(`/bots/${botId}/playground/`, { source, ...payload });
      setItems((list) => [...(payload.reset ? [] : list), ...res.messages.map((m: any) => ({ ...m, id: crypto.randomUUID(), me: false }))]);
      setState(res.state);
      setTrace(res.trace);
    } catch (e) {
      notifyError(e);
    } finally {
      setBusy(false);
    }
  };

  useEffect(() => { send({ reset: true }); }, [source]); // eslint-disable-line react-hooks/exhaustive-deps

  const submit = (e: FormEvent) => {
    e.preventDefault();
    if (!text.trim()) return;
    send({ text }, text);
    setText("");
  };

  const simulate = [
    { type: "photo", icon: Camera, label: "playground.photo" },
    { type: "document", icon: FileText, label: "playground.document" },
    { type: "voice", icon: Mic, label: "playground.voice" },
    { type: "location", icon: MapPin, label: "playground.location" },
    { type: "contact", icon: Phone, label: "playground.contact" },
  ];

  return (
    <div className="grid gap-6 xl:grid-cols-[minmax(0,560px)_1fr]">
      <div className="glass-strong glass-shine flex h-[calc(100vh-250px)] min-h-[560px] flex-col overflow-hidden rounded-[2rem]">
        <div className="flex items-center gap-3 border-b border-white/[0.08] px-5 py-4">
          <div className="grid h-10 w-10 place-items-center rounded-full bg-gradient-to-br from-brand-500 to-aqua-500"><Bot className="h-5 w-5 text-white" /></div>
          <div>
            <div className="font-semibold text-white">{t("playground.title")}</div>
            <div className="text-xs text-slate-400">{state?.waiting ? `● ${t("playground.waiting")}` : t("playground.hint")}</div>
          </div>
          <div className="ml-auto flex items-center gap-2">
            <Segmented value={source} onChange={setSource} options={[{ value: "draft", label: t("playground.draft") }, { value: "published", label: t("playground.published") }]} />
            <button className="btn-icon btn-glass" title={t("playground.reset")} onClick={() => send({ reset: true })}><RotateCcw className="h-4 w-4" /></button>
          </div>
        </div>
        <div ref={scroller} className="flex-1 space-y-3 overflow-y-auto px-4 py-5">
          <AnimatePresence initial={false}>
            {items.map((m) => (
              <motion.div key={m.id} initial={{ opacity: 0, y: 10, scale: 0.97 }} animate={{ opacity: 1, y: 0, scale: 1 }}
                className={cn("flex flex-col", m.me ? "items-end" : "items-start")}>
                {(m.text || m.image_url || m.invoice) && (
                  <div className={cn("max-w-[85%] rounded-3xl px-4 py-2.5 text-sm leading-relaxed",
                    m.me ? "rounded-br-md bg-gradient-to-br from-brand-500 to-brand-700 text-white" : "rounded-bl-md bg-white/[0.08] text-slate-100")}>
                    {m.image_url && <img src={m.image_url} alt="" className="mb-2 max-h-56 rounded-2xl object-cover" />}
                    {m.invoice && <div className="mb-1 font-semibold">🧾 {m.invoice.title} — {m.invoice.prices?.[0]?.amount} {m.invoice.currency}</div>}
                    {m.me ? m.text : <div className="prose-chat" dangerouslySetInnerHTML={{ __html: renderMarkdown(m.text) }} />}
                    {m.ai && <div className="mt-1 flex items-center gap-1 text-[10px] uppercase tracking-wider text-brand-300"><Sparkles className="h-3 w-3" />AI</div>}
                  </div>
                )}
                {!!m.buttons?.length && (
                  <div className="mt-2 flex max-w-[90%] flex-wrap gap-2">
                    {m.buttons.map((b) => (
                      <button key={b.id} disabled={busy} onClick={() => send({ button: b.id }, b.label)}
                        className="rounded-full border border-brand-400/40 bg-brand-500/10 px-3.5 py-1.5 text-xs font-medium text-brand-100 transition hover:bg-brand-500/25">
                        {b.label}
                      </button>
                    ))}
                  </div>
                )}
                {!!m.links?.length && (
                  <div className="mt-2 flex flex-wrap gap-2">
                    {m.links.map((l) => <a key={l.url} href={l.url} target="_blank" rel="noreferrer" className="chip text-aqua-300">🔗 {l.label}</a>)}
                  </div>
                )}
              </motion.div>
            ))}
            {busy && (
              <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }} className="flex w-16 gap-1 rounded-full bg-white/[0.08] px-4 py-3">
                {[0, 1, 2].map((d) => <span key={d} className="h-1.5 w-1.5 animate-bounce rounded-full bg-slate-300" style={{ animationDelay: `${d * 120}ms` }} />)}
              </motion.div>
            )}
          </AnimatePresence>
        </div>
        <div className="border-t border-white/[0.08] p-3">
          <div className="mb-2 flex flex-wrap gap-1.5">
            <span className="self-center pr-1 text-[11px] text-slate-500">{t("playground.simulate")}:</span>
            {simulate.map(({ type, icon: Icon, label }) => (
              <button key={type} className="chip py-1 transition hover:bg-white/10" disabled={busy}
                onClick={() => send({ attachment_type: type, text: type === "voice" ? text : "" }, `📎 ${t(label)}`)}>
                <Icon className="h-3 w-3" />{t(label)}
              </button>
            ))}
          </div>
          <form onSubmit={submit} className="flex gap-2">
            <input className="input" value={text} onChange={(e) => setText(e.target.value)} placeholder={t("playground.placeholder")} />
            <button className="btn-primary px-4" disabled={busy || !text.trim()}>{busy ? <Spinner /> : <Send className="h-4 w-4" />}</button>
          </form>
        </div>
      </div>

      <div className="space-y-6">
        <Card>
          <h3 className="mb-3 font-sans text-base font-semibold text-white">{t("playground.variables")}</h3>
          {state && Object.keys(state.variables ?? {}).length ? (
            <div className="space-y-1.5">
              {Object.entries(state.variables).map(([k, v]) => (
                <div key={k} className="flex justify-between gap-4 rounded-xl bg-white/[0.04] px-3 py-2 text-sm">
                  <span className="font-mono text-brand-200">{k}</span>
                  <span className="truncate text-slate-300">{typeof v === "object" ? JSON.stringify(v) : String(v)}</span>
                </div>
              ))}
            </div>
          ) : <p className="text-sm text-slate-500">{t("common.empty")}</p>}
          {!!state?.tags?.length && (
            <div className="mt-4 flex flex-wrap gap-1.5">{state.tags.map((tag: string) => <span key={tag} className="chip"><Tag className="h-3 w-3" />{tag}</span>)}</div>
          )}
        </Card>
        <Card>
          <h3 className="mb-3 font-sans text-base font-semibold text-white">{t("playground.trace")}</h3>
          <ol className="relative space-y-3 border-l border-white/10 pl-5">
            {trace.map((step, i) => (
              <li key={i} className="relative">
                <span className="absolute -left-[26px] top-1 h-3 w-3 rounded-full border-2 border-ink-900 bg-gradient-to-br from-brand-400 to-aqua-400" />
                <div className="text-sm text-white"><span className="font-mono text-xs text-brand-300">{step.type}</span> · <span className="font-mono text-xs text-slate-500">{step.node_id}</span></div>
                {step.info && <div className="text-xs text-slate-400">{step.info}</div>}
              </li>
            ))}
            {!trace.length && <li className="text-sm text-slate-500">{t("common.empty")}</li>}
          </ol>
        </Card>
      </div>
    </div>
  );
}
