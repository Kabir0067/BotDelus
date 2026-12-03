import { useQuery, useQueryClient } from "@tanstack/react-query";
import { motion } from "framer-motion";
import { Check, Coins, Hammer, History, Lightbulb, Route, Sparkles, Target, Users } from "lucide-react";
import { type FormEvent, useState } from "react";
import { useNavigate } from "react-router-dom";
import { toast } from "sonner";
import { Badge, Card, Field, PageHeader, Spinner } from "@/components/ui";
import { api } from "@/lib/api";
import { notifyError } from "@/lib/hooks";
import { useLang, useT } from "@/lib/i18n";
import { cn, timeAgo } from "@/lib/utils";

const DIFF_TONE: Record<string, any> = { easy: "green", medium: "amber", advanced: "red" };
const GRADIENTS = ["from-brand-500 to-fuchsia-500", "from-aqua-500 to-brand-500", "from-amber-400 to-rose-500", "from-emerald-400 to-aqua-500", "from-fuchsia-500 to-orange-400", "from-sky-400 to-indigo-500"];

function IdeaCard({ idea, index, onBuild, building }: { idea: any; index: number; onBuild: () => void; building: boolean }) {
  const t = useT();
  return (
    <motion.div initial={{ opacity: 0, y: 16 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: index * 0.08 }} className="glass glass-shine flex flex-col overflow-hidden">
      <div className={cn("h-1.5 bg-gradient-to-r", GRADIENTS[index % GRADIENTS.length])} />
      <div className="flex flex-1 flex-col p-6">
        <div className="mb-3 flex items-start justify-between gap-3">
          <h3 className="font-sans text-lg font-semibold leading-snug text-white">{idea.title}</h3>
          <Badge tone={DIFF_TONE[idea.difficulty]}>{t(`ideas.difficulty.${idea.difficulty}`)}</Badge>
        </div>
        <p className="text-sm leading-relaxed text-slate-300">{idea.summary}</p>
        {idea.audience && <div className="mt-4 flex gap-2 text-sm text-slate-400"><Users className="mt-0.5 h-4 w-4 shrink-0 text-aqua-300" /><span><b className="text-slate-300">{t("ideas.audience")}:</b> {idea.audience}</span></div>}
        {!!idea.features?.length && (
          <div className="mt-4">
            <div className="mb-2 text-xs font-semibold uppercase tracking-wider text-slate-500">{t("ideas.features")}</div>
            <ul className="space-y-1.5">{idea.features.map((f: string) => <li key={f} className="flex gap-2 text-sm text-slate-300"><Check className="mt-0.5 h-4 w-4 shrink-0 text-emerald-300" />{f}</li>)}</ul>
          </div>
        )}
        {!!idea.user_flow?.length && (
          <div className="mt-4">
            <div className="mb-2 flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wider text-slate-500"><Route className="h-3.5 w-3.5" />{t("ideas.flow")}</div>
            <div className="flex flex-wrap items-center gap-1.5 text-xs">
              {idea.user_flow.map((s: string, i: number) => (
                <span key={i} className="flex items-center gap-1.5">{i > 0 && <span className="text-slate-600">→</span>}<span className="chip py-1">{s}</span></span>
              ))}
            </div>
          </div>
        )}
        {(idea.monetization || !!idea.kpis?.length) && (
          <div className="mt-4 grid gap-2 text-sm">
            {idea.monetization && <div className="flex gap-2 text-slate-400"><Coins className="mt-0.5 h-4 w-4 shrink-0 text-amber-300" />{idea.monetization}</div>}
            {!!idea.kpis?.length && <div className="flex gap-2 text-slate-400"><Target className="mt-0.5 h-4 w-4 shrink-0 text-brand-300" />{idea.kpis.join(" · ")}</div>}
          </div>
        )}
        <div className="mt-auto pt-6">
          <button className="btn-primary w-full" disabled={building} onClick={onBuild}>{building ? <Spinner /> : <Hammer className="h-4 w-4" />}{t("ideas.build")}</button>
        </div>
      </div>
    </motion.div>
  );
}

export default function Ideas() {
  const t = useT();
  const lang = useLang();
  const navigate = useNavigate();
  const qc = useQueryClient();
  const [industry, setIndustry] = useState("");
  const [goal, setGoal] = useState("");
  const [details, setDetails] = useState("");
  const [busy, setBusy] = useState(false);
  const [session, setSession] = useState<any>(null);
  const [building, setBuilding] = useState<number | null>(null);
  const { data: inspiration } = useQuery({ queryKey: ["inspiration", lang], queryFn: () => api.get("/ai/ideas/inspiration/") });
  const { data: history } = useQuery({ queryKey: ["ideas"], queryFn: () => api.get("/ai/ideas/", { page_size: 10 }) });

  const generate = async (e: FormEvent) => {
    e.preventDefault();
    setBusy(true);
    try {
      const res = await api.post("/ai/ideas/", { industry, goal, details, count: 3, language: lang });
      setSession(res);
      qc.invalidateQueries({ queryKey: ["ideas"] });
      setTimeout(() => document.getElementById("ideas-result")?.scrollIntoView({ behavior: "smooth" }), 100);
    } catch (error) {
      notifyError(error);
    } finally {
      setBusy(false);
    }
  };

  const build = async (index: number) => {
    setBuilding(index);
    try {
      const res = await api.post(`/ai/ideas/${session.id}/build/`, { index });
      toast.success(t("create.success"));
      qc.invalidateQueries({ queryKey: ["bots"] });
      navigate(`/bots/${res.bot.id}/builder`);
    } catch (error) {
      notifyError(error);
    } finally {
      setBuilding(null);
    }
  };

  return (
    <div>
      <PageHeader icon={<Lightbulb className="h-6 w-6" />} title={t("ideas.title")} subtitle={t("ideas.subtitle")} />
      <div className="grid gap-6 xl:grid-cols-[1fr_300px]">
        <Card>
          <form onSubmit={generate} className="space-y-5">
            <Field label={t("ideas.industry")}>
              <input className="input" value={industry} onChange={(e) => setIndustry(e.target.value)} required maxLength={200} />
              <div className="mt-2 flex flex-wrap gap-1.5">
                {(inspiration?.industries ?? []).map((i: any) => (
                  <button type="button" key={i.code} onClick={() => setIndustry(i.label)}
                    className={cn("chip py-1 transition hover:bg-white/10", industry === i.label && "border-brand-400/60 bg-brand-500/20 text-white")}>{i.emoji} {i.label}</button>
                ))}
              </div>
            </Field>
            <Field label={t("ideas.goal")}>
              <input className="input" value={goal} onChange={(e) => setGoal(e.target.value)} maxLength={300} />
              <div className="mt-2 flex flex-wrap gap-1.5">
                {(inspiration?.goals ?? []).map((g: any) => (
                  <button type="button" key={g.code} onClick={() => setGoal(g.label)}
                    className={cn("chip py-1 transition hover:bg-white/10", goal === g.label && "border-brand-400/60 bg-brand-500/20 text-white")}>{g.emoji} {g.label}</button>
                ))}
              </div>
            </Field>
            <Field label={t("ideas.details")}><textarea className="input min-h-[90px]" value={details} onChange={(e) => setDetails(e.target.value)} maxLength={2000} /></Field>
            <button className="btn-primary btn-lg w-full" disabled={busy || !industry.trim()}>
              {busy ? <Spinner /> : <Sparkles className="h-5 w-5" />}{busy ? t("ideas.generating") : t("ideas.generate")}
            </button>
          </form>
        </Card>
        <Card>
          <h3 className="mb-3 flex items-center gap-2 font-sans text-base font-semibold text-white"><History className="h-4 w-4 text-brand-300" />{t("ideas.history")}</h3>
          <div className="space-y-1.5">
            {(history?.results ?? []).map((s: any) => (
              <button key={s.id} onClick={() => setSession(s)} className={cn("w-full rounded-xl px-3 py-2 text-left transition hover:bg-white/[0.06]", session?.id === s.id && "bg-white/[0.08]")}>
                <div className="truncate text-sm text-slate-200">{s.brief?.industry || s.ideas?.[0]?.title}</div>
                <div className="text-[11px] text-slate-500">{s.ideas?.length} · {timeAgo(s.created_at, lang)}</div>
              </button>
            ))}
            {!history?.results?.length && <p className="text-sm text-slate-500">{t("common.empty")}</p>}
          </div>
        </Card>
      </div>
      {busy && (
        <div className="mt-8 grid gap-5 lg:grid-cols-3">
          {[0, 1, 2].map((i) => <div key={i} className="skeleton h-80 rounded-3xl" style={{ animationDelay: `${i * 150}ms` }} />)}
        </div>
      )}
      {session && !busy && (
        <div id="ideas-result" className="mt-8 grid gap-5 lg:grid-cols-3">
          {session.ideas.map((idea: any, i: number) => <IdeaCard key={`${session.id}-${i}`} idea={idea} index={i} building={building === i} onBuild={() => build(i)} />)}
        </div>
      )}
    </div>
  );
}
