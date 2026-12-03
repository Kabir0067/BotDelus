import { useQuery, useQueryClient } from "@tanstack/react-query";
import { AnimatePresence, motion } from "framer-motion";
import {
  ArrowRight, Calendar, CheckCircle2, CreditCard, GraduationCap, LayoutTemplate, LifeBuoy, Magnet, PenLine, Search, ShoppingBag, Sparkles,
  Star, Utensils, Wand2,
  Bed, Briefcase, Dumbbell, Flower2, House, Plane, Scale, Scissors, Ticket, Wrench,
} from "lucide-react";
import { useEffect, useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import { toast } from "sonner";
import { AgentBanner } from "@/components/AgentBanner";
import { Card, Field, PageHeader, Spinner } from "@/components/ui";
import { api } from "@/lib/api";
import { notifyError } from "@/lib/hooks";
import { useLang, useT } from "@/lib/i18n";
import { cn } from "@/lib/utils";

const TEMPLATE_ICONS: Record<string, any> = {
  "life-buoy": LifeBuoy, magnet: Magnet, utensils: Utensils, "shopping-bag": ShoppingBag, sparkles: Sparkles,
  calendar: Calendar, star: Star, "graduation-cap": GraduationCap, "credit-card": CreditCard,
  scissors: Scissors, wrench: Wrench, home: House, dumbbell: Dumbbell, bed: Bed, flower: Flower2, plane: Plane,
  briefcase: Briefcase, ticket: Ticket, scale: Scale,
};

type Mode = "magic" | "template" | "blank";

function LanguageSelect({ value, onChange }: { value: string; onChange: (v: string) => void }) {
  const t = useT();
  return (
    <select className="input" value={value} onChange={(e) => onChange(e.target.value)}>
      <option value="tg">🇹🇯 {t("lang.tg")}</option>
      <option value="ru">🇷🇺 {t("lang.ru")}</option>
      <option value="en">🇬🇧 {t("lang.en")}</option>
      <option value="auto">🌐 {t("create.langAuto")}</option>
    </select>
  );
}

function MagicProgress() {
  const t = useT();
  const [step, setStep] = useState(0);
  useEffect(() => {
    const id = setInterval(() => setStep((s) => Math.min(3, s + 1)), 2600);
    return () => clearInterval(id);
  }, []);
  return (
    <div className="flex flex-col items-center py-10 text-center">
      <div className="relative mb-8 h-24 w-24">
        <div className="absolute inset-0 animate-ping rounded-full bg-brand-500/30" />
        <div className="relative grid h-24 w-24 place-items-center rounded-full bg-gradient-to-br from-brand-500 via-fuchsia-500 to-aqua-500 shadow-glow">
          <Wand2 className="h-10 w-10 animate-pulse text-white" />
        </div>
      </div>
      <h3 className="text-xl font-semibold text-white">{t("create.generating")}</h3>
      <div className="mt-6 w-full max-w-sm space-y-3 text-left">
        {[1, 2, 3, 4].map((n, i) => (
          <motion.div key={n} initial={{ opacity: 0, x: -10 }} animate={{ opacity: i <= step ? 1 : 0.35, x: 0 }} transition={{ delay: i * 0.1 }}
            className="flex items-center gap-3 text-sm text-slate-200">
            {i < step ? <CheckCircle2 className="h-5 w-5 text-emerald-300" /> : i === step ? <Spinner className="h-5 w-5 text-brand-300" />
              : <span className="h-5 w-5 rounded-full border border-white/20" />}
            {t(`create.step${n}`)}
          </motion.div>
        ))}
      </div>
    </div>
  );
}

export default function CreateBot() {
  const t = useT();
  const lang = useLang();
  const navigate = useNavigate();
  const qc = useQueryClient();
  const [params, setParams] = useSearchParams();
  const mode = (params.get("mode") as Mode) || "magic";
  const [description, setDescription] = useState("");
  const [name, setName] = useState("");
  const [botLang, setBotLang] = useState<string>(lang);
  const [template, setTemplate] = useState<string | null>(null);
  const [tplSearch, setTplSearch] = useState("");
  const [busy, setBusy] = useState(false);
  const { data: templates } = useQuery({ queryKey: ["templates", lang], queryFn: () => api.get("/flows/templates/") });

  const done = (bot: any, message = t("create.success")) => {
    qc.invalidateQueries({ queryKey: ["bots"] });
    toast.success(message);
    navigate(`/bots/${bot.id}/builder`);
  };

  const run = async (fn: () => Promise<void>) => {
    setBusy(true);
    try {
      await fn();
    } catch (e) {
      notifyError(e);
    } finally {
      setBusy(false);
    }
  };

  const magic = () => run(async () => {
    const res = await api.post("/bots/magic/", { description, language: botLang === "auto" ? lang : botLang, name });
    done(res.bot, res.source === "ai" ? t("create.success") : t("create.fallback"));
  });

  const fromTemplate = () => run(async () => {
    const tpl = templates?.find((x: any) => x.slug === template);
    done(await api.post("/bots/", { name: name || tpl?.name || "Bot", template, language: botLang }));
  });

  const blank = () => run(async () => done(await api.post("/bots/", { name: name || t("create.namePlaceholder"), language: botLang })));

  const modes = [
    { key: "magic", icon: Wand2, title: "create.magic", text: "create.magicDesc" },
    { key: "template", icon: LayoutTemplate, title: "create.template", text: "create.templateDesc" },
    { key: "blank", icon: PenLine, title: "create.blank", text: "create.blankDesc" },
  ];

  return (
    <div className="mx-auto max-w-5xl">
      <PageHeader title={t("create.title")} subtitle={t("create.subtitle")} icon={<Sparkles className="h-6 w-6" />} />
      <AgentBanner className="mb-8" title={t("create.agentTitle")} text={t("create.agentText")} cta={t("create.agentCta")} />
      <div className="mb-6 grid gap-3 sm:grid-cols-3">
        {modes.map(({ key, icon: Icon, title, text }) => (
          <button key={key} onClick={() => setParams({ mode: key })} disabled={busy}
            className={cn("glass glass-hover p-5 text-left", mode === key && "border-brand-400/50 bg-brand-500/10 shadow-glow")}>
            <Icon className={cn("h-6 w-6", mode === key ? "text-brand-200" : "text-slate-400")} />
            <div className="mt-3 font-semibold text-white">{t(title)}</div>
            <div className="mt-1 text-sm text-slate-400">{t(text)}</div>
          </button>
        ))}
      </div>

      <AnimatePresence mode="wait">
        <motion.div key={mode + String(busy)} initial={{ opacity: 0, y: 12 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, y: -8 }}>
          {busy && mode === "magic" ? <Card><MagicProgress /></Card> : (
            <Card>
              {mode === "magic" && (
                <div className="space-y-5">
                  <Field label={t("create.describe")}>
                    <textarea className="input min-h-[150px] resize-y text-base leading-relaxed" value={description}
                      placeholder={t("create.placeholder")} onChange={(e) => setDescription(e.target.value)} autoFocus />
                  </Field>
                  <div>
                    <div className="field-label">{t("create.examples")}</div>
                    <div className="flex flex-wrap gap-2">
                      {[1, 2, 3, 4].map((n) => (
                        <button key={n} className="chip transition hover:border-brand-400/50 hover:text-white" onClick={() => setDescription(t(`create.ex${n}`))}>
                          ✨ {t(`create.ex${n}`)}
                        </button>
                      ))}
                    </div>
                  </div>
                  <div className="grid gap-4 sm:grid-cols-2">
                    <Field label={`${t("create.name")} (${t("common.optional")})`}><input className="input" value={name} onChange={(e) => setName(e.target.value)} /></Field>
                    <Field label={t("create.botLanguage")}><LanguageSelect value={botLang} onChange={setBotLang} /></Field>
                  </div>
                  <button className="btn-primary btn-lg w-full" disabled={description.trim().length < 10} onClick={magic}>
                    <Wand2 className="h-5 w-5" />{t("create.generate")}
                  </button>
                </div>
              )}
              {mode === "template" && (
                <div className="space-y-5">
                  <div className="relative">
                    <Search className="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-500" />
                    <input className="input pl-10" value={tplSearch} onChange={(e) => setTplSearch(e.target.value)}
                      placeholder={t("create.searchTemplates")} />
                  </div>
                  <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
                    {(templates ?? []).filter((tpl: any) => {
                      const q = tplSearch.trim().toLowerCase();
                      return !q || tpl.name.toLowerCase().includes(q) || tpl.description.toLowerCase().includes(q) || tpl.slug.includes(q);
                    }).map((tpl: any) => {
                      const Icon = TEMPLATE_ICONS[tpl.icon] || LayoutTemplate;
                      return (
                        <button key={tpl.slug} onClick={() => setTemplate(tpl.slug)}
                          className={cn("rounded-2xl border p-4 text-left transition", template === tpl.slug
                            ? "border-brand-400/60 bg-brand-500/15 shadow-glow" : "border-white/10 bg-white/[0.03] hover:bg-white/[0.06]")}>
                          <div className="flex items-center gap-3">
                            <span className="grid h-10 w-10 place-items-center rounded-xl bg-gradient-to-br from-brand-500/40 to-aqua-500/30 text-white"><Icon className="h-5 w-5" /></span>
                            <span className="font-semibold text-white">{tpl.name}</span>
                          </div>
                          <p className="mt-2 text-sm text-slate-400">{tpl.description}</p>
                          <div className="mt-3 flex flex-wrap gap-1.5">{tpl.features.map((f: string) => <span key={f} className="chip py-0.5 text-[11px]">{f}</span>)}</div>
                        </button>
                      );
                    })}
                  </div>
                  <div className="grid gap-4 sm:grid-cols-2">
                    <Field label={t("create.name")}><input className="input" value={name} onChange={(e) => setName(e.target.value)} placeholder={templates?.find((x: any) => x.slug === template)?.name} /></Field>
                    <Field label={t("create.botLanguage")}><LanguageSelect value={botLang} onChange={setBotLang} /></Field>
                  </div>
                  <button className="btn-primary btn-lg w-full" disabled={!template || busy} onClick={fromTemplate}>
                    {busy ? <Spinner /> : <>{t("create.useTemplate")}<ArrowRight className="h-5 w-5" /></>}
                  </button>
                </div>
              )}
              {mode === "blank" && (
                <div className="space-y-5">
                  <div className="grid gap-4 sm:grid-cols-2">
                    <Field label={t("create.name")}><input className="input" value={name} placeholder={t("create.namePlaceholder")} onChange={(e) => setName(e.target.value)} autoFocus /></Field>
                    <Field label={t("create.botLanguage")}><LanguageSelect value={botLang} onChange={setBotLang} /></Field>
                  </div>
                  <button className="btn-primary btn-lg w-full" disabled={busy} onClick={blank}>{busy ? <Spinner /> : t("create.createBlank")}</button>
                </div>
              )}
            </Card>
          )}
        </motion.div>
      </AnimatePresence>
    </div>
  );
}
