import { useQuery, useQueryClient } from "@tanstack/react-query";
import {
  Activity, Bot, Check, Cpu, CreditCard, Download, Mail, MessageSquare, RefreshCw, Search, Send, Shield,
  Sparkles, Users, Wallet, X,
} from "lucide-react";
import { type FormEvent, useState } from "react";
import { Navigate } from "react-router-dom";
import { toast } from "sonner";
import {
  Badge, Card, EmptyState, Field, Modal, PageHeader, Segmented, Skeleton, Spinner, StatCard, Switch,
} from "@/components/ui";
import { api, download, type Paginated } from "@/lib/api";
import { notifyError } from "@/lib/hooks";
import { useLang, useT } from "@/lib/i18n";
import { useSession } from "@/lib/store";
import { formatDate } from "@/lib/utils";

type Tab = "overview" | "payments" | "users" | "workspaces" | "ai" | "emails";

function StatusBadge({ status }: { status: string }) {
  const tone =
    status === "approved" || status === "paid" || status === "sent" || status === "success" || status === "active"
      ? "green"
      : status === "rejected" || status === "failed" || status === "canceled"
        ? "red"
        : status === "review" || status === "under_review" || status === "checking"
          ? "amber"
          : "slate";
  return <Badge tone={tone}>{status}</Badge>;
}

export default function Staff() {
  const user = useSession((s) => s.user);
  const t = useT();
  const lang = useLang();
  const qc = useQueryClient();
  const [tab, setTab] = useState<Tab>("overview");
  const [payFilter, setPayFilter] = useState<"pending" | "all">("pending");
  const [userSearch, setUserSearch] = useState("");
  const [wsSearch, setWsSearch] = useState("");

  // Modals / testers state
  const [rejectTarget, setRejectTarget] = useState<{ kind: "topup" | "invoice"; id: string; label: string } | null>(null);
  const [rejectNote, setRejectNote] = useState("");
  const [planTarget, setPlanTarget] = useState<{ id: string; name: string; current: string } | null>(null);
  const [planForm, setPlanForm] = useState({ plan: "pro", days: "30", note: "" });
  const [aiForm, setAiForm] = useState({ prompt: "Say hello in Tajik, Russian and English.", provider: "", strategy: "quality" });
  const [aiResult, setAiResult] = useState<any>(null);
  const [emailForm, setEmailForm] = useState({ to: user?.email || "", language: lang });
  const [busyKey, setBusyKey] = useState<string | null>(null);

  if (user && !user.is_staff) return <Navigate to="/dashboard" replace />;

  const { data: stats } = useQuery({ queryKey: ["staff-stats"], queryFn: () => api.get("/staff/stats/") });
  const { data: health } = useQuery({ queryKey: ["staff-ai-health"], queryFn: () => api.get("/staff/ai/health/") });
  const { data: topups } = useQuery<Paginated<any>>({
    queryKey: ["staff-topups", payFilter],
    queryFn: () => api.get("/staff/wallet/topups/", payFilter === "pending" ? { status: "review" } : undefined),
    enabled: tab === "payments" || tab === "overview",
  });
  const { data: invoices } = useQuery<Paginated<any>>({
    queryKey: ["staff-invoices", payFilter],
    queryFn: () => api.get("/staff/invoices/", payFilter === "pending" ? { status: "under_review" } : undefined),
    enabled: tab === "payments" || tab === "overview",
  });
  const { data: usersPage } = useQuery<Paginated<any>>({
    queryKey: ["staff-users", userSearch],
    queryFn: () => api.get("/staff/users/", userSearch ? { search: userSearch } : undefined),
    enabled: tab === "users",
  });
  const { data: workspacesPage } = useQuery<Paginated<any>>({
    queryKey: ["staff-workspaces", wsSearch],
    queryFn: () => api.get("/staff/workspaces/", wsSearch ? { search: wsSearch } : undefined),
    enabled: tab === "workspaces",
  });
  const { data: models } = useQuery<any[]>({
    queryKey: ["staff-ai-models"],
    queryFn: () => api.get("/staff/ai/models/"),
    enabled: tab === "ai",
  });
  const { data: emailLogs } = useQuery<Paginated<any>>({
    queryKey: ["staff-emails"],
    queryFn: () => api.get("/staff/emails/"),
    enabled: tab === "emails",
  });

  const refreshPayments = () => {
    qc.invalidateQueries({ queryKey: ["staff-topups"] });
    qc.invalidateQueries({ queryKey: ["staff-invoices"] });
  };

  const reviewPayment = async (kind: "topup" | "invoice", id: string, action: "approve" | "reject", text = "") => {
    setBusyKey(`${kind}-${id}`);
    try {
      const url = kind === "topup" ? `/staff/wallet/topups/${id}/review/` : `/staff/invoices/${id}/review/`;
      const payload = kind === "topup" ? { action, reason: text } : { action, note: text };
      await api.post(url, payload);
      toast.success(t("common.saved"));
      setRejectTarget(null);
      setRejectNote("");
      refreshPayments();
    } catch (e) {
      notifyError(e);
    } finally {
      setBusyKey(null);
    }
  };

  const patchUser = async (id: string, patch: Record<string, any>) => {
    setBusyKey(`user-${id}`);
    try {
      await api.patch(`/staff/users/${id}/`, patch);
      qc.invalidateQueries({ queryKey: ["staff-users"] });
      toast.success(t("common.saved"));
    } catch (e) {
      notifyError(e);
    } finally {
      setBusyKey(null);
    }
  };

  const submitPlan = async (e: FormEvent) => {
    e.preventDefault();
    if (!planTarget) return;
    setBusyKey(`plan-${planTarget.id}`);
    try {
      await api.post(`/staff/workspaces/${planTarget.id}/plan/`, {
        plan: planForm.plan,
        days: planForm.days ? Number(planForm.days) : null,
        note: planForm.note,
      });
      qc.invalidateQueries({ queryKey: ["staff-workspaces"] });
      toast.success(t("common.saved"));
      setPlanTarget(null);
    } catch (err) {
      notifyError(err);
    } finally {
      setBusyKey(null);
    }
  };

  const toggleModel = async (pk: string, is_enabled: boolean) => {
    try {
      await api.patch(`/staff/ai/models/${pk}/`, { is_enabled });
      qc.invalidateQueries({ queryKey: ["staff-ai-models"] });
      qc.invalidateQueries({ queryKey: ["staff-ai-health"] });
    } catch (e) {
      notifyError(e);
    }
  };

  const syncModels = async () => {
    setBusyKey("sync-models");
    try {
      await api.post("/staff/ai/models/sync/");
      qc.invalidateQueries({ queryKey: ["staff-ai-models"] });
      qc.invalidateQueries({ queryKey: ["staff-ai-health"] });
      toast.success(t("common.done"));
    } catch (e) {
      notifyError(e);
    } finally {
      setBusyKey(null);
    }
  };

  const runAiTest = async (e: FormEvent) => {
    e.preventDefault();
    setBusyKey("ai-test");
    try {
      const body: Record<string, any> = { prompt: aiForm.prompt, strategy: aiForm.strategy };
      if (aiForm.provider) body.provider = aiForm.provider;
      const res = await api.post("/staff/ai/test/", body);
      setAiResult(res);
    } catch (err) {
      notifyError(err);
    } finally {
      setBusyKey(null);
    }
  };

  const sendTestMail = async (e: FormEvent) => {
    e.preventDefault();
    setBusyKey("email-test");
    try {
      const res = await api.post("/staff/emails/test/", emailForm);
      if (res.ok) toast.success(t("common.done"));
      else toast.error(res.error || t("common.error"));
      qc.invalidateQueries({ queryKey: ["staff-emails"] });
    } catch (err) {
      notifyError(err);
    } finally {
      setBusyKey(null);
    }
  };

  const pendingPayments = (topups?.count ?? 0) + (invoices?.count ?? 0);

  return (
    <div className="space-y-6">
      <PageHeader
        icon={<Shield className="h-6 w-6" />}
        title={t("staff.title")}
        subtitle={t("staff.subtitle")}
        actions={
          pendingPayments > 0 && tab !== "payments" ? (
            <button className="btn-primary btn-sm" onClick={() => setTab("payments")}>
              <Wallet className="h-4 w-4" />{t("staff.tabPayments")} ({pendingPayments})
            </button>
          ) : null
        }
      />

      <Segmented
        value={tab}
        onChange={setTab}
        options={[
          { value: "overview", label: <span className="flex items-center gap-1.5"><Activity className="h-3.5 w-3.5" />{t("staff.tabOverview")}</span> },
          { value: "payments", label: <span className="flex items-center gap-1.5"><CreditCard className="h-3.5 w-3.5" />{t("staff.tabPayments")}</span> },
          { value: "users", label: <span className="flex items-center gap-1.5"><Users className="h-3.5 w-3.5" />{t("staff.tabUsers")}</span> },
          { value: "workspaces", label: <span className="flex items-center gap-1.5"><Bot className="h-3.5 w-3.5" />{t("staff.tabWorkspaces")}</span> },
          { value: "ai", label: <span className="flex items-center gap-1.5"><Cpu className="h-3.5 w-3.5" />{t("staff.tabAi")}</span> },
          { value: "emails", label: <span className="flex items-center gap-1.5"><Mail className="h-3.5 w-3.5" />{t("staff.tabEmails")}</span> },
        ]}
      />

      {tab === "overview" && (
        <div className="space-y-6">
          {!stats ? <Skeleton className="h-32 rounded-3xl" /> : (
            <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
              <StatCard label={t("staff.users")} value={stats.users?.total ?? 0} icon={<Users className="h-4 w-4" />} accent="brand" />
              <StatCard label={t("staff.bots")} value={`${stats.bots?.active ?? 0} / ${stats.bots?.total ?? 0}`} icon={<Bot className="h-4 w-4" />} accent="aqua" />
              <StatCard label={t("staff.messages24h")} value={stats.messages_24h ?? 0} icon={<MessageSquare className="h-4 w-4" />} accent="green" />
              <StatCard label={t("staff.ai24h")} value={`${stats.ai_24h?.requests ?? 0} (${stats.ai_24h?.failed ?? 0} ${t("staff.failed")})`} icon={<Sparkles className="h-4 w-4" />} accent="pink" />
            </div>
          )}

          <div className="grid gap-6 lg:grid-cols-2">
            <Card>
              <h3 className="mb-4 text-base font-semibold text-white">{t("staff.providers")}</h3>
              {!health ? <Skeleton className="h-28" /> : (
                <div className="space-y-3">
                  {(health.providers ?? []).map((p: any) => (
                    <div key={p.provider} className="flex items-center justify-between rounded-2xl border border-white/10 bg-white/[0.03] px-4 py-3">
                      <div>
                        <div className="font-mono text-sm font-semibold uppercase text-white">{p.provider}</div>
                        <div className="text-xs text-slate-400">keys: {p.keys} · cooling: {p.keys_cooling_down}</div>
                      </div>
                      <Badge tone={p.configured && p.keys_cooling_down < p.keys ? "green" : p.configured ? "amber" : "red"}>
                        {p.configured && p.keys_cooling_down < p.keys ? t("staff.healthy") : p.configured ? t("staff.cooling") : t("common.disabled")}
                      </Badge>
                    </div>
                  ))}
                </div>
              )}
            </Card>

            <Card>
              <h3 className="mb-4 text-base font-semibold text-white">{t("staff.fallbackOrder")}</h3>
              {!health ? <Skeleton className="h-28" /> : (
                <div className="max-h-64 space-y-2 overflow-y-auto pr-1">
                  {(health.fallback_order ?? []).slice(0, 12).map((m: any, i: number) => (
                    <div key={`${m.provider}-${m.model}`} className="flex items-center justify-between rounded-xl bg-white/[0.03] px-3 py-2 text-xs">
                      <span className="flex items-center gap-2 truncate">
                        <span className="font-mono text-slate-500">#{i + 1}</span>
                        <Badge tone="brand">{m.provider}</Badge>
                        <span className="truncate font-mono text-slate-200">{m.model}</span>
                      </span>
                      <span className="font-mono font-semibold text-aqua-300">{m.score}</span>
                    </div>
                  ))}
                </div>
              )}
            </Card>
          </div>
        </div>
      )}

      {tab === "payments" && (
        <div className="space-y-6">
          <Segmented
            value={payFilter}
            onChange={setPayFilter}
            options={[
              { value: "pending", label: t("staff.pendingOnly") },
              { value: "all", label: t("staff.allStatuses") },
            ]}
          />

          <div className="grid gap-6 lg:grid-cols-2">
            <Card>
              <h3 className="mb-4 text-base font-semibold text-white">{t("staff.walletTopups")}</h3>
              {!topups ? <Skeleton className="h-28" /> : topups.results.length === 0 ? (
                <EmptyState icon={<Wallet className="h-6 w-6" />} title={t("staff.noPending")} />
              ) : (
                <div className="space-y-3">
                  {topups.results.map((item: any) => (
                    <div key={item.id} className="rounded-2xl border border-white/10 bg-white/[0.03] p-4">
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <div>
                          <div className="font-semibold text-white">#{item.number} · {item.amount}</div>
                          <div className="text-xs text-slate-400">{item.user_email} · {formatDate(item.created_at, lang)}</div>
                        </div>
                        <StatusBadge status={item.status} />
                      </div>
                      {item.ai?.reasons?.length > 0 && (
                        <div className="mt-2 text-xs text-amber-200">{item.ai.reasons.join(" · ")}</div>
                      )}
                      {item.reject_reason && <div className="mt-1 text-xs text-rose-300">{item.reject_reason}</div>}
                      <div className="mt-3 flex flex-wrap gap-2">
                        {item.has_receipt && (
                          <button className="btn-glass btn-sm" onClick={() => download(`/staff/wallet/topups/${item.id}/receipt/`, `topup-${item.number}.jpg`)}>
                            <Download className="h-3.5 w-3.5" />{t("staff.viewReceipt")}
                          </button>
                        )}
                        {(item.status === "review" || item.status === "checking") && (
                          <>
                            <button className="btn-primary btn-sm" disabled={busyKey === `topup-${item.id}`}
                              onClick={() => reviewPayment("topup", item.id, "approve")}>
                              <Check className="h-3.5 w-3.5" />{t("staff.approve")}
                            </button>
                            <button className="btn-danger btn-sm" disabled={busyKey === `topup-${item.id}`}
                              onClick={() => setRejectTarget({ kind: "topup", id: item.id, label: `#${item.number}` })}>
                              <X className="h-3.5 w-3.5" />{t("staff.reject")}
                            </button>
                          </>
                        )}
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </Card>

            <Card>
              <h3 className="mb-4 text-base font-semibold text-white">{t("staff.planInvoices")}</h3>
              {!invoices ? <Skeleton className="h-28" /> : invoices.results.length === 0 ? (
                <EmptyState icon={<CreditCard className="h-6 w-6" />} title={t("staff.noPending")} />
              ) : (
                <div className="space-y-3">
                  {invoices.results.map((inv: any) => (
                    <div key={inv.id} className="rounded-2xl border border-white/10 bg-white/[0.03] p-4">
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <div>
                          <div className="font-semibold text-white">{inv.number} · {inv.plan} ({inv.months}m) · {inv.amount} {inv.currency}</div>
                          <div className="text-xs text-slate-400">{inv.workspace_name} · {formatDate(inv.created_at, lang)}</div>
                        </div>
                        <StatusBadge status={inv.status} />
                      </div>
                      {inv.review_note && <div className="mt-1 text-xs text-slate-300">{inv.review_note}</div>}
                      <div className="mt-3 flex flex-wrap gap-2">
                        {inv.has_receipt && (
                          <button className="btn-glass btn-sm" onClick={() => download(`/staff/invoices/${inv.id}/receipt/`, `${inv.number}.jpg`)}>
                            <Download className="h-3.5 w-3.5" />{t("staff.viewReceipt")}
                          </button>
                        )}
                        {(inv.status === "under_review" || inv.status === "pending") && (
                          <>
                            <button className="btn-primary btn-sm" disabled={busyKey === `invoice-${inv.id}`}
                              onClick={() => reviewPayment("invoice", inv.id, "approve")}>
                              <Check className="h-3.5 w-3.5" />{t("staff.approve")}
                            </button>
                            <button className="btn-danger btn-sm" disabled={busyKey === `invoice-${inv.id}`}
                              onClick={() => setRejectTarget({ kind: "invoice", id: inv.id, label: inv.number })}>
                              <X className="h-3.5 w-3.5" />{t("staff.reject")}
                            </button>
                          </>
                        )}
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </Card>
          </div>
        </div>
      )}

      {tab === "users" && (
        <Card>
          <div className="mb-4 flex items-center gap-3">
            <div className="relative flex-1 max-w-sm">
              <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-500" />
              <input className="input input-sm pl-9" value={userSearch} onChange={(e) => setUserSearch(e.target.value)} placeholder={t("common.search")} />
            </div>
          </div>
          {!usersPage ? <Skeleton className="h-40" /> : (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-sm">
                <thead className="border-b border-white/10 text-xs uppercase text-slate-400">
                  <tr>
                    <th className="py-2 pr-4">{t("staff.email")}</th>
                    <th className="py-2 pr-4">{t("common.name")}</th>
                    <th className="py-2 pr-4">{t("common.language")}</th>
                    <th className="py-2 pr-4">{t("staff.active")}</th>
                    <th className="py-2">{t("staff.staffRole")}</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-white/[0.06]">
                  {usersPage.results.map((u: any) => (
                    <tr key={u.id}>
                      <td className="py-3 pr-4 font-mono text-xs text-white">{u.email}</td>
                      <td className="py-3 pr-4 text-slate-300">{[u.first_name, u.last_name].filter(Boolean).join(" ") || "—"}</td>
                      <td className="py-3 pr-4"><Badge>{u.language}</Badge></td>
                      <td className="py-3 pr-4">
                        <Switch checked={u.is_active} disabled={u.id === user?.id || busyKey === `user-${u.id}`}
                          onChange={(val) => patchUser(u.id, { is_active: val })} />
                      </td>
                      <td className="py-3">
                        <Switch checked={u.is_staff} disabled={u.id === user?.id || busyKey === `user-${u.id}`}
                          onChange={(val) => patchUser(u.id, { is_staff: val })} />
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </Card>
      )}

      {tab === "workspaces" && (
        <Card>
          <div className="mb-4 flex items-center gap-3">
            <div className="relative flex-1 max-w-sm">
              <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-500" />
              <input className="input input-sm pl-9" value={wsSearch} onChange={(e) => setWsSearch(e.target.value)} placeholder={t("common.search")} />
            </div>
          </div>
          {!workspacesPage ? <Skeleton className="h-40" /> : (
            <div className="space-y-2">
              {workspacesPage.results.map((ws: any) => (
                <div key={ws.id} className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-white/10 bg-white/[0.03] px-4 py-3">
                  <div>
                    <div className="font-semibold text-white">{ws.name}</div>
                    <div className="text-xs text-slate-400">{ws.owner_email} · {ws.bots_count} bots</div>
                  </div>
                  <div className="flex items-center gap-2">
                    <Badge tone="brand">{ws.plan || "free"}</Badge>
                    <button className="btn-glass btn-sm" onClick={() => {
                      setPlanTarget({ id: ws.id, name: ws.name, current: ws.plan || "free" });
                      setPlanForm({ plan: ws.plan || "pro", days: "30", note: "" });
                    }}>{t("staff.setPlan")}</button>
                  </div>
                </div>
              ))}
            </div>
          )}
        </Card>
      )}

      {tab === "ai" && (
        <div className="space-y-6">
          <Card>
            <h3 className="mb-4 text-base font-semibold text-white">{t("staff.testAi")}</h3>
            <form onSubmit={runAiTest} className="space-y-3">
              <div className="grid gap-3 md:grid-cols-[1fr_160px_160px]">
                <input className="input input-sm" value={aiForm.prompt} onChange={(e) => setAiForm({ ...aiForm, prompt: e.target.value })} placeholder={t("staff.testPrompt")} />
                <select className="input input-sm" value={aiForm.provider} onChange={(e) => setAiForm({ ...aiForm, provider: e.target.value })}>
                  <option value="">{t("common.all")}</option>
                  <option value="groq">Groq</option>
                  <option value="openrouter">OpenRouter</option>
                  <option value="gemini">Gemini</option>
                </select>
                <select className="input input-sm" value={aiForm.strategy} onChange={(e) => setAiForm({ ...aiForm, strategy: e.target.value })}>
                  <option value="quality">quality</option>
                  <option value="fast">fast</option>
                </select>
              </div>
              <button className="btn-primary btn-sm" disabled={busyKey === "ai-test"}>
                {busyKey === "ai-test" ? <Spinner /> : <Sparkles className="h-3.5 w-3.5" />}{t("staff.runTest")}
              </button>
            </form>
            {aiResult && (
              <div className="mt-4 rounded-2xl border border-white/10 bg-white/[0.03] p-4 text-sm">
                <div className="mb-2 flex flex-wrap items-center gap-2">
                  <Badge tone={aiResult.ok ? "green" : "red"}>{aiResult.ok ? aiResult.provider : aiResult.reason}</Badge>
                  {aiResult.model && <span className="font-mono text-xs text-slate-300">{aiResult.model}</span>}
                  {aiResult.latency_ms && <Badge tone="aqua">{t("staff.latency", { ms: aiResult.latency_ms })}</Badge>}
                  {aiResult.attempts && <Badge>{t("staff.attempts", { n: aiResult.attempts })}</Badge>}
                </div>
                {aiResult.text && <p className="whitespace-pre-line text-slate-200">{aiResult.text}</p>}
              </div>
            )}
          </Card>

          <Card>
            <div className="mb-4 flex items-center justify-between">
              <h3 className="text-base font-semibold text-white">{t("staff.tabAi")}</h3>
              <button className="btn-glass btn-sm" disabled={busyKey === "sync-models"} onClick={syncModels}>
                {busyKey === "sync-models" ? <Spinner /> : <RefreshCw className="h-3.5 w-3.5" />}{t("staff.syncModels")}
              </button>
            </div>
            {!models ? <Skeleton className="h-40" /> : (
              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead className="border-b border-white/10 uppercase text-slate-400">
                    <tr>
                      <th className="py-2 pr-3">{t("staff.provider")}</th>
                      <th className="py-2 pr-3">{t("staff.modelName")}</th>
                      <th className="py-2 pr-3">{t("staff.score")}</th>
                      <th className="py-2 pr-3">{t("staff.enabled")}</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-white/[0.06]">
                    {models.map((m) => (
                      <tr key={m.id}>
                        <td className="py-2.5 pr-3"><Badge tone="brand">{m.provider}</Badge></td>
                        <td className="py-2.5 pr-3 font-mono text-slate-200">
                          {m.model_id}
                          {m.cooling_down && <Badge tone="amber" className="ml-2">{t("staff.cooling")}</Badge>}
                        </td>
                        <td className="py-2.5 pr-3 font-mono text-aqua-300">{m.score}</td>
                        <td className="py-2.5">
                          <Switch checked={m.is_enabled} onChange={(val) => toggleModel(m.id, val)} />
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </Card>
        </div>
      )}

      {tab === "emails" && (
        <div className="space-y-6">
          <Card>
            <h3 className="mb-4 text-base font-semibold text-white">{t("staff.testEmail")}</h3>
            <form onSubmit={sendTestMail} className="flex flex-wrap items-end gap-3">
              <Field label={t("staff.toEmail")} className="min-w-[240px] flex-1">
                <input className="input input-sm" type="email" required value={emailForm.to}
                  onChange={(e) => setEmailForm({ ...emailForm, to: e.target.value })} />
              </Field>
              <Field label={t("common.language")}>
                <select className="input input-sm" value={emailForm.language}
                  onChange={(e) => setEmailForm({ ...emailForm, language: e.target.value as any })}>
                  <option value="tg">{t("lang.tg")}</option>
                  <option value="ru">{t("lang.ru")}</option>
                  <option value="en">{t("lang.en")}</option>
                </select>
              </Field>
              <button className="btn-primary btn-sm h-10" disabled={busyKey === "email-test"}>
                {busyKey === "email-test" ? <Spinner /> : <Send className="h-3.5 w-3.5" />}{t("staff.sendTestEmail")}
              </button>
            </form>
          </Card>

          <Card>
            {!emailLogs ? <Skeleton className="h-40" /> : (
              <div className="space-y-2">
                {emailLogs.results.map((log: any) => (
                  <div key={log.id} className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-white/10 bg-white/[0.03] px-4 py-2.5 text-xs">
                    <div>
                      <div className="font-medium text-white">{log.to_email} · {log.subject}</div>
                      <div className="text-slate-400">{log.provider} · {formatDate(log.created_at, lang)}</div>
                      {log.error && <div className="text-rose-300">{log.error}</div>}
                    </div>
                    <StatusBadge status={log.status} />
                  </div>
                ))}
              </div>
            )}
          </Card>
        </div>
      )}

      <Modal open={!!rejectTarget} onClose={() => setRejectTarget(null)} title={`${t("staff.reject")} ${rejectTarget?.label ?? ""}`}>
        <div className="space-y-4">
          <Field label={t("staff.rejectReason")}>
            <textarea className="input min-h-[90px]" value={rejectNote} onChange={(e) => setRejectNote(e.target.value)} />
          </Field>
          <div className="flex justify-end gap-2">
            <button className="btn-glass btn-sm" onClick={() => setRejectTarget(null)}>{t("common.cancel")}</button>
            <button className="btn-danger btn-sm" onClick={() => rejectTarget && reviewPayment(rejectTarget.kind, rejectTarget.id, "reject", rejectNote)}>
              {t("staff.reject")}
            </button>
          </div>
        </div>
      </Modal>

      <Modal open={!!planTarget} onClose={() => setPlanTarget(null)} title={`${t("staff.setPlan")} · ${planTarget?.name ?? ""}`}>
        <form onSubmit={submitPlan} className="space-y-4">
          <Field label={t("staff.plan")}>
            <select className="input" value={planForm.plan} onChange={(e) => setPlanForm({ ...planForm, plan: e.target.value })}>
              <option value="free">free</option>
              <option value="pro">pro</option>
              <option value="business">business</option>
            </select>
          </Field>
          <Field label={t("staff.days")}>
            <input className="input" type="number" min={1} max={3650} value={planForm.days}
              onChange={(e) => setPlanForm({ ...planForm, days: e.target.value })} />
          </Field>
          <Field label={t("staff.note")}>
            <input className="input" value={planForm.note} onChange={(e) => setPlanForm({ ...planForm, note: e.target.value })} />
          </Field>
          <div className="flex justify-end gap-2">
            <button type="button" className="btn-glass btn-sm" onClick={() => setPlanTarget(null)}>{t("common.cancel")}</button>
            <button className="btn-primary btn-sm" disabled={busyKey === `plan-${planTarget?.id}`}>{t("common.save")}</button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
