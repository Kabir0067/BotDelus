import { useQuery } from "@tanstack/react-query";
import { ArrowRight, BookOpen, CheckCircle2, Circle, FlaskConical, MessageSquare, Radio, Sparkles, Target, UserPlus, Workflow } from "lucide-react";
import { Link } from "react-router-dom";
import { ActivityChart, withLabels } from "@/components/Charts";
import { Card, StatCard } from "@/components/ui";
import { api } from "@/lib/api";
import { useLang, useT } from "@/lib/i18n";
import { formatNumber } from "@/lib/utils";
import { useBotContext } from "./BotLayout";

export default function BotOverview() {
  const t = useT();
  const lang = useLang();
  const { bot } = useBotContext();
  const { data } = useQuery({ queryKey: ["bot-report", bot.id, 7], queryFn: () => api.get(`/analytics/bots/${bot.id}/`, { days: 7 }) });
  const totals = data?.totals ?? {};
  const steps = [
    { done: true, label: "bot.stepFlow", to: "builder", icon: Workflow },
    { done: (bot.contacts_count ?? 0) > 0 || !!bot.published_version_number, label: "bot.stepTest", to: "playground", icon: FlaskConical },
    { done: (bot.channels ?? []).length > 0, label: "bot.stepChannel", to: "channels", icon: Radio },
    { done: !!bot.published_version_number, label: "bot.stepPublish", to: "", icon: Sparkles },
  ];
  const progress = steps.filter((s) => s.done).length;

  return (
    <div className="space-y-6">
      <div className="grid gap-6 lg:grid-cols-[380px_1fr]">
        <Card>
          <div className="mb-1 flex items-center justify-between">
            <h3 className="font-sans text-base font-semibold text-white">{t("bot.checklist")}</h3>
            <span className="text-sm text-slate-400">{progress}/4</span>
          </div>
          <div className="mb-5 h-2 overflow-hidden rounded-full bg-white/[0.07]">
            <div className="h-full rounded-full bg-gradient-to-r from-brand-400 to-aqua-400 transition-all" style={{ width: `${progress * 25}%` }} />
          </div>
          <div className="space-y-2">
            {steps.map(({ done, label, to, icon: Icon }) => (
              <Link key={label} to={to} className="flex items-center gap-3 rounded-2xl px-3 py-3 transition hover:bg-white/[0.05]">
                {done ? <CheckCircle2 className="h-5 w-5 text-emerald-300" /> : <Circle className="h-5 w-5 text-slate-500" />}
                <Icon className="h-4 w-4 text-slate-400" />
                <span className={done ? "text-slate-300" : "font-medium text-white"}>{t(label)}</span>
                <ArrowRight className="ml-auto h-4 w-4 text-slate-600" />
              </Link>
            ))}
          </div>
        </Card>
        <Card>
          <div className="mb-4 flex items-center justify-between">
            <h3 className="font-sans text-base font-semibold text-white">{t("bot.stats7")}</h3>
            <Link to="analytics" className="text-sm text-brand-300">{t("common.viewAll")} →</Link>
          </div>
          <ActivityChart height={220} data={withLabels(data?.series, lang)} series={[
            { key: "messages_in", label: t("dashboard.incoming"), color: "#9d92ff" },
            { key: "ai_replies", label: t("dashboard.aiReplies"), color: "#f0abfc" },
          ]} />
        </Card>
      </div>
      <div className="grid grid-cols-2 gap-3 sm:gap-4 xl:grid-cols-4">
        <StatCard label={t("dashboard.messages")} value={formatNumber(totals.messages_in, lang)} icon={<MessageSquare className="h-4 w-4" />} />
        <StatCard label={t("dashboard.contacts")} value={formatNumber(totals.new_contacts, lang)} icon={<UserPlus className="h-4 w-4" />} accent="aqua" />
        <StatCard label={t("dashboard.leads")} value={formatNumber(totals.leads, lang)} icon={<Target className="h-4 w-4" />} accent="pink" />
        <StatCard label={t("dashboard.aiReplies")} value={formatNumber(totals.ai_replies, lang)} icon={<Sparkles className="h-4 w-4" />} accent="green" />
      </div>
      <div className="grid gap-4 md:grid-cols-3">
        {[
          { to: "builder", icon: Workflow, label: "bot.builder" },
          { to: "playground", icon: FlaskConical, label: "bot.playground" },
          { to: "knowledge", icon: BookOpen, label: "bot.knowledge" },
        ].map(({ to, icon: Icon, label }) => (
          <Link key={to} to={to} className="glass glass-hover flex items-center gap-4 p-5">
            <span className="grid h-11 w-11 place-items-center rounded-2xl bg-gradient-to-br from-brand-500/40 to-aqua-500/20 text-white"><Icon className="h-5 w-5" /></span>
            <span className="font-semibold text-white">{t(label)}</span>
            <ArrowRight className="ml-auto h-4 w-4 text-slate-500" />
          </Link>
        ))}
      </div>
    </div>
  );
}
