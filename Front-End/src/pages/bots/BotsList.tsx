import { useQuery, useQueryClient } from "@tanstack/react-query";
import { motion } from "framer-motion";
import { Bot, Camera, Copy, Globe, MessageCircle, MoreHorizontal, Pause, Play, Plus, Search, Send, Trash2 } from "lucide-react";
import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { toast } from "sonner";
import { confirmAction, EmptyState, PageHeader, Skeleton, StatusDot } from "@/components/ui";
import { api } from "@/lib/api";
import { notifyError, useDebounced } from "@/lib/hooks";
import { useLang, useT } from "@/lib/i18n";
import { useSession } from "@/lib/store";
import { cn, timeAgo } from "@/lib/utils";

export const channelIcon: Record<string, any> = { telegram: Send, whatsapp: MessageCircle, instagram: Camera, web: Globe };
const gradients = ["from-brand-500 to-aqua-500", "from-fuchsia-500 to-brand-600", "from-amber-400 to-rose-500", "from-emerald-400 to-cyan-500", "from-sky-400 to-indigo-500"];

export function botGradient(id: string) {
  const n = id.split("").reduce((sum, c) => sum + c.charCodeAt(0), 0);
  return gradients[n % gradients.length];
}

function BotMenu({ bot }: { bot: any }) {
  const t = useT();
  const qc = useQueryClient();
  const navigate = useNavigate();
  const [open, setOpen] = useState(false);
  const run = async (fn: () => Promise<any>, message?: string) => {
    setOpen(false);
    try {
      await fn();
      if (message) toast.success(message);
      qc.invalidateQueries({ queryKey: ["bots"] });
    } catch (e) {
      notifyError(e);
    }
  };
  return (
    <div className="relative" onClick={(e) => e.preventDefault()}>
      <button className="btn-icon btn-ghost" onClick={() => setOpen((v) => !v)}><MoreHorizontal className="h-4 w-4" /></button>
      {open && (
        <>
          <div className="fixed inset-0 z-30" onClick={() => setOpen(false)} />
          <div className="glass-strong absolute right-0 z-40 mt-1 w-48 p-1.5">
            <button className="nav-link w-full" onClick={() => run(async () => {
              const copy = await api.post(`/bots/${bot.id}/duplicate/`);
              navigate(`/bots/${copy.id}`);
            }, t("bots.duplicated"))}><Copy className="h-4 w-4" />{t("bots.duplicate")}</button>
            {bot.status === "active" ? (
              <button className="nav-link w-full" onClick={() => run(() => api.post(`/bots/${bot.id}/pause/`))}><Pause className="h-4 w-4" />{t("bots.pause")}</button>
            ) : bot.published_version_number ? (
              <button className="nav-link w-full" onClick={() => run(() => api.post(`/bots/${bot.id}/resume/`))}><Play className="h-4 w-4" />{t("bots.resume")}</button>
            ) : null}
            <button className="nav-link w-full text-rose-300" onClick={async () => {
              setOpen(false);
              if (await confirmAction(t("common.confirmDelete"))) run(() => api.del(`/bots/${bot.id}/`), t("bots.deleted"));
            }}><Trash2 className="h-4 w-4" />{t("common.delete")}</button>
          </div>
        </>
      )}
    </div>
  );
}

export default function BotsList() {
  const t = useT();
  const lang = useLang();
  const workspaceId = useSession((s) => s.workspaceId);
  const [search, setSearch] = useState("");
  const debounced = useDebounced(search);
  const { data, isLoading } = useQuery({
    queryKey: ["bots", workspaceId, debounced],
    queryFn: () => api.get("/bots/", { search: debounced, page_size: 100 }),
  });
  const bots: any[] = data?.results ?? [];

  return (
    <div>
      <PageHeader title={t("bots.title")} subtitle={t("bots.subtitle")} icon={<Bot className="h-6 w-6" />}
        actions={<Link to="/bots/new" className="btn-primary"><Plus className="h-4 w-4" />{t("bots.create")}</Link>} />
      <div className="relative mb-6 max-w-md">
        <Search className="absolute left-4 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-500" />
        <input className="input pl-11" placeholder={t("bots.search")} value={search} onChange={(e) => setSearch(e.target.value)} />
      </div>
      {isLoading && <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">{[1, 2, 3].map((i) => <Skeleton key={i} className="h-52 rounded-3xl" />)}</div>}
      {!isLoading && bots.length === 0 && (
        <EmptyState icon={<Bot className="h-8 w-8" />} title={t("bots.empty")} text={t("bots.emptyText")}
          action={<Link to="/bots/new" className="btn-primary"><Plus className="h-4 w-4" />{t("bots.create")}</Link>} />
      )}
      <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
        {bots.map((bot, i) => (
          <motion.div key={bot.id} initial={{ opacity: 0, y: 14 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: i * 0.04 }}>
            <Link to={`/bots/${bot.id}`} className="glass glass-shine glass-hover block p-5">
              <div className="flex items-start justify-between gap-3">
                <div className="flex min-w-0 items-center gap-3">
                  <div className={cn("grid h-12 w-12 shrink-0 place-items-center rounded-2xl bg-gradient-to-br text-white shadow-glow", botGradient(bot.id))}>
                    <Bot className="h-6 w-6" />
                  </div>
                  <div className="min-w-0">
                    <div className="truncate font-semibold text-white">{bot.name}</div>
                    <div className="mt-0.5 flex items-center gap-2 text-xs text-slate-400">
                      <StatusDot status={bot.status} /> {t(`bots.status.${bot.status}`)}
                      {bot.published_version_number && <span>· v{bot.published_version_number}</span>}
                    </div>
                  </div>
                </div>
                <BotMenu bot={bot} />
              </div>
              <p className="mt-4 line-clamp-2 min-h-[40px] text-sm text-slate-400">{bot.description || "—"}</p>
              <div className="mt-4 flex items-center justify-between border-t border-white/[0.07] pt-4">
                <div className="flex gap-1.5">
                  {(bot.channels ?? []).map((c: string) => {
                    const Icon = channelIcon[c] || Globe;
                    return <span key={c} className="grid h-7 w-7 place-items-center rounded-lg bg-white/[0.07] text-slate-300" title={c}><Icon className="h-3.5 w-3.5" /></span>;
                  })}
                </div>
                <div className="text-right text-xs text-slate-400">
                  <div><b className="text-white">{bot.contacts_count ?? 0}</b> {t("bots.contacts")} · <b className="text-white">{bot.leads_count ?? 0}</b> {t("bots.leads")}</div>
                  <div className="mt-0.5">{timeAgo(bot.last_activity_at || bot.updated_at, lang)}</div>
                </div>
              </div>
            </Link>
          </motion.div>
        ))}
      </div>
    </div>
  );
}
