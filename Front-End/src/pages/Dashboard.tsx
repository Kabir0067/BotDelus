import { useQuery } from "@tanstack/react-query";
import { motion } from "framer-motion";
import {
  ArrowUpRight, Bot, CreditCard, GraduationCap, Headphones, LayoutTemplate, MessageSquare, Sparkles, Target, UserPlus, Wand2,
} from "lucide-react";
import { useState } from "react";
import { Link } from "react-router-dom";
import { AgentBanner } from "@/components/AgentBanner";
import { GettingStarted } from "@/components/GettingStarted";
import { ActivityChart, withLabels } from "@/components/Charts";
import { Card, EmptyState, Segmented, Skeleton, StatCard, StatusDot } from "@/components/ui";
import { api } from "@/lib/api";
import { useSubscription } from "@/lib/hooks";
import { useLang, useT } from "@/lib/i18n";
import { useSession } from "@/lib/store";
import { formatNumber } from "@/lib/utils";

function UsageBar({ label, used, limit }: { label: string; used: number; limit: number }) {
  const lang = useLang();
  const pct = Math.min(100, (used / Math.max(1, limit)) * 100);
  return (
    <div>
      <div className="mb-1.5 flex justify-between text-sm"><span className="text-slate-300">{label}</span>
        <span className="text-slate-400">{formatNumber(used, lang)} / {formatNumber(limit, lang)}</span></div>
      <div className="h-2 overflow-hidden rounded-full bg-white/[0.07]">
        <motion.div initial={{ width: 0 }} animate={{ width: `${pct}%` }} transition={{ duration: 1, ease: "easeOut" }}
          className={pct > 85 ? "h-full rounded-full bg-gradient-to-r from-amber-400 to-rose-500" : "h-full rounded-full bg-gradient-to-r from-brand-400 to-aqua-400"} />
      </div>
    </div>
  );
}

export default function Dashboard() {
  const t = useT();
  const lang = useLang();
  const user = useSession((s) => s.user);
  const workspaceId = useSession((s) => s.workspaceId);
  const [days, setDays] = useState("30");
  const { data, isLoading } = useQuery({ queryKey: ["overview", workspaceId, days], queryFn: () => api.get("/analytics/overview/", { days }) });
  const { data: sub } = useSubscription();
  const totals = data?.totals ?? {};
  const change = data?.change_percent ?? {};

  const quick = [
    { to: "/bots/new?mode=magic", icon: Wand2, title: "dashboard.magic", text: "dashboard.magicText", tone: "from-brand-500/40" },
    { to: "/bots/new?mode=template", icon: LayoutTemplate, title: "dashboard.template", text: "dashboard.templateText", tone: "from-aqua-500/40" },
    { to: "/ai/assistant", icon: Sparkles, title: "dashboard.assistant", text: "dashboard.assistantText", tone: "from-fuchsia-500/40" },
    { to: "/academy", icon: GraduationCap, title: "dashboard.learn", text: "dashboard.learnText", tone: "from-emerald-500/40" },
  ];

  return (
    <div className="space-y-6">
      <div className="flex flex-col justify-between gap-4 md:flex-row md:items-end">
        <div>
          <h1 className="text-2xl font-bold text-white md:text-3xl">{t("dashboard.hello", { name: user?.first_name || user?.email?.split("@")[0] || "" })}</h1>
          <p className="mt-1.5 text-slate-400">{t("dashboard.subtitle")}</p>
        </div>
        <Segmented value={days} onChange={setDays}
          options={[{ value: "7", label: t("common.days", { n: 7 }) }, { value: "30", label: t("common.days", { n: 30 }) }, { value: "90", label: t("common.days", { n: 90 }) }]} />
      </div>

      <GettingStarted />
      <AgentBanner title={t("dashboard.agentTitle")} text={t("dashboard.agentText")} cta={t("dashboard.agentCta")} />

      <div className="grid grid-cols-2 gap-3 sm:gap-4 xl:grid-cols-4">
        {isLoading ? [1, 2, 3, 4].map((i) => <Skeleton key={i} className="h-[132px] rounded-3xl" />) : <>
          <StatCard label={t("dashboard.messages")} value={formatNumber(totals.messages_in, lang)} delta={change.messages_in} icon={<MessageSquare className="h-4 w-4" />} />
          <StatCard label={t("dashboard.contacts")} value={formatNumber(totals.new_contacts, lang)} delta={change.new_contacts} icon={<UserPlus className="h-4 w-4" />} accent="aqua" />
          <StatCard label={t("dashboard.leads")} value={formatNumber(totals.leads, lang)} delta={change.leads} icon={<Target className="h-4 w-4" />} accent="pink" />
          <StatCard label={t("dashboard.payments")} value={formatNumber(totals.payments, lang)} delta={change.payments} icon={<CreditCard className="h-4 w-4" />} accent="green" />
        </>}
      </div>

      <div className="grid gap-6 xl:grid-cols-[1fr_360px]">
        <Card>
          <div className="mb-4 flex items-center justify-between">
            <h3 className="font-sans text-base font-semibold text-white">{t("dashboard.activity")}</h3>
            <div className="flex gap-4 text-xs text-slate-400">
              <span className="flex items-center gap-1.5"><span className="h-2 w-2 rounded-full bg-brand-400" />{t("dashboard.incoming")}</span>
              <span className="flex items-center gap-1.5"><span className="h-2 w-2 rounded-full bg-aqua-400" />{t("dashboard.outgoing")}</span>
            </div>
          </div>
          {isLoading ? <Skeleton className="h-[280px]" /> : (
            <ActivityChart data={withLabels(data?.series, lang)} series={[
              { key: "messages_in", label: t("dashboard.incoming"), color: "#9d92ff" },
              { key: "messages_out", label: t("dashboard.outgoing"), color: "#22d3ee" },
            ]} />
          )}
        </Card>
        <div className="space-y-6">
          <Card>
            <h3 className="mb-4 font-sans text-base font-semibold text-white">{t("dashboard.topBots")}</h3>
            {(data?.top_bots ?? []).length === 0 && <p className="text-sm text-slate-500">{t("common.empty")}</p>}
            <div className="space-y-2">
              {(data?.top_bots ?? []).map((b: any) => (
                <Link key={b.bot_id} to={`/bots/${b.bot_id}`} className="flex items-center justify-between rounded-2xl px-3 py-2.5 transition hover:bg-white/[0.05]">
                  <span className="flex items-center gap-3 text-sm text-white"><Bot className="h-4 w-4 text-brand-300" />{b.name}</span>
                  <span className="text-xs text-slate-400">{formatNumber(b.messages, lang)} · {b.leads} 🎯</span>
                </Link>
              ))}
            </div>
            <div className="mt-4 flex items-center justify-between rounded-2xl bg-white/[0.04] px-4 py-3 text-sm">
              <span className="flex items-center gap-2 text-slate-300"><Headphones className="h-4 w-4 text-amber-300" />{t("dashboard.handoffs")}</span>
              <span className="font-display text-lg font-bold text-white">{data?.open_handoffs ?? 0}</span>
            </div>
          </Card>
          {sub && (
            <Card>
              <div className="mb-4 flex items-center justify-between">
                <h3 className="font-sans text-base font-semibold text-white">{t("dashboard.usage")}</h3>
                <Link to="/billing" className="text-xs text-brand-300">{sub.plan.name} →</Link>
              </div>
              <div className="space-y-4">
                <UsageBar label={t("billing.bots")} used={sub.usage.bots.used} limit={sub.usage.bots.limit} />
                <UsageBar label={t("billing.messages")} used={sub.usage.messages.used} limit={sub.usage.messages.limit} />
                <UsageBar label={t("billing.aiRequests")} used={sub.usage.ai_requests.used} limit={sub.usage.ai_requests.limit} />
              </div>
            </Card>
          )}
        </div>
      </div>

      <div>
        <h3 className="mb-4 font-sans text-base font-semibold text-white">{t("dashboard.quick")}</h3>
        <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
          {quick.map(({ to, icon: Icon, title, text, tone }) => (
            <Link key={to} to={to} className="glass glass-shine glass-hover group p-5">
              <div className={`mb-4 grid h-11 w-11 place-items-center rounded-2xl bg-gradient-to-br ${tone} to-transparent text-white ring-1 ring-white/10`}><Icon className="h-5 w-5" /></div>
              <div className="flex items-center justify-between font-semibold text-white">{t(title)}<ArrowUpRight className="h-4 w-4 text-slate-500 transition group-hover:text-white" /></div>
              <p className="mt-1 text-sm text-slate-400">{t(text)}</p>
            </Link>
          ))}
        </div>
      </div>

      {data && data.bots.total === 0 && (
        <EmptyState icon={<Bot className="h-8 w-8" />} title={t("dashboard.noBots")} text={t("dashboard.noBotsText")}
          action={<Link to="/ai/agent" className="btn-primary"><Wand2 className="h-4 w-4" />{t("dashboard.agentCta")}</Link>} />
      )}
    </div>
  );
}
