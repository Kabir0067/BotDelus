import { useQuery } from "@tanstack/react-query";
import { motion } from "framer-motion";
import { AlertTriangle, Bot, Brain, CheckCircle2, Lightbulb, MessageSquare, Sparkles, Target, UserPlus } from "lucide-react";
import { useState } from "react";
import { useParams } from "react-router-dom";
import { ActivityChart, HourChart, withLabels } from "@/components/Charts";
import { Badge, Card, Segmented, Skeleton, Spinner, StatCard } from "@/components/ui";
import { api } from "@/lib/api";
import { notifyError } from "@/lib/hooks";
import { useLang, useT } from "@/lib/i18n";
import { formatNumber } from "@/lib/utils";

function ScoreRing({ score }: { score: number }) {
  const r = 52;
  const c = 2 * Math.PI * r;
  const color = score >= 75 ? "#34d399" : score >= 50 ? "#fbbf24" : "#fb7185";
  return (
    <div className="relative h-36 w-36">
      <svg viewBox="0 0 120 120" className="h-full w-full -rotate-90">
        <circle cx="60" cy="60" r={r} stroke="rgba(255,255,255,.08)" strokeWidth="10" fill="none" />
        <motion.circle cx="60" cy="60" r={r} stroke={color} strokeWidth="10" fill="none" strokeLinecap="round"
          strokeDasharray={c} initial={{ strokeDashoffset: c }} animate={{ strokeDashoffset: c - (c * score) / 100 }} transition={{ duration: 1.2, ease: "easeOut" }} />
      </svg>
      <div className="absolute inset-0 grid place-items-center">
        <span className="font-display text-4xl font-bold text-white">{score}</span>
      </div>
    </div>
  );
}

function Insights({ botId, days }: { botId: string; days: number }) {
  const t = useT();
  const [data, setData] = useState<any>(null);
  const [busy, setBusy] = useState(false);
  const run = async () => {
    setBusy(true);
    try {
      setData((await api.post(`/analytics/bots/${botId}/insights/`, { days })).insights);
    } catch (e) {
      notifyError(e);
    } finally {
      setBusy(false);
    }
  };
  const impactTone: Record<string, any> = { high: "red", medium: "amber", low: "slate" };

  return (
    <Card className="relative overflow-hidden">
      <div className="pointer-events-none absolute -right-20 -top-20 h-64 w-64 rounded-full bg-brand-500/20 blur-3xl" />
      <div className="relative flex flex-col justify-between gap-4 md:flex-row md:items-center">
        <div className="flex items-center gap-3">
          <span className="grid h-11 w-11 place-items-center rounded-2xl bg-gradient-to-br from-brand-500 to-fuchsia-500 text-white shadow-glow"><Brain className="h-5 w-5" /></span>
          <h3 className="font-sans text-lg font-semibold text-white">{t("analytics.insights")}</h3>
        </div>
        <button className="btn-primary" disabled={busy} onClick={run}>
          {busy ? <Spinner /> : <Sparkles className="h-4 w-4" />}{busy ? t("analytics.generating") : t("analytics.generate")}
        </button>
      </div>
      {data && (
        <motion.div initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} className="relative mt-6 grid gap-6 lg:grid-cols-[auto_1fr]">
          <div className="flex flex-col items-center gap-2">
            <ScoreRing score={Math.round(data.score ?? 0)} />
            <span className="text-xs text-slate-400">{t("analytics.score")}</span>
          </div>
          <div className="space-y-5">
            {data.summary && <p className="text-sm leading-relaxed text-slate-200">{data.summary}</p>}
            <div className="grid gap-4 md:grid-cols-2">
              {!!data.highlights?.length && (
                <div className="rounded-2xl border border-emerald-400/20 bg-emerald-400/[0.05] p-4">
                  <div className="mb-2 flex items-center gap-2 text-sm font-semibold text-emerald-300"><CheckCircle2 className="h-4 w-4" />{t("analytics.highlights")}</div>
                  <ul className="space-y-1.5 text-sm text-slate-300">{data.highlights.map((h: string, i: number) => <li key={i}>• {h}</li>)}</ul>
                </div>
              )}
              {!!data.problems?.length && (
                <div className="rounded-2xl border border-rose-400/20 bg-rose-400/[0.05] p-4">
                  <div className="mb-2 flex items-center gap-2 text-sm font-semibold text-rose-300"><AlertTriangle className="h-4 w-4" />{t("analytics.problems")}</div>
                  <ul className="space-y-1.5 text-sm text-slate-300">{data.problems.map((h: string, i: number) => <li key={i}>• {h}</li>)}</ul>
                </div>
              )}
            </div>
            {!!data.recommendations?.length && (
              <div>
                <div className="mb-3 flex items-center gap-2 text-sm font-semibold text-white"><Lightbulb className="h-4 w-4 text-amber-300" />{t("analytics.recommendations")}</div>
                <div className="grid gap-3 md:grid-cols-2">
                  {data.recommendations.map((r: any, i: number) => (
                    <div key={i} className="rounded-2xl border border-white/10 bg-white/[0.04] p-4">
                      <div className="mb-1 flex items-start justify-between gap-2">
                        <span className="font-medium text-white">{r.title}</span>
                        <Badge tone={impactTone[r.impact] ?? "slate"}>{t(`analytics.impact.${r.impact ?? "low"}`)}</Badge>
                      </div>
                      <p className="text-sm text-slate-400">{r.detail}</p>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>
        </motion.div>
      )}
    </Card>
  );
}

export default function BotAnalytics() {
  const t = useT();
  const lang = useLang();
  const { botId = "" } = useParams();
  const [days, setDays] = useState("30");
  const { data } = useQuery({ queryKey: ["bot-analytics", botId, days], queryFn: () => api.get(`/analytics/bots/${botId}/`, { days }) });

  const totals = data?.totals ?? {};
  const change = data?.change_percent ?? {};
  const rates = data?.rates ?? {};
  const maxQ = Math.max(1, ...(data?.top_questions ?? []).map((q: any) => q.count));

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <h2 className="text-xl font-bold text-white">{t("analytics.title")}</h2>
        <Segmented value={days} onChange={setDays} options={["7", "30", "90"].map((d) => ({ value: d, label: t("common.days", { n: d }) }))} />
      </div>
      {!data ? <div className="grid gap-4 md:grid-cols-4">{[0, 1, 2, 3].map((i) => <Skeleton key={i} className="h-32 rounded-3xl" />)}</div> : (
        <>
          <div className="grid grid-cols-2 gap-3 sm:gap-4 xl:grid-cols-4">
            <StatCard label={t("dashboard.messages")} value={formatNumber(totals.messages_in, lang)} delta={change.messages_in} icon={<MessageSquare className="h-4 w-4" />} />
            <StatCard label={t("dashboard.contacts")} value={formatNumber(totals.new_contacts, lang)} delta={change.new_contacts} icon={<UserPlus className="h-4 w-4" />} accent="aqua" />
            <StatCard label={t("dashboard.leads")} value={formatNumber(totals.leads, lang)} delta={change.leads} icon={<Target className="h-4 w-4" />} accent="green" />
            <StatCard label={t("dashboard.aiReplies")} value={formatNumber(totals.ai_replies, lang)} delta={change.ai_replies} icon={<Bot className="h-4 w-4" />} accent="pink" />
          </div>
          <div className="grid gap-4 md:grid-cols-3">
            {[
              { label: t("analytics.conversion"), value: rates.lead_conversion, color: "from-emerald-400 to-teal-500" },
              { label: t("analytics.aiShare"), value: rates.ai_share, color: "from-brand-400 to-fuchsia-500" },
              { label: t("analytics.unanswered"), value: rates.unanswered_rate, color: "from-amber-400 to-rose-500" },
            ].map((r) => (
              <div key={r.label} className="glass p-5">
                <div className="flex items-baseline justify-between"><span className="text-sm text-slate-400">{r.label}</span><span className="font-display text-2xl font-bold text-white">{r.value ?? 0}%</span></div>
                <div className="mt-3 h-2 overflow-hidden rounded-full bg-white/10">
                  <motion.div className={`h-full rounded-full bg-gradient-to-r ${r.color}`} initial={{ width: 0 }} animate={{ width: `${Math.min(100, r.value ?? 0)}%` }} transition={{ duration: 0.8 }} />
                </div>
              </div>
            ))}
          </div>
          <Card>
            <h3 className="mb-4 font-sans text-base font-semibold text-white">{t("dashboard.activity")}</h3>
            <ActivityChart data={withLabels(data.series, lang)} series={[
              { key: "messages_in", label: t("dashboard.incoming"), color: "#8b5cf6" },
              { key: "ai_replies", label: t("dashboard.aiReplies"), color: "#22d3ee" },
              { key: "leads", label: t("dashboard.leads"), color: "#34d399" },
            ]} />
          </Card>
          <div className="grid gap-6 lg:grid-cols-2">
            <Card>
              <h3 className="mb-4 font-sans text-base font-semibold text-white">{t("analytics.hourly")}</h3>
              <HourChart data={data.hourly} label={t("dashboard.messages")} />
            </Card>
            <Card>
              <h3 className="mb-4 font-sans text-base font-semibold text-white">{t("analytics.topQuestions")}</h3>
              {!data.top_questions?.length && <p className="text-sm text-slate-500">{t("common.empty")}</p>}
              <div className="space-y-2.5">
                {(data.top_questions ?? []).slice(0, 8).map((q: any, i: number) => (
                  <div key={i}>
                    <div className="mb-1 flex justify-between gap-3 text-sm"><span className="truncate text-slate-200">{q.text}</span><span className="shrink-0 text-slate-400">{q.count}</span></div>
                    <div className="h-1.5 overflow-hidden rounded-full bg-white/[0.06]"><div className="h-full rounded-full bg-gradient-to-r from-brand-500 to-aqua-400" style={{ width: `${(q.count / maxQ) * 100}%` }} /></div>
                  </div>
                ))}
              </div>
            </Card>
          </div>
          <Insights botId={botId} days={Number(days)} />
        </>
      )}
    </div>
  );
}
