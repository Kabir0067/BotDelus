import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Download, Search, ShoppingBag, Target, Undo2, Users } from "lucide-react";
import { useState } from "react";
import { useParams, useSearchParams } from "react-router-dom";
import { toast } from "sonner";
import { Avatar, Badge, confirmAction, EmptyState, Segmented, Skeleton } from "@/components/ui";
import { api, download } from "@/lib/api";
import { notifyError } from "@/lib/hooks";
import { useLang, useT } from "@/lib/i18n";
import { formatDate, formatNumber, timeAgo } from "@/lib/utils";
import { channelIcon } from "./BotsList";

type Tab = "contacts" | "leads" | "orders";

function ContactCell({ contact }: { contact: any }) {
  const Icon = channelIcon[contact?.channel] ?? Users;
  return (
    <div className="flex items-center gap-3">
      <Avatar name={contact?.display_name} size={34} />
      <div className="min-w-0">
        <div className="truncate font-medium text-white">{contact?.display_name || "—"}</div>
        <div className="flex items-center gap-1 text-xs text-slate-500"><Icon className="h-3 w-3" />{contact?.username ? `@${contact.username}` : contact?.channel}</div>
      </div>
    </div>
  );
}

function Table({ head, children }: { head: string[]; children: React.ReactNode }) {
  return (
    <div className="glass overflow-x-auto">
      <table className="w-full min-w-[720px] text-sm">
        <thead><tr className="border-b border-white/[0.08] text-left text-xs uppercase tracking-wider text-slate-500">
          {head.map((h) => <th key={h} className="px-5 py-3 font-medium">{h}</th>)}
        </tr></thead>
        <tbody className="divide-y divide-white/[0.05]">{children}</tbody>
      </table>
    </div>
  );
}

const LEAD_TONES: Record<string, any> = { new: "brand", in_progress: "amber", won: "green", lost: "red" };
const ORDER_TONES: Record<string, any> = { pending: "amber", paid: "green", refunded: "slate", canceled: "red" };

export default function Audience() {
  const t = useT();
  const lang = useLang();
  const { botId = "" } = useParams();
  const qc = useQueryClient();
  const [params, setParams] = useSearchParams();
  const tab = (params.get("tab") as Tab) || "contacts";
  const [search, setSearch] = useState("");
  const { data, isLoading } = useQuery({
    queryKey: [tab, botId], queryFn: () => api.get(`/bots/${botId}/${tab}/`, { page_size: 200 }),
  });
  const rows: any[] = (data?.results ?? []).filter((row: any) => {
    if (!search) return true;
    const c = row.contact ?? row;
    return JSON.stringify([c.display_name, c.username, c.phone, c.email, row.title, row.data]).toLowerCase().includes(search.toLowerCase());
  });
  const refresh = () => qc.invalidateQueries({ queryKey: [tab, botId] });

  const setLeadStatus = async (id: string, status: string) => {
    try {
      await api.patch(`/bots/${botId}/leads/${id}/`, { status });
      refresh();
    } catch (e) {
      notifyError(e);
    }
  };

  const refund = async (id: string) => {
    if (!(await confirmAction(`${t("audience.refund")}?`))) return;
    try {
      await api.post(`/bots/${botId}/orders/${id}/refund/`, {});
      toast.success(t("audience.refunded"));
      refresh();
    } catch (e) {
      notifyError(e);
    }
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-col gap-3 md:flex-row md:items-center md:justify-between">
        <Segmented value={tab} onChange={(v) => setParams({ tab: v })} options={[
          { value: "contacts", label: <span className="flex items-center gap-1.5"><Users className="h-3.5 w-3.5" />{t("audience.contacts")}</span> },
          { value: "leads", label: <span className="flex items-center gap-1.5"><Target className="h-3.5 w-3.5" />{t("audience.leads")}</span> },
          { value: "orders", label: <span className="flex items-center gap-1.5"><ShoppingBag className="h-3.5 w-3.5" />{t("audience.orders")}</span> },
        ]} />
        <div className="flex gap-2">
          <div className="relative">
            <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-500" />
            <input className="input input-sm w-56 pl-9" placeholder={t("common.search")} value={search} onChange={(e) => setSearch(e.target.value)} />
          </div>
          {tab !== "orders" && (
            <button className="btn-glass btn-sm" onClick={() => download(`/bots/${botId}/export/`, `${tab}.csv`, { type: tab }).catch(notifyError)}>
              <Download className="h-3.5 w-3.5" />{t("common.export")}
            </button>
          )}
        </div>
      </div>

      {isLoading && <div className="space-y-2">{[0, 1, 2, 3].map((i) => <Skeleton key={i} className="h-14 rounded-2xl" />)}</div>}
      {!isLoading && !rows.length && <EmptyState icon={<Users className="h-8 w-8" />} title={t("common.empty")} />}

      {!isLoading && !!rows.length && tab === "contacts" && (
        <Table head={[t("common.name"), t("audience.phone"), t("audience.tags"), t("audience.messages"), t("audience.lastSeen")]}>
          {rows.map((c) => (
            <tr key={c.id} className="transition hover:bg-white/[0.03]">
              <td className="px-5 py-3"><ContactCell contact={c} /></td>
              <td className="px-5 py-3 text-slate-300">{c.phone || c.email || "—"}</td>
              <td className="px-5 py-3"><div className="flex flex-wrap gap-1">{(c.tags ?? []).slice(0, 4).map((tag: string) => <Badge key={tag} tone="brand">{tag}</Badge>)}</div></td>
              <td className="px-5 py-3 text-slate-300">{formatNumber(c.messages_count, lang)}</td>
              <td className="px-5 py-3 text-slate-400">{timeAgo(c.last_seen_at, lang)}</td>
            </tr>
          ))}
        </Table>
      )}

      {!isLoading && !!rows.length && tab === "leads" && (
        <Table head={[t("audience.contacts"), t("audience.data"), t("common.status"), t("audience.created")]}>
          {rows.map((lead) => (
            <tr key={lead.id} className="align-top transition hover:bg-white/[0.03]">
              <td className="px-5 py-3"><ContactCell contact={lead.contact} /></td>
              <td className="px-5 py-3">
                <div className="mb-1 font-medium text-white">{lead.title}</div>
                <div className="space-y-0.5 text-xs">
                  {Object.entries(lead.data ?? {}).slice(0, 6).map(([k, v]) => (
                    <div key={k}><span className="text-slate-500">{k}:</span> <span className="text-slate-300">{String(v)}</span></div>
                  ))}
                </div>
              </td>
              <td className="px-5 py-3">
                <select className="input input-sm w-36" value={lead.status} onChange={(e) => setLeadStatus(lead.id, e.target.value)}>
                  {["new", "in_progress", "won", "lost"].map((s) => <option key={s} value={s}>{t(`audience.leadStatus.${s}`)}</option>)}
                </select>
                <Badge tone={LEAD_TONES[lead.status]} className="mt-2">{t(`audience.leadStatus.${lead.status}`)}</Badge>
              </td>
              <td className="px-5 py-3 text-slate-400">{formatDate(lead.created_at, lang)}</td>
            </tr>
          ))}
        </Table>
      )}

      {!isLoading && !!rows.length && tab === "orders" && (
        <Table head={[t("audience.orders"), t("audience.contacts"), t("audience.amount"), t("common.status"), t("audience.created"), ""]}>
          {rows.map((o) => (
            <tr key={o.id} className="transition hover:bg-white/[0.03]">
              <td className="px-5 py-3"><div className="font-medium text-white">{o.title}</div><div className="text-xs text-slate-500">{o.provider}</div></td>
              <td className="px-5 py-3"><ContactCell contact={o.contact} /></td>
              <td className="px-5 py-3 font-semibold text-white">{formatNumber(o.amount, lang)} {o.currency}</td>
              <td className="px-5 py-3"><Badge tone={ORDER_TONES[o.status]}>{t(`audience.orderStatus.${o.status}`)}</Badge></td>
              <td className="px-5 py-3 text-slate-400">{formatDate(o.paid_at || o.created_at, lang)}</td>
              <td className="px-5 py-3 text-right">
                {o.status === "paid" && <button className="btn-ghost btn-sm" onClick={() => refund(o.id)}><Undo2 className="h-3.5 w-3.5" />{t("audience.refund")}</button>}
              </td>
            </tr>
          ))}
        </Table>
      )}
    </div>
  );
}
