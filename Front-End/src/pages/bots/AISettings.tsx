import { useQuery } from "@tanstack/react-query";
import { Brain, KeyRound, Send, Sparkles, Wand2 } from "lucide-react";
import { type FormEvent, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { toast } from "sonner";
import { Badge, Card, Field, Spinner, Switch } from "@/components/ui";
import { api } from "@/lib/api";
import { notifyError } from "@/lib/hooks";
import { useLang, useT } from "@/lib/i18n";
import { cn, renderMarkdown } from "@/lib/utils";
import { useBotContext } from "./BotLayout";

const KEYS = ["ai_enabled", "ai_mode", "ai_credential", "ai_model", "system_prompt", "ai_temperature", "ai_max_tokens",
  "ai_fallback_enabled", "ai_use_knowledge", "voice_transcription"] as const;

const pickForm = (bot: any) => Object.fromEntries(KEYS.map((k) => [k, bot[k]]));

function AITester({ botId }: { botId: string }) {
  const t = useT();
  const [message, setMessage] = useState("");
  const [log, setLog] = useState<{ q: string; a: string; source: string }[]>([]);
  const [busy, setBusy] = useState(false);
  const ask = async (e: FormEvent) => {
    e.preventDefault();
    const q = message.trim();
    if (!q) return;
    setBusy(true);
    setMessage("");
    try {
      const res = await api.post(`/bots/${botId}/ai/test/`, { message: q });
      setLog((l) => [...l, { q, a: res.reply, source: res.source }]);
    } catch (error) {
      notifyError(error);
    } finally {
      setBusy(false);
    }
  };
  return (
    <Card className="flex h-full flex-col">
      <h3 className="mb-4 flex items-center gap-2 font-sans text-base font-semibold text-white"><Sparkles className="h-4 w-4 text-brand-300" />{t("ai.test")}</h3>
      <div className="mb-4 max-h-[420px] min-h-[180px] flex-1 space-y-3 overflow-y-auto">
        {!log.length && <p className="text-sm text-slate-500">{t("ai.testPlaceholder")}</p>}
        {log.map((item, i) => (
          <div key={i} className="space-y-2">
            <div className="ml-auto w-fit max-w-[85%] rounded-3xl rounded-br-md bg-gradient-to-br from-brand-500 to-brand-700 px-4 py-2 text-sm text-white">{item.q}</div>
            <div className="w-fit max-w-[90%] rounded-3xl rounded-bl-md bg-white/[0.08] px-4 py-2.5 text-sm text-slate-100">
              <div className="prose-chat" dangerouslySetInnerHTML={{ __html: renderMarkdown(item.a) }} />
              <div className="mt-1 text-[10px] uppercase tracking-wider text-brand-300">{item.source}</div>
            </div>
          </div>
        ))}
        {busy && <div className="flex w-16 gap-1 rounded-full bg-white/[0.08] px-4 py-3">{[0, 1, 2].map((d) => <span key={d} className="h-1.5 w-1.5 animate-bounce rounded-full bg-slate-300" style={{ animationDelay: `${d * 120}ms` }} />)}</div>}
      </div>
      <form onSubmit={ask} className="flex gap-2">
        <input className="input" value={message} onChange={(e) => setMessage(e.target.value)} placeholder={t("ai.testPlaceholder")} />
        <button className="btn-primary px-4" disabled={busy || !message.trim()}><Send className="h-4 w-4" /></button>
      </form>
    </Card>
  );
}

export default function AISettings() {
  const t = useT();
  const lang = useLang();
  const { bot, refetch } = useBotContext();
  const [form, setForm] = useState<Record<string, any>>(() => pickForm(bot));
  const [busy, setBusy] = useState(false);
  const [writing, setWriting] = useState(false);
  useEffect(() => setForm(pickForm(bot)), [bot]);
  const { data: credData } = useQuery({ queryKey: ["ai-credentials"], queryFn: () => api.get("/ai/credentials/") });
  const credentials: any[] = Array.isArray(credData) ? credData : credData?.results ?? [];
  const set = (k: string, v: any) => setForm((f) => ({ ...f, [k]: v }));
  const dirty = KEYS.some((k) => (form[k] ?? "") !== (bot[k] ?? ""));

  const save = async () => {
    setBusy(true);
    try {
      await api.patch(`/bots/${bot.id}/`, { ...form, ai_credential: form.ai_mode === "credential" ? form.ai_credential || null : null });
      toast.success(t("common.saved"));
      refetch();
    } catch (e) {
      notifyError(e);
    } finally {
      setBusy(false);
    }
  };

  const writePrompt = async () => {
    setWriting(true);
    try {
      const business = [bot.name, bot.description, form.system_prompt].filter(Boolean).join(". ");
      const langForPrompt = bot.language === "en" || bot.language === "ru" || bot.language === "tg" ? bot.language : lang;
      set("system_prompt", (await api.post("/ai/tools/system-prompt/", { business, language: langForPrompt })).prompt);
    } catch (e) {
      notifyError(e);
    } finally {
      setWriting(false);
    }
  };

  const temp = Number(form.ai_temperature ?? 0.5);

  return (
    <div className="grid gap-6 xl:grid-cols-[1fr_420px]">
      <div className="space-y-6">
        <Card>
          <div className="mb-6 flex items-center justify-between gap-4">
            <div className="flex items-center gap-3">
              <span className="grid h-11 w-11 place-items-center rounded-2xl bg-gradient-to-br from-brand-500 to-aqua-500 text-white shadow-glow"><Brain className="h-5 w-5" /></span>
              <h2 className="text-xl font-bold text-white">{t("ai.title")}</h2>
            </div>
            <Switch checked={!!form.ai_enabled} onChange={(v) => set("ai_enabled", v)} label={t("ai.enabled")} />
          </div>
          <div className={cn("space-y-6 transition", !form.ai_enabled && "pointer-events-none opacity-40")}>
            <div className="grid gap-3 sm:grid-cols-2">
              {[{ v: "platform", icon: Sparkles, label: t("ai.platform") }, { v: "credential", icon: KeyRound, label: t("ai.own") }].map(({ v, icon: Icon, label }) => (
                <button key={v} type="button" onClick={() => set("ai_mode", v)}
                  className={cn("flex items-center gap-3 rounded-2xl border p-4 text-left text-sm transition",
                    form.ai_mode === v ? "border-brand-400/60 bg-brand-500/15 text-white shadow-glow" : "border-white/10 bg-white/[0.03] text-slate-300 hover:bg-white/[0.06]")}>
                  <Icon className="h-5 w-5 shrink-0 text-brand-300" />{label}
                </button>
              ))}
            </div>
            {form.ai_mode === "credential" && (
              <div className="grid gap-3 sm:grid-cols-2">
                <Field label={t("ai.credential")} hint={!credentials.length ? <Link to="/integrations" className="text-brand-300 underline">{t("ai.noCredentials")}</Link> : undefined}>
                  <select className="input input-sm" value={form.ai_credential ?? ""} onChange={(e) => set("ai_credential", e.target.value || null)}>
                    <option value="">—</option>
                    {credentials.map((c) => <option key={c.id} value={c.id}>{c.name} · {c.provider}</option>)}
                  </select>
                </Field>
                <Field label={t("ai.model")}>
                  <input className="input input-sm font-mono" value={form.ai_model ?? ""} onChange={(e) => set("ai_model", e.target.value)}
                    placeholder={credentials.find((c) => c.id === form.ai_credential)?.default_model || "gpt-4o-mini"} />
                </Field>
              </div>
            )}
            <Field label={t("ai.instructions")} hint={t("ai.instructionsHint")}>
              <textarea className="input min-h-[200px] text-sm leading-relaxed" value={form.system_prompt ?? ""} onChange={(e) => set("system_prompt", e.target.value)} />
              <button type="button" className="btn-ghost btn-sm mt-2 text-brand-300" disabled={writing} onClick={writePrompt}>
                {writing ? <Spinner className="h-3.5 w-3.5" /> : <Wand2 className="h-3.5 w-3.5" />}{t("ai.generate")}
              </button>
            </Field>
            <div className="grid gap-6 sm:grid-cols-2">
              <Field label={<span className="flex justify-between"><span>{t("ai.temperature")}</span><Badge tone="brand">{temp.toFixed(1)}</Badge></span>}>
                <input type="range" min={0} max={1} step={0.1} value={temp} onChange={(e) => set("ai_temperature", Number(e.target.value))} className="w-full accent-[#8b5cf6]" />
                <div className="mt-1 flex justify-between text-xs text-slate-500"><span>{t("ai.precise")}</span><span>{t("ai.creative")}</span></div>
              </Field>
              <Field label={<span className="flex justify-between"><span>{t("ai.maxTokens")}</span><Badge tone="brand">{form.ai_max_tokens}</Badge></span>}>
                <input type="range" min={100} max={2000} step={50} value={form.ai_max_tokens ?? 600} onChange={(e) => set("ai_max_tokens", Number(e.target.value))} className="w-full accent-[#8b5cf6]" />
              </Field>
            </div>
            <div className="space-y-3 rounded-2xl border border-white/10 bg-white/[0.03] p-4">
              <Switch checked={!!form.ai_fallback_enabled} onChange={(v) => set("ai_fallback_enabled", v)} label={t("ai.fallback")} />
              <Switch checked={!!form.ai_use_knowledge} onChange={(v) => set("ai_use_knowledge", v)} label={t("ai.knowledge")} />
              <Switch checked={!!form.voice_transcription} onChange={(v) => set("voice_transcription", v)} label={t("ai.voice")} />
            </div>
          </div>
          <div className="mt-6 flex justify-end">
            <button className="btn-primary" disabled={busy || !dirty} onClick={save}>{busy ? <Spinner /> : null}{t("common.save")}</button>
          </div>
        </Card>
      </div>
      <AITester botId={bot.id} />
    </div>
  );
}
