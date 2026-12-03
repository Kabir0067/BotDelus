import { AnimatePresence, motion } from "framer-motion";
import {
  ArrowRightLeft, Check, Copy, HelpCircle, Languages, ListPlus, Maximize2, Minimize2, PenLine, Smile, Sparkles, Briefcase, Wand2, ScrollText, SpellCheck,
} from "lucide-react";
import { useState } from "react";
import { toast } from "sonner";
import { Card, Field, PageHeader, Segmented, Spinner } from "@/components/ui";
import { api } from "@/lib/api";
import { notifyError } from "@/lib/hooks";
import { useLang, useT } from "@/lib/i18n";
import { cn, copyText } from "@/lib/utils";

const ACTIONS = [
  { key: "improve", icon: Sparkles }, { key: "shorten", icon: Minimize2 }, { key: "expand", icon: Maximize2 },
  { key: "friendly", icon: Smile }, { key: "formal", icon: Briefcase }, { key: "fix", icon: SpellCheck },
  { key: "emoji", icon: Smile }, { key: "translate", icon: Languages }, { key: "buttons", icon: ListPlus },
];

function CopyButton({ text }: { text: string }) {
  const t = useT();
  const [done, setDone] = useState(false);
  return (
    <button className="btn-glass btn-sm" onClick={async () => { await copyText(text); setDone(true); toast.success(t("common.copied")); setTimeout(() => setDone(false), 1500); }}>
      {done ? <Check className="h-3.5 w-3.5" /> : <Copy className="h-3.5 w-3.5" />}{t("tools.useResult")}
    </button>
  );
}

function TextTool() {
  const t = useT();
  const lang = useLang();
  const [text, setText] = useState("");
  const [result, setResult] = useState("");
  const [running, setRunning] = useState<string | null>(null);
  const [target, setTarget] = useState<"ru" | "en" | "tg">(lang === "ru" ? "en" : lang === "tg" ? "ru" : "ru");
  const run = async (action: string) => {
    setRunning(action);
    try {
      const body: Record<string, any> = { action, text };
      body.target_language = action === "translate" ? target : lang;
      setResult((await api.post("/ai/tools/text/", body)).result);
    } catch (e) {
      notifyError(e);
    } finally {
      setRunning(null);
    }
  };
  return (
    <div className="grid gap-6 lg:grid-cols-2">
      <Card>
        <Field label={t("tools.input")}>
          <textarea className="input min-h-[260px] text-sm leading-relaxed" value={text} onChange={(e) => setText(e.target.value)} maxLength={6000} />
        </Field>
        <div className="mt-4 flex flex-wrap gap-2">
          {ACTIONS.map(({ key, icon: Icon }) => (
            <button key={key} disabled={!text.trim() || !!running} onClick={() => run(key)}
              className={cn("flex items-center gap-1.5 rounded-full border px-3.5 py-2 text-xs font-medium transition disabled:opacity-40",
                running === key ? "border-brand-400/60 bg-brand-500/25 text-white" : "border-white/10 bg-white/[0.04] text-slate-200 hover:border-brand-400/40 hover:bg-brand-500/10")}>
              {running === key ? <Spinner className="h-3.5 w-3.5" /> : <Icon className="h-3.5 w-3.5" />}{t(`tools.actions.${key}`)}
            </button>
          ))}
        </div>
        <div className="mt-4 flex items-center gap-2 text-xs text-slate-400">
          <ArrowRightLeft className="h-3.5 w-3.5" />{t("tools.actions.translate")} →
          <Segmented value={target} onChange={setTarget} options={[{ value: "tg", label: "TJ" }, { value: "ru", label: "RU" }, { value: "en", label: "EN" }]} />
        </div>
      </Card>
      <Card className="flex flex-col">
        <div className="mb-3 flex items-center justify-between">
          <span className="field-label mb-0">{t("tools.result")}</span>
          {result && <CopyButton text={result} />}
        </div>
        <AnimatePresence mode="wait">
          <motion.div key={result} initial={{ opacity: 0 }} animate={{ opacity: 1 }}
            className="min-h-[260px] flex-1 whitespace-pre-wrap rounded-2xl border border-white/10 bg-ink-950/40 p-4 text-sm leading-relaxed text-slate-100">
            {result || <span className="text-slate-500">{t("common.empty")}</span>}
          </motion.div>
        </AnimatePresence>
        {result && <button className="btn-ghost btn-sm mt-3 self-start" onClick={() => { setText(result); setResult(""); }}><PenLine className="h-3.5 w-3.5" />{t("common.edit")}</button>}
      </Card>
    </div>
  );
}

function FaqTool() {
  const t = useT();
  const lang = useLang();
  const [business, setBusiness] = useState("");
  const [faq, setFaq] = useState<{ q: string; a: string }[]>([]);
  const [busy, setBusy] = useState(false);
  const run = async () => {
    setBusy(true);
    try {
      setFaq((await api.post("/ai/tools/faq/", { business, count: 10, language: lang })).faq);
    } catch (e) {
      notifyError(e);
    } finally {
      setBusy(false);
    }
  };
  const asText = faq.map((f) => `${f.q}\n${f.a}`).join("\n\n");
  return (
    <div className="grid gap-6 lg:grid-cols-[380px_1fr]">
      <Card>
        <Field label={t("tools.business")}><textarea className="input min-h-[200px]" value={business} onChange={(e) => setBusiness(e.target.value)} /></Field>
        <button className="btn-primary mt-4 w-full" disabled={busy || business.trim().length < 5} onClick={run}>{busy ? <Spinner /> : <Wand2 className="h-4 w-4" />}{t("tools.run")}</button>
      </Card>
      <div className="space-y-3">
        {faq.length > 0 && <div className="flex justify-end"><CopyButton text={asText} /></div>}
        {faq.map((f, i) => (
          <motion.div key={i} initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: i * 0.04 }} className="glass p-4">
            <div className="font-medium text-white">{f.q}</div>
            <div className="mt-1 text-sm text-slate-400">{f.a}</div>
          </motion.div>
        ))}
        {!faq.length && !busy && <Card className="text-sm text-slate-500">{t("common.empty")}</Card>}
        {busy && [0, 1, 2, 3].map((i) => <div key={i} className="skeleton h-20 rounded-3xl" />)}
      </div>
    </div>
  );
}

function PromptTool() {
  const t = useT();
  const lang = useLang();
  const [business, setBusiness] = useState("");
  const [prompt, setPrompt] = useState("");
  const [busy, setBusy] = useState(false);
  const run = async () => {
    setBusy(true);
    try {
      setPrompt((await api.post("/ai/tools/system-prompt/", { business, language: lang })).prompt);
    } catch (e) {
      notifyError(e);
    } finally {
      setBusy(false);
    }
  };
  return (
    <div className="grid gap-6 lg:grid-cols-[380px_1fr]">
      <Card>
        <Field label={t("tools.business")}><textarea className="input min-h-[200px]" value={business} onChange={(e) => setBusiness(e.target.value)} /></Field>
        <button className="btn-primary mt-4 w-full" disabled={busy || business.trim().length < 5} onClick={run}>{busy ? <Spinner /> : <Wand2 className="h-4 w-4" />}{t("tools.run")}</button>
      </Card>
      <Card className="flex flex-col">
        <div className="mb-3 flex items-center justify-between"><span className="field-label mb-0">{t("tools.result")}</span>{prompt && <CopyButton text={prompt} />}</div>
        <div className="min-h-[240px] flex-1 whitespace-pre-wrap rounded-2xl border border-white/10 bg-ink-950/40 p-4 font-mono text-[13px] leading-relaxed text-slate-100">
          {busy ? <Spinner /> : prompt || <span className="font-sans text-slate-500">{t("common.empty")}</span>}
        </div>
      </Card>
    </div>
  );
}

export default function Tools() {
  const t = useT();
  const [tab, setTab] = useState<"text" | "faq" | "prompt">("text");
  return (
    <div>
      <PageHeader icon={<Wand2 className="h-6 w-6" />} title={t("tools.title")} subtitle={t("tools.subtitle")}
        actions={<Segmented value={tab} onChange={setTab} options={[
          { value: "text", label: <span className="flex items-center gap-1.5"><PenLine className="h-3.5 w-3.5" />{t("tools.input")}</span> },
          { value: "faq", label: <span className="flex items-center gap-1.5"><HelpCircle className="h-3.5 w-3.5" />{t("tools.faq")}</span> },
          { value: "prompt", label: <span className="flex items-center gap-1.5"><ScrollText className="h-3.5 w-3.5" />{t("tools.prompt")}</span> },
        ]} />} />
      {tab === "text" && <TextTool />}
      {tab === "faq" && <FaqTool />}
      {tab === "prompt" && <PromptTool />}
    </div>
  );
}
