import { useQuery, useQueryClient } from "@tanstack/react-query";
import { AnimatePresence, motion } from "framer-motion";
import {
  BookOpen, BotMessageSquare, Check, CircleCheck, CirclePause, CircleX, CreditCard, ExternalLink, Eye, EyeOff, FlaskConical,
  Hammer, HelpCircle, Hourglass, KeyRound, Lock, MessageSquarePlus, Pencil, Rocket, Send, ShieldCheck, Sparkles, Trash2,
  WifiOff, Workflow,
} from "lucide-react";
import { type FormEvent, type KeyboardEvent, useEffect, useRef, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { Badge, confirmAction, Spinner } from "@/components/ui";
import { api } from "@/lib/api";
import { notifyError } from "@/lib/hooks";
import { useLang, useT } from "@/lib/i18n";
import { cn, renderMarkdown, timeAgo } from "@/lib/utils";
import { botGradient } from "../bots/BotsList";

const CARD_ICONS: Record<string, any> = {
  build: Hammer, update_spec: Pencil, add_faq: HelpCircle, add_knowledge: BookOpen, publish: Rocket, telegram: Send, payments: CreditCard,
};
const CARD_STYLE: Record<string, { icon: any; ring: string; text: string }> = {
  done: { icon: CircleCheck, ring: "border-emerald-400/30 bg-emerald-400/[0.07]", text: "text-emerald-300" },
  error: { icon: CircleX, ring: "border-rose-400/30 bg-rose-500/[0.07]", text: "text-rose-300" },
  pending: { icon: Hourglass, ring: "border-amber-400/30 bg-amber-400/[0.07]", text: "text-amber-200" },
  skipped: { icon: CirclePause, ring: "border-white/15 bg-white/[0.04]", text: "text-slate-300" },
};
const STEPS = ["understand", "build", "knowledge", "telegram", "publish"];
const WORKING = ["agent.working1", "agent.working2", "agent.working3", "agent.working4", "agent.working5"];

function Orb({ size = 36 }: { size?: number }) {
  return (
    <span className="relative grid shrink-0 place-items-center rounded-2xl bg-gradient-to-br from-brand-400 via-fuchsia-500 to-aqua-400 text-white shadow-glow"
      style={{ width: size, height: size }}>
      <BotMessageSquare style={{ width: size * 0.5, height: size * 0.5 }} />
    </span>
  );
}

function ActionCard({ card, botId }: { card: any; botId?: string }) {
  const t = useT();
  const style = CARD_STYLE[card.status] ?? CARD_STYLE.skipped;
  const Icon = CARD_ICONS[card.type] ?? Sparkles;
  const Status = style.icon;
  return (
    <motion.div initial={{ opacity: 0, x: -8 }} animate={{ opacity: 1, x: 0 }} className={cn("rounded-2xl border p-3", style.ring)}>
      <div className="flex items-start gap-3">
        <span className="grid h-8 w-8 shrink-0 place-items-center rounded-xl bg-white/[0.08] text-slate-100"><Icon className="h-4 w-4" /></span>
        <div className="min-w-0 flex-1">
          <div className="flex items-center gap-2">
            <span className="text-sm font-semibold text-white">{card.title}</span>
            <Status className={cn("h-4 w-4 shrink-0", style.text)} />
          </div>
          {card.detail && <div className="mt-0.5 text-xs leading-relaxed text-slate-400">{card.detail}</div>}
          {!!card.data?.menu?.length && (
            <div className="mt-2 flex flex-wrap gap-1.5">
              {card.data.menu.map((label: string) => <span key={label} className="chip py-0.5 text-[11px]">{label}</span>)}
            </div>
          )}
          <div className="mt-2 flex flex-wrap gap-2 empty:hidden">
            {card.data?.link && (
              <a href={card.data.link} target="_blank" rel="noreferrer" className="btn-primary btn-sm"><ExternalLink className="h-3.5 w-3.5" />{t("agent.openTelegram")}</a>
            )}
            {card.type === "build" && card.status === "done" && botId && (
              <>
                <Link to={`/bots/${botId}/builder`} className="btn-glass btn-sm"><Workflow className="h-3.5 w-3.5" />{t("agent.openBuilder")}</Link>
                <Link to={`/bots/${botId}/playground`} className="btn-glass btn-sm"><FlaskConical className="h-3.5 w-3.5" />{t("agent.test")}</Link>
              </>
            )}
          </div>
        </div>
      </div>
    </motion.div>
  );
}

function SecretPanel({ ask, busy, onSubmit, onLater }: {
  ask: any; busy: boolean; onSubmit: (value: string) => void; onLater: () => void;
}) {
  const t = useT();
  const [value, setValue] = useState("");
  const [visible, setVisible] = useState(false);
  const telegram = ask.field === "telegram_token";
  const steps = telegram ? ["agent.bf1", "agent.bf2", "agent.bf3", "agent.bf4"] : ["agent.pay1", "agent.pay2", "agent.pay3"];
  const submit = (e: FormEvent) => {
    e.preventDefault();
    if (value.trim()) onSubmit(value.trim());
    setValue("");
  };
  return (
    <motion.div initial={{ opacity: 0, y: 12 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, y: 12 }}
      className="mx-auto mb-3 w-full max-w-3xl overflow-hidden rounded-3xl border border-sky-400/25 bg-gradient-to-br from-sky-500/[0.12] via-brand-500/[0.08] to-transparent p-4">
      <div className="mb-3 flex items-center gap-2.5">
        <span className="grid h-9 w-9 place-items-center rounded-xl bg-gradient-to-br from-sky-400 to-blue-600 text-white"><KeyRound className="h-4 w-4" /></span>
        <div className="min-w-0 flex-1">
          <div className="text-sm font-semibold text-white">{telegram ? t("agent.secretTitle") : t("agent.secretPaymentTitle")}</div>
          {ask.label && <div className="truncate text-xs text-slate-400">{ask.label}</div>}
        </div>
        <button type="button" className="btn-ghost btn-sm" onClick={onLater}>{t("agent.later")}</button>
      </div>
      <ol className="mb-3 grid gap-1.5 sm:grid-cols-2">
        {steps.map((key, i) => (
          <li key={key} className="flex items-center gap-2 text-xs text-sky-100">
            <span className="grid h-5 w-5 shrink-0 place-items-center rounded-full bg-sky-400/20 text-[10px] font-bold">{i + 1}</span>
            {i === 0 && telegram ? <a href="https://t.me/BotFather" target="_blank" rel="noreferrer" className="underline decoration-dotted">{t(key)}</a> : t(key)}
          </li>
        ))}
      </ol>
      <form onSubmit={submit} className="flex gap-2">
        <div className="relative flex-1">
          <Lock className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-500" />
          <input className="input pl-9 pr-10 font-mono text-sm" type={visible ? "text" : "password"} autoComplete="off" spellCheck={false}
            placeholder={telegram ? "123456789:AA…" : "284685063:TEST:…"} value={value} onChange={(e) => setValue(e.target.value)} />
          <button type="button" className="absolute right-2.5 top-1/2 -translate-y-1/2 text-slate-400 hover:text-white" onClick={() => setVisible((v) => !v)}>
            {visible ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
          </button>
        </div>
        <button className="btn-primary shrink-0" disabled={busy || value.trim().length < 10}>{busy ? <Spinner /> : <ShieldCheck className="h-4 w-4" />}{t("agent.connect")}</button>
      </form>
      <p className="mt-2 flex items-center gap-1.5 text-[11px] text-slate-400"><ShieldCheck className="h-3.5 w-3.5 text-emerald-300" />{t("agent.secretNote")}</p>
    </motion.div>
  );
}

function Working() {
  const t = useT();
  const [step, setStep] = useState(0);
  useEffect(() => {
    const timer = setInterval(() => setStep((s) => (s + 1) % WORKING.length), 1800);
    return () => clearInterval(timer);
  }, []);
  return (
    <motion.div initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} className="flex gap-3">
      <Orb />
      <div className="glass flex items-center gap-3 rounded-2xl rounded-tl-md px-4 py-3">
        <span className="relative flex h-2.5 w-2.5">
          <span className="absolute inline-flex h-full w-full animate-ping rounded-full bg-brand-400 opacity-75" />
          <span className="relative inline-flex h-2.5 w-2.5 rounded-full bg-brand-300" />
        </span>
        <AnimatePresence mode="wait">
          <motion.span key={step} initial={{ opacity: 0, y: 6 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, y: -6 }} className="text-sm text-slate-200">
            {t(WORKING[step])}
          </motion.span>
        </AnimatePresence>
      </div>
    </motion.div>
  );
}

function SidePanel({ session, sessions, onOpen, onDelete }: {
  session: any; sessions: any[]; onOpen: (id: string) => void; onDelete: (id: string) => void;
}) {
  const t = useT();
  const lang = useLang();
  const bot = session?.bot;
  const progress: any[] = session?.progress ?? [];
  const current = progress.findIndex((s) => !s.done);
  return (
    <div className="space-y-4">
      <div className="glass p-5">
        <div className="mb-4 flex items-center justify-between">
          <h3 className="font-sans text-base font-semibold text-white">{t("agent.progress")}</h3>
          <span className="text-xs text-slate-400">{progress.filter((s) => s.done).length}/{STEPS.length}</span>
        </div>
        <ol className="relative space-y-3.5">
          {STEPS.map((code, i) => {
            const done = progress[i]?.done;
            const active = i === current;
            return (
              <li key={code} className="relative flex items-center gap-3">
                {i < STEPS.length - 1 && <span className={cn("absolute left-[13px] top-7 h-[calc(100%-4px)] w-px", done ? "bg-emerald-400/50" : "bg-white/10")} />}
                <span className={cn("relative grid h-7 w-7 shrink-0 place-items-center rounded-full border text-[11px] font-bold",
                  done ? "border-emerald-400/60 bg-emerald-400/20 text-emerald-200"
                    : active ? "border-brand-400/70 bg-brand-500/25 text-white shadow-glow" : "border-white/15 text-slate-500")}>
                  {done ? <Check className="h-3.5 w-3.5" /> : i + 1}
                  {active && <span className="absolute inset-0 animate-pulse-ring rounded-full bg-brand-400/40" />}
                </span>
                <span className={cn("text-sm", done ? "text-slate-300" : active ? "font-semibold text-white" : "text-slate-500")}>{t(`agent.steps.${code}`)}</span>
              </li>
            );
          })}
        </ol>
      </div>

      <div className="glass glass-shine p-5">
        <h3 className="mb-4 font-sans text-base font-semibold text-white">{t("agent.bot")}</h3>
        {!bot ? (
          <div className="flex flex-col items-center py-4 text-center">
            <div className="mb-3 grid h-14 w-14 place-items-center rounded-2xl border border-dashed border-white/20 text-slate-500 animate-float"><BotMessageSquare className="h-6 w-6" /></div>
            <p className="text-sm text-slate-400">{t("agent.noBot")}</p>
          </div>
        ) : (
          <div>
            <div className="flex items-center gap-3">
              <span className={cn("grid h-12 w-12 shrink-0 place-items-center rounded-2xl bg-gradient-to-br text-white", botGradient(bot.id))}><BotMessageSquare className="h-6 w-6" /></span>
              <div className="min-w-0">
                <div className="truncate font-semibold text-white">{bot.name}</div>
                <div className="mt-0.5 flex flex-wrap items-center gap-1.5">
                  {bot.is_live ? <Badge tone="green">● {t("agent.live")}</Badge> : <Badge>{t("agent.draft")}</Badge>}
                  <span className="text-xs text-slate-500">{t("agent.blocks", { n: bot.blocks })}</span>
                </div>
              </div>
            </div>
            {bot.telegram_username && (
              <a href={bot.telegram_link} target="_blank" rel="noreferrer"
                className="mt-4 flex items-center gap-2 rounded-2xl border border-sky-400/25 bg-sky-400/[0.08] px-3 py-2.5 text-sm text-sky-100 transition hover:bg-sky-400/15">
                <Send className="h-4 w-4" />@{bot.telegram_username}<ExternalLink className="ml-auto h-3.5 w-3.5 opacity-70" />
              </a>
            )}
            {!!session?.design?.menu?.length && (
              <div className="mt-4">
                <div className="mb-2 text-[11px] font-semibold uppercase tracking-wider text-slate-500">{t("agent.menu")}</div>
                <div className="space-y-1.5">
                  {session.design.menu.map((item: any, i: number) => (
                    <div key={i} className="flex items-center justify-between gap-2 rounded-xl bg-white/[0.04] px-3 py-2 text-sm">
                      <span className="truncate text-slate-200">{item.label}</span>
                      <span className="shrink-0 font-mono text-[10px] uppercase text-slate-500">{item.type}</span>
                    </div>
                  ))}
                </div>
              </div>
            )}
            <div className="mt-4 grid grid-cols-2 gap-2">
              <Link to={`/bots/${bot.id}/builder`} className="btn-glass btn-sm"><Workflow className="h-3.5 w-3.5" />{t("agent.openBuilder")}</Link>
              <Link to={`/bots/${bot.id}/playground`} className="btn-glass btn-sm"><FlaskConical className="h-3.5 w-3.5" />{t("agent.test")}</Link>
            </div>
          </div>
        )}
      </div>

      <div className="glass p-4">
        <div className="mb-2 px-1 text-[11px] font-semibold uppercase tracking-wider text-slate-500">{t("agent.history")}</div>
        <div className="max-h-64 space-y-1 overflow-y-auto">
          {sessions.map((s) => (
            <div key={s.id} className={cn("group flex items-center gap-2 rounded-xl px-2.5 py-2 transition", s.id === session?.id ? "bg-white/[0.09]" : "hover:bg-white/[0.05]")}>
              <button className="min-w-0 flex-1 text-left" onClick={() => onOpen(s.id)}>
                <div className="truncate text-sm text-slate-200">{s.bot_name || s.title || t("agent.newChat")}</div>
                <div className="text-[11px] text-slate-500">{timeAgo(s.updated_at, lang)}</div>
              </button>
              <button className="opacity-0 transition group-hover:opacity-100" onClick={() => onDelete(s.id)}><Trash2 className="h-3.5 w-3.5 text-slate-500 hover:text-rose-300" /></button>
            </div>
          ))}
          {!sessions.length && <p className="px-1 text-sm text-slate-500">{t("common.empty")}</p>}
        </div>
      </div>
    </div>
  );
}

export default function Agent() {
  const t = useT();
  const qc = useQueryClient();
  const [params, setParams] = useSearchParams();
  const sessionId = params.get("session");
  const botParam = params.get("bot");
  const [session, setSession] = useState<any>(null);
  const [input, setInput] = useState("");
  const [busy, setBusy] = useState(false);
  const [echo, setEcho] = useState<string | null>(null);
  const [dismissed, setDismissed] = useState<string | null>(null);
  const creating = useRef(false);
  const scroller = useRef<HTMLDivElement>(null);
  const textarea = useRef<HTMLTextAreaElement>(null);
  const { data: sessionsPage } = useQuery({ queryKey: ["agent-sessions"], queryFn: () => api.get("/ai/agent/sessions/", { page_size: 30 }) });
  const sessions: any[] = sessionsPage?.results ?? [];

  useEffect(() => {
    if (sessionId) {
      if (session?.id === sessionId) return;
      api.get(`/ai/agent/sessions/${sessionId}/`).then(setSession).catch((e) => {
        notifyError(e);
        setParams({}, { replace: true });
      });
      return;
    }
    if (creating.current) return;
    creating.current = true;
    setSession(null);
    api.post("/ai/agent/sessions/", botParam ? { bot_id: botParam } : {})
      .then((created) => {
        setSession(created);
        setParams({ session: created.id }, { replace: true });
        qc.invalidateQueries({ queryKey: ["agent-sessions"] });
      })
      .catch(notifyError)
      .finally(() => { creating.current = false; });
  }, [sessionId]); // eslint-disable-line react-hooks/exhaustive-deps

  const messages: any[] = session?.messages ?? [];
  const last = messages[messages.length - 1];
  useEffect(() => {
    scroller.current?.scrollTo({ top: scroller.current.scrollHeight, behavior: "smooth" });
  }, [messages.length, busy]);

  const send = async (body: Record<string, any>, shown: string) => {
    if (!session || busy) return;
    setBusy(true);
    setEcho(shown);
    try {
      const next = await api.post(`/ai/agent/sessions/${session.id}/messages/`, body);
      setSession(next);
      qc.invalidateQueries({ queryKey: ["agent-sessions"] });
      qc.invalidateQueries({ queryKey: ["bots"] });
      if (next.bot) qc.invalidateQueries({ queryKey: ["bot", next.bot.id] });
    } catch (e) {
      notifyError(e);
      if (body.content) setInput(body.content);
    } finally {
      setBusy(false);
      setEcho(null);
      textarea.current?.focus();
    }
  };

  const sendText = (text: string) => {
    const content = text.trim();
    if (!content) return;
    setInput("");
    send({ content }, content);
  };

  const submit = (e: FormEvent) => { e.preventDefault(); sendText(input); };
  const onKey = (e: KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); sendText(input); }
  };

  const ask = session?.ask && last?.id !== dismissed ? session.ask : null;

  return (
    <div className="grid gap-5 xl:grid-cols-[minmax(0,1fr)_340px]">
      <section className="glass-strong glass-shine flex h-[calc(100vh-130px)] min-h-[620px] flex-col overflow-hidden rounded-[2rem]">
        <header className="flex items-center gap-3 border-b border-white/[0.08] px-5 py-4">
          <Orb size={42} />
          <div className="min-w-0 flex-1">
            <div className="flex items-center gap-2">
              <h1 className="truncate font-sans text-lg font-bold text-white">{t("agent.title")}</h1>
              <span className="rounded-full bg-gradient-to-r from-brand-500 to-aqua-500 px-2 py-0.5 text-[10px] font-bold uppercase tracking-wider text-white">AI</span>
            </div>
            <p className="truncate text-xs text-slate-400">{t("agent.subtitle")}</p>
          </div>
          {session && !session.ai_available && (
            <span className="hidden items-center gap-1.5 rounded-full border border-amber-400/30 bg-amber-400/10 px-3 py-1 text-[11px] text-amber-200 md:flex" title={t("agent.aiOff")}>
              <WifiOff className="h-3.5 w-3.5" />{t("agent.wizard")}
            </span>
          )}
          <button className="btn-glass btn-sm" onClick={() => { setSession(null); setParams({}); }}><MessageSquarePlus className="h-4 w-4" /><span className="hidden sm:inline">{t("agent.newChat")}</span></button>
        </header>

        {/* compact progress for small screens */}
        <div className="flex items-center gap-1.5 border-b border-white/[0.06] px-5 py-2 xl:hidden">
          {(session?.progress ?? STEPS.map(() => ({ done: false }))).map((s: any, i: number) => (
            <span key={i} className={cn("h-1.5 flex-1 rounded-full", s.done ? "bg-gradient-to-r from-emerald-400 to-aqua-400" : "bg-white/10")} />
          ))}
        </div>

        <div ref={scroller} className="flex-1 overflow-y-auto px-4 py-6 md:px-8">
          {!session ? (
            <div className="flex h-full items-center justify-center"><Spinner className="h-6 w-6" /></div>
          ) : (
            <div className="mx-auto max-w-3xl space-y-6">
              {messages.map((m) => (
                <motion.div key={m.id} data-msg={m.role} initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }}
                  className={cn("flex gap-3", m.role === "user" && "justify-end")}>
                  {m.role === "assistant" && <Orb />}
                  {m.role === "user" ? (
                    <div className="max-w-[80%] whitespace-pre-wrap rounded-3xl rounded-br-md bg-gradient-to-br from-brand-500 to-brand-700 px-4 py-2.5 text-sm text-white shadow-glow">{m.content}</div>
                  ) : (
                    <div className="min-w-0 flex-1 space-y-3">
                      <div className="glass rounded-3xl rounded-tl-md px-4 py-3">
                        <div className="prose-chat text-[15px] leading-relaxed text-slate-100" dangerouslySetInnerHTML={{ __html: renderMarkdown(m.content) }} />
                        {m.source === "offline" && <div className="mt-2 flex items-center gap-1 text-[11px] text-amber-300/80"><WifiOff className="h-3 w-3" />{t("agent.offline")}</div>}
                      </div>
                      {!!m.actions?.length && (
                        <div className="grid gap-2">{m.actions.map((card: any, i: number) => <ActionCard key={i} card={card} botId={session.bot?.id ?? card.data?.bot_id} />)}</div>
                      )}
                    </div>
                  )}
                </motion.div>
              ))}
              {echo && (
                <div className="flex justify-end">
                  <div className="max-w-[80%] whitespace-pre-wrap rounded-3xl rounded-br-md bg-gradient-to-br from-brand-500 to-brand-700 px-4 py-2.5 text-sm text-white opacity-80">{echo}</div>
                </div>
              )}
              {busy && <Working />}
              {!busy && last?.role === "assistant" && !!last.quick_replies?.length && (
                <div className="flex flex-wrap gap-2 pl-12">
                  {last.quick_replies.map((q: string) => (
                    <button key={q} onClick={() => sendText(q)}
                      className="rounded-full border border-brand-400/35 bg-brand-500/10 px-3.5 py-1.5 text-xs font-medium text-brand-100 transition hover:-translate-y-0.5 hover:bg-brand-500/25">
                      {q}
                    </button>
                  ))}
                </div>
              )}
            </div>
          )}
        </div>

        <div className="border-t border-white/[0.08] p-3 md:p-4">
          <AnimatePresence>
            {ask && !busy && (
              <SecretPanel key={last?.id} ask={ask} busy={busy} onLater={() => setDismissed(last?.id ?? null)}
                onSubmit={(value) => send({ secret: { field: ask.field, value } }, "🔒 ••••••••")} />
            )}
          </AnimatePresence>
          <form onSubmit={submit} className="mx-auto flex max-w-3xl items-end gap-2 rounded-3xl border border-white/10 bg-white/[0.05] p-2 transition focus-within:border-brand-400/50 focus-within:shadow-glow">
            <textarea ref={textarea} rows={1} value={input} onChange={(e) => setInput(e.target.value)} onKeyDown={onKey} disabled={!session}
              placeholder={t("agent.placeholder")}
              className="max-h-40 min-h-[42px] flex-1 resize-none bg-transparent px-3 py-2.5 text-sm text-white outline-none placeholder:text-slate-500"
              style={{ height: Math.min(160, 42 + Math.max(0, input.split("\n").length - 1) * 20) }} />
            <button className="btn-primary btn-icon h-11 w-11 shrink-0" disabled={!session || busy || !input.trim()}>{busy ? <Spinner /> : <Send className="h-4 w-4" />}</button>
          </form>
        </div>
      </section>

      <aside className="hidden xl:block">
        <SidePanel session={session} sessions={sessions} onOpen={(id) => setParams({ session: id })}
          onDelete={async (id) => {
            if (!(await confirmAction(t("common.confirmDelete")))) return;
            await api.del(`/ai/agent/sessions/${id}/`).catch(notifyError);
            qc.invalidateQueries({ queryKey: ["agent-sessions"] });
            if (id === session?.id) { setSession(null); setParams({}); }
          }} />
      </aside>
    </div>
  );
}
