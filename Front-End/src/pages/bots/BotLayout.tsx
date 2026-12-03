import { useQueryClient } from "@tanstack/react-query";
import {
  BarChart3, BookOpen, Bot, Brain, ChevronDown, ChevronLeft, FlaskConical, MoreHorizontal, Inbox, LayoutGrid, Megaphone, Radio, Rocket, Settings, Sparkles,
  Users, Workflow, Zap,
} from "lucide-react";
import { Suspense, useState } from "react";
import { Link, NavLink, Outlet, useLocation, useNavigate, useOutletContext, useParams } from "react-router-dom";
import { toast } from "sonner";
import { Modal, PageLoader, Skeleton, Spinner, StatusDot } from "@/components/ui";
import { api, ApiError } from "@/lib/api";
import { notifyError, useBot } from "@/lib/hooks";
import { useT } from "@/lib/i18n";
import { cn } from "@/lib/utils";
import { botGradient } from "./BotsList";

export interface BotContext {
  bot: any;
  refetch: () => void;
}

export const useBotContext = () => useOutletContext<BotContext>();

const TABS = [
  { to: "", icon: LayoutGrid, label: "bot.overview", end: true },
  { to: "builder", icon: Workflow, label: "bot.builder" },
  { to: "playground", icon: FlaskConical, label: "bot.playground" },
  { to: "knowledge", icon: BookOpen, label: "bot.knowledge" },
  { to: "channels", icon: Radio, label: "bot.channels" },
  { to: "ai", icon: Brain, label: "bot.ai" },
  { to: "inbox", icon: Inbox, label: "bot.inbox" },
  { to: "audience", icon: Users, label: "bot.audience" },
  { to: "broadcasts", icon: Megaphone, label: "bot.broadcasts" },
  { to: "automations", icon: Zap, label: "bot.automations" },
  { to: "analytics", icon: BarChart3, label: "bot.analytics" },
  { to: "settings", icon: Settings, label: "bot.settings" },
];

const PRIMARY_TABS = 8;

/** Main sections are always visible; rarely used ones live in a "More" menu so nothing is cut off. */
function BotTabs() {
  const t = useT();
  const location = useLocation();
  const [open, setOpen] = useState(false);
  const primary = TABS.slice(0, PRIMARY_TABS);
  const extra = TABS.slice(PRIMARY_TABS);
  const activeExtra = extra.find((tab) => location.pathname.split("/")[3] === tab.to);
  return (
    <div className="glass relative mb-6 flex items-center gap-1 rounded-2xl p-1.5">
      <div className="scrollbar-none flex min-w-0 flex-1 gap-1 overflow-x-auto">
        {primary.map(({ to, icon: Icon, label, end }) => (
          <NavLink key={label} to={to} end={end} className={({ isActive }) => cn("tab flex shrink-0 items-center gap-2", isActive && "active")}>
            <Icon className="h-4 w-4" /> {t(label)}
          </NavLink>
        ))}
      </div>
      <div className="relative shrink-0">
        <button type="button" onClick={() => setOpen((v) => !v)} className={cn("tab flex items-center gap-2", activeExtra && "active")}>
          {activeExtra ? <><activeExtra.icon className="h-4 w-4" />{t(activeExtra.label)}</> : <><MoreHorizontal className="h-4 w-4" />{t("bot.more")}</>}
          <ChevronDown className={cn("h-3.5 w-3.5 transition", open && "rotate-180")} />
        </button>
        {open && (
          <>
            <div className="fixed inset-0 z-30" onClick={() => setOpen(false)} />
            <div className="glass-strong absolute right-0 z-40 mt-2 w-56 p-1.5">
              {extra.map(({ to, icon: Icon, label }) => (
                <NavLink key={label} to={to} onClick={() => setOpen(false)}
                  className={({ isActive }) => cn("nav-link", isActive && "active")}>
                  <Icon className="h-4 w-4" />{t(label)}
                </NavLink>
              ))}
            </div>
          </>
        )}
      </div>
    </div>
  );
}

export function usePublish(botId: string, refetch: () => void) {
  const t = useT();
  const qc = useQueryClient();
  const [busy, setBusy] = useState(false);
  const [issues, setIssues] = useState<any[] | null>(null);
  const publish = async () => {
    setBusy(true);
    try {
      const res = await api.post(`/bots/${botId}/publish/`, {});
      toast.success(t("bot.published"));
      if (res.webhook?.telegram_connected && res.webhook?.ok === false) toast.warning(t("bot.webhookWarning", { error: res.webhook.error }));
      refetch();
      qc.invalidateQueries({ queryKey: ["bots"] });
    } catch (e) {
      if (e instanceof ApiError && e.data?.validation) setIssues(e.data.validation.errors);
      else notifyError(e);
    } finally {
      setBusy(false);
    }
  };
  return { publish, busy, issues, closeIssues: () => setIssues(null) };
}

export default function BotLayout() {
  const t = useT();
  const { botId = "" } = useParams();
  const navigate = useNavigate();
  const { data: bot, isLoading, refetch, error } = useBot(botId);
  const { publish, busy, issues, closeIssues } = usePublish(botId, refetch);

  if (error) {
    return <div className="glass p-10 text-center text-slate-300">{(error as Error).message}
      <div className="mt-4"><Link to="/bots" className="btn-glass">{t("common.back")}</Link></div></div>;
  }

  return (
    <div>
      <div className="mb-5 flex flex-col gap-4 lg:flex-row lg:items-center lg:justify-between">
        <div className="flex items-center gap-4">
          <Link to="/bots" className="btn-icon btn-glass"><ChevronLeft className="h-5 w-5" /></Link>
          {isLoading || !bot ? <Skeleton className="h-12 w-64" /> : (
            <>
              <div className={cn("grid h-12 w-12 place-items-center rounded-2xl bg-gradient-to-br text-white shadow-glow", botGradient(bot.id))}><Bot className="h-6 w-6" /></div>
              <div>
                <h1 className="text-xl font-bold text-white md:text-2xl">{bot.name}</h1>
                <div className="mt-0.5 flex items-center gap-2 text-sm text-slate-400">
                  <StatusDot status={bot.status} /> {t(`bots.status.${bot.status}`)}
                  <span>· {bot.published_version_number ? t("bot.version", { n: bot.published_version_number }) : t("bot.notPublished")}</span>
                </div>
              </div>
            </>
          )}
        </div>
        <div className="flex items-center gap-2">
          <Link to={`/ai/agent?bot=${botId}`} className="btn-glass text-brand-100"><Sparkles className="h-4 w-4 text-brand-300" /><span className="hidden sm:inline">{t("bot.improveWithAgent")}</span></Link>
          {bot?.telegram?.link && <a href={bot.telegram.link} target="_blank" rel="noreferrer" className="btn-glass hidden md:inline-flex">{t("bot.openInTelegram")}</a>}
          <button className="btn-primary" onClick={publish} disabled={busy || !bot}>
            {busy ? <Spinner /> : <Rocket className="h-4 w-4" />} {busy ? t("bot.publishing") : t("bot.publish")}
          </button>
        </div>
      </div>

      <BotTabs />

      {bot ? <Suspense fallback={<PageLoader />}><Outlet context={{ bot, refetch } satisfies BotContext} /></Suspense> : <Skeleton className="h-96 rounded-3xl" />}

      <Modal open={!!issues} onClose={closeIssues} title={t("bot.fixErrors")}
        footer={<button className="btn-primary" onClick={() => { closeIssues(); navigate(`/bots/${botId}/builder`); }}>{t("bot.builder")}</button>}>
        <ul className="space-y-2">
          {(issues ?? []).map((issue, i) => (
            <li key={i} className="rounded-2xl border border-rose-400/20 bg-rose-500/10 px-4 py-3 text-sm text-rose-100">{issue.message}</li>
          ))}
        </ul>
      </Modal>
    </div>
  );
}
