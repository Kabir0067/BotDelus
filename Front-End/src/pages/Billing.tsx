import { useQuery, useQueryClient } from "@tanstack/react-query";
import { motion } from "framer-motion";
import { Check, CreditCard, Crown, ExternalLink, FileText, Landmark, Upload, Wallet as WalletIcon, X, Zap } from "lucide-react";
import { useState } from "react";
import { toast } from "sonner";
import { Badge, Card, Modal, PageHeader, Segmented, Spinner } from "@/components/ui";
import { api } from "@/lib/api";
import { notifyError, useSubscription } from "@/lib/hooks";
import { plural, useLang, useT } from "@/lib/i18n";
import { cn, formatDate, formatNumber } from "@/lib/utils";

const STATUS_TONE: Record<string, any> = { pending: "amber", under_review: "aqua", paid: "green", rejected: "red", canceled: "slate" };

function UsageBar({ label, used, limit }: { label: string; used: number; limit: number }) {
  const lang = useLang();
  const pct = limit ? Math.min(100, (used / limit) * 100) : 0;
  return (
    <div>
      <div className="mb-1.5 flex justify-between text-sm"><span className="text-slate-300">{label}</span>
        <span className="text-slate-400">{formatNumber(used, lang)} / {formatNumber(limit, lang)}</span></div>
      <div className="h-2 overflow-hidden rounded-full bg-white/10">
        <motion.div className={cn("h-full rounded-full bg-gradient-to-r", pct > 90 ? "from-rose-500 to-amber-400" : "from-brand-500 to-aqua-400")}
          initial={{ width: 0 }} animate={{ width: `${pct}%` }} transition={{ duration: 0.8 }} />
      </div>
    </div>
  );
}

function Checkout({ plan, methods, onClose }: { plan: any; methods: any; onClose: () => void }) {
  const t = useT();
  const lang = useLang();
  const qc = useQueryClient();
  const [months, setMonths] = useState("1");
  const { data: wallet } = useQuery({ queryKey: ["wallet"], queryFn: () => api.get("/wallet/") });
  const [provider, setProvider] = useState<string>("wallet");
  const [busy, setBusy] = useState(false);
  const discount = Number(methods?.discounts?.[months] ?? 0);
  const total = Number(plan.price_monthly) * Number(months) * (1 - discount / 100);

  const pay = async () => {
    setBusy(true);
    try {
      const invoice = await api.post("/billing/checkout/", { plan: plan.code, months: Number(months), provider });
      qc.invalidateQueries({ queryKey: ["invoices"] });
      if (invoice.checkout_url) window.location.href = invoice.checkout_url;
      else if (invoice.status === "paid") { toast.success(t("billing.paidFromBalance")); qc.invalidateQueries({ queryKey: ["wallet"] }); qc.invalidateQueries({ queryKey: ["subscription"] }); onClose(); }
      else { toast.success(`${invoice.number} ✓`); onClose(); }
    } catch (e) {
      notifyError(e);
    } finally {
      setBusy(false);
    }
  };

  return (
    <Modal open onClose={onClose} title={`BotDelus ${plan.name}`}>
      <div className="space-y-5">
        <div>
          <span className="field-label">{t("billing.months")}</span>
          <Segmented value={months} onChange={setMonths} options={["1", "3", "6", "12"].map((m) => ({
            value: m, label: <span className="flex items-center gap-1">{t("billing.monthsN", { n: m })}{methods?.discounts?.[m] ? <span className="text-emerald-300">{t("billing.discount", { n: methods.discounts[m] })}</span> : null}</span>,
          }))} />
        </div>
        <div>
          <span className="field-label">{t("billing.provider")}</span>
          <div className="grid gap-2 sm:grid-cols-2">
            {[{ v: "wallet", icon: WalletIcon, label: `${t("billing.walletPay")} · ${wallet?.balance ?? "…"} ${wallet?.currency ?? ""}`, on: true },
              { v: "manual", icon: Landmark, label: t("billing.manual"), on: methods?.manual?.enabled !== false },
              { v: "stripe", icon: CreditCard, label: t("billing.stripe"), on: !!methods?.stripe?.enabled }].filter((p) => p.on).map((p) => (
              <button key={p.v} type="button" onClick={() => setProvider(p.v)}
                className={cn("flex items-center gap-3 rounded-2xl border p-4 text-left text-sm transition",
                  provider === p.v ? "border-brand-400/60 bg-brand-500/15 text-white" : "border-white/10 text-slate-300 hover:bg-white/[0.05]")}>
                <p.icon className="h-5 w-5 text-brand-300" />{p.label}
              </button>
            ))}
          </div>
        </div>
        {provider === "manual" && methods?.manual?.instructions && (
          <div className="rounded-2xl border border-white/10 bg-white/[0.04] p-4 text-sm">
            <div className="mb-1 font-medium text-white">{t("billing.instructions")}</div>
            <div className="whitespace-pre-line text-slate-400">{methods.manual.instructions}</div>
          </div>
        )}
        <div className="flex items-center justify-between rounded-2xl bg-gradient-to-r from-brand-500/20 to-aqua-500/10 p-4">
          <span className="text-sm text-slate-300">{t("common.total")}</span>
          <span className="font-display text-2xl font-bold text-white">{formatNumber(total, lang)} {methods?.currency ?? plan.currency}</span>
        </div>
        <button className="btn-primary w-full" disabled={busy} onClick={pay}>{busy ? <Spinner /> : provider === "stripe" ? <ExternalLink className="h-4 w-4" /> : <FileText className="h-4 w-4" />}
          {provider === "stripe" ? t("billing.checkout") : provider === "wallet" ? t("billing.payFromBalance") : t("billing.pay")}</button>
        {provider === "wallet" && <a href="/wallet" className="block text-center text-xs text-brand-300 hover:underline">{t("billing.topUpFirst")}</a>}
      </div>
    </Modal>
  );
}

export default function Billing() {
  const t = useT();
  const lang = useLang();
  const qc = useQueryClient();
  const { data: sub } = useSubscription();
  const { data: plans = [] } = useQuery<any[]>({ queryKey: ["plans", lang], queryFn: () => api.get("/billing/plans/", undefined, false) });
  const { data: methods } = useQuery({ queryKey: ["payment-methods", lang], queryFn: () => api.get("/billing/payment-methods/") });
  const { data: invoices } = useQuery({ queryKey: ["invoices"], queryFn: () => api.get("/billing/invoices/", { page_size: 50 }) });
  const [checkout, setCheckout] = useState<any>(null);
  const [uploading, setUploading] = useState<string | null>(null);
  const invoiceList: any[] = Array.isArray(invoices) ? invoices : invoices?.results ?? [];

  const upload = async (id: string, file: File) => {
    setUploading(id);
    try {
      const form = new FormData();
      form.append("receipt", file);
      await api.upload(`/billing/invoices/${id}/receipt/`, form);
      toast.success(t("billing.receiptSent"));
      qc.invalidateQueries({ queryKey: ["invoices"] });
    } catch (e) {
      notifyError(e);
    } finally {
      setUploading(null);
    }
  };

  const cancel = async (id: string) => {
    try {
      await api.post(`/billing/invoices/${id}/cancel/`, {});
      qc.invalidateQueries({ queryKey: ["invoices"] });
    } catch (e) {
      notifyError(e);
    }
  };

  const usage = sub?.usage;
  return (
    <div>
      <PageHeader icon={<Crown className="h-6 w-6" />} title={t("billing.title")} subtitle={t("billing.subtitle")} />
      <div className="mb-10 grid gap-6 lg:grid-cols-[360px_1fr]">
        <Card className="relative overflow-hidden">
          <div className="pointer-events-none absolute -right-12 -top-12 h-48 w-48 rounded-full bg-brand-500/25 blur-3xl" />
          <div className="relative">
            <div className="text-sm text-slate-400">{t("billing.current")}</div>
            <div className="mt-2 flex items-center gap-3">
              <span className="font-display text-3xl font-bold text-white">{sub?.plan?.name ?? "—"}</span>
              {sub?.status === "trialing" && <Badge tone="aqua">Trial</Badge>}
            </div>
            {sub?.status === "trialing" && sub.trial_ends_at && <p className="mt-2 text-sm text-aqua-200">{t("billing.trialUntil", { date: formatDate(sub.trial_ends_at, lang, false) })}</p>}
            {sub?.status !== "trialing" && sub?.current_period_end && <p className="mt-2 text-sm text-slate-400">{t("billing.validUntil", { date: formatDate(sub.current_period_end, lang, false) })}</p>}
          </div>
        </Card>
        <Card>
          <h3 className="mb-5 font-sans text-base font-semibold text-white">{t("billing.usage")}</h3>
          {usage && (
            <div className="grid gap-5 md:grid-cols-2">
              <UsageBar label={t("billing.bots")} used={usage.bots.used} limit={usage.bots.limit} />
              <UsageBar label={t("billing.messages")} used={usage.messages.used} limit={usage.messages.limit} />
              <UsageBar label={t("billing.aiRequests")} used={usage.ai_requests.used} limit={usage.ai_requests.limit} />
              <UsageBar label={t("billing.members")} used={usage.members.used} limit={usage.members.limit} />
            </div>
          )}
        </Card>
      </div>

      <h2 className="mb-5 text-xl font-bold text-white">{t("billing.plans")}</h2>
      <div className="mb-10 grid gap-6 md:grid-cols-3">
        {plans.map((plan, i) => {
          const current = sub?.plan?.code === plan.code;
          const popular = plan.code === "pro";
          return (
            <motion.div key={plan.code} initial={{ opacity: 0, y: 16 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: i * 0.08 }}
              className={cn("glass glass-shine relative flex flex-col p-6", popular && "ring-2 ring-brand-400/60 shadow-glow")}>
              {popular && <span className="absolute -top-3 left-6 rounded-full bg-gradient-to-r from-brand-500 to-aqua-500 px-3 py-1 text-xs font-semibold text-white">⚡ {t("landing.popular")}</span>}
              <div className="flex items-center justify-between">
                <h3 className="font-sans text-lg font-semibold text-white">{plan.name}</h3>
                {current && <Badge tone="green">{t("billing.currentBadge")}</Badge>}
              </div>
              <p className="mt-1 text-sm text-slate-400">{plan.description}</p>
              <div className="my-5 flex items-baseline gap-1">
                <span className="font-display text-4xl font-bold text-white">{Number(plan.price_monthly) ? `${formatNumber(Number(plan.price_monthly), lang)}` : t("common.free")}</span>
                {!!Number(plan.price_monthly) && <span className="text-slate-400">{plan.currency} {t("billing.perMonth")}</span>}
              </div>
              <ul className="mb-6 flex-1 space-y-2 text-sm">
                <li className="flex gap-2 text-slate-300"><Check className="mt-0.5 h-4 w-4 shrink-0 text-emerald-300" />{formatNumber(plan.max_bots, lang)} {plural(lang, plan.max_bots, "bots")}</li>
                <li className="flex gap-2 text-slate-300"><Check className="mt-0.5 h-4 w-4 shrink-0 text-emerald-300" />{formatNumber(plan.max_messages_month, lang)} {plural(lang, plan.max_messages_month, "messages")}</li>
                <li className="flex gap-2 text-slate-300"><Check className="mt-0.5 h-4 w-4 shrink-0 text-emerald-300" />{formatNumber(plan.max_ai_requests_month, lang)} {plural(lang, plan.max_ai_requests_month, "aiRequests")}</li>
                {(plan.features ?? []).map((f: any) => <li key={f.code} className="flex gap-2 text-slate-300"><Check className="mt-0.5 h-4 w-4 shrink-0 text-emerald-300" />{f.label}</li>)}
              </ul>
              {!!Number(plan.price_monthly) && (
                <button className={popular ? "btn-primary" : "btn-glass"} onClick={() => setCheckout(plan)}>
                  <Zap className="h-4 w-4" />{current ? t("billing.pay") : t("billing.choose")}
                </button>
              )}
            </motion.div>
          );
        })}
      </div>

      <h2 className="mb-5 text-xl font-bold text-white">{t("billing.invoices")}</h2>
      {!invoiceList.length ? <Card className="text-sm text-slate-500">{t("common.empty")}</Card> : (
        <div className="glass overflow-x-auto">
          <table className="w-full min-w-[720px] text-sm">
            <tbody className="divide-y divide-white/[0.05]">
              {invoiceList.map((inv) => (
                <tr key={inv.id}>
                  <td className="px-5 py-4"><div className="font-mono text-white">{inv.number}</div><div className="text-xs text-slate-500">{formatDate(inv.created_at, lang)}</div></td>
                  <td className="px-5 py-4 capitalize text-slate-300">{inv.plan} · {t("billing.monthsN", { n: inv.months })}</td>
                  <td className="px-5 py-4 font-semibold text-white">{formatNumber(Number(inv.amount), lang)} {inv.currency}</td>
                  <td className="px-5 py-4"><Badge tone={STATUS_TONE[inv.status]}>{t(`billing.statuses.${inv.status}`)}</Badge>
                    {inv.review_note && <div className="mt-1 text-xs text-slate-500">{inv.review_note}</div>}</td>
                  <td className="px-5 py-4 text-right">
                    <div className="flex justify-end gap-2">
                      {inv.status === "pending" && inv.checkout_url && <a className="btn-primary btn-sm" href={inv.checkout_url}><ExternalLink className="h-3.5 w-3.5" />{t("billing.checkout")}</a>}
                      {["pending", "rejected"].includes(inv.status) && inv.provider === "manual" && (
                        <label className="btn-glass btn-sm cursor-pointer">
                          {uploading === inv.id ? <Spinner /> : <Upload className="h-3.5 w-3.5" />}{t("billing.uploadReceipt")}
                          <input type="file" className="hidden" accept="image/*,.pdf" onChange={(e) => e.target.files?.[0] && upload(inv.id, e.target.files[0])} />
                        </label>
                      )}
                      {inv.status === "pending" && <button className="btn-icon btn-ghost" title={t("common.cancel")} onClick={() => cancel(inv.id)}><X className="h-4 w-4" /></button>}
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {checkout && <Checkout plan={checkout} methods={methods} onClose={() => setCheckout(null)} />}
    </div>
  );
}
