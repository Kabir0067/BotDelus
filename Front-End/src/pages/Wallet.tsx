import { useQuery, useQueryClient } from "@tanstack/react-query";
import { motion } from "framer-motion";
import {
  ArrowDownLeft, ArrowRightLeft, ArrowUpRight, Check, CircleCheck, CircleX, Coins, Copy, FileImage, Gift, Hourglass, Send,
  ShieldCheck, Sparkles, Upload, UserPlus, Wallet as WalletIcon,
} from "lucide-react";
import { type FormEvent, useState } from "react";
import { toast } from "sonner";
import { Guide } from "@/components/Guide";
import { Badge, Card, EmptyState, Field, Modal, PageHeader, Spinner } from "@/components/ui";
import { api } from "@/lib/api";
import { notifyError } from "@/lib/hooks";
import { useLang, useT } from "@/lib/i18n";
import { cn, copyText, formatDate, formatNumber } from "@/lib/utils";

const STATUS: Record<string, { tone: any; icon: any }> = {
  checking: { tone: "aqua", icon: Sparkles }, review: { tone: "amber", icon: Hourglass },
  approved: { tone: "green", icon: CircleCheck }, rejected: { tone: "red", icon: CircleX },
};

function TopUp({ wallet, onDone }: { wallet: any; onDone: () => void }) {
  const t = useT();
  const [amount, setAmount] = useState("");
  const [file, setFile] = useState<File | null>(null);
  const [preview, setPreview] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const pick = (f: File | null) => {
    setFile(f);
    setPreview(f && f.type.startsWith("image/") ? URL.createObjectURL(f) : null);
  };
  const submit = async (e: FormEvent) => {
    e.preventDefault();
    if (!file) return;
    setBusy(true);
    try {
      const form = new FormData();
      form.append("amount", amount);
      form.append("receipt", file);
      const res = await api.upload("/wallet/topups/", form);
      toast.success(res.status === "approved" ? t("wallet.approvedNow") : t("wallet.sent"));
      setAmount(""); pick(null);
      onDone();
    } catch (error) {
      notifyError(error);
    } finally {
      setBusy(false);
    }
  };
  return (
    <form onSubmit={submit} className="space-y-5">
      <Guide id="wallet_topup" />
      <Field label={t("wallet.amount", { currency: wallet.currency })}>
        <input className="input text-lg font-semibold" type="number" min={wallet.topup.min} max={wallet.topup.max} step="0.01"
          value={amount} onChange={(e) => setAmount(e.target.value)} required placeholder="100" />
        <div className="mt-2 flex flex-wrap gap-1.5">
          {[50, 100, 200, 500, 1000].map((v) => (
            <button key={v} type="button" onClick={() => setAmount(String(v))}
              className={cn("chip py-1 transition hover:bg-white/10", amount === String(v) && "border-brand-400/60 bg-brand-500/20 text-white")}>{v} {wallet.currency}</button>
          ))}
        </div>
      </Field>
      {wallet.topup.details && (
        <div className="rounded-2xl border border-white/10 bg-white/[0.04] p-4">
          <div className="mb-1 text-xs font-semibold uppercase tracking-wider text-slate-500">{t("wallet.details")}</div>
          <p className="whitespace-pre-line text-sm text-slate-200">{wallet.topup.details}</p>
          <button type="button" className="btn-ghost btn-sm mt-2 -ml-2" onClick={async () => { await copyText(wallet.topup.details); toast.success(t("common.copied")); }}>
            <Copy className="h-3.5 w-3.5" />{t("common.copy")}
          </button>
        </div>
      )}
      <label className={cn("flex cursor-pointer flex-col items-center gap-2 rounded-3xl border-2 border-dashed px-6 py-8 text-center transition",
        file ? "border-emerald-400/50 bg-emerald-400/[0.05]" : "border-white/15 bg-white/[0.03] hover:border-brand-400/50")}>
        {preview ? <img src={preview} alt="" className="max-h-48 rounded-2xl object-contain shadow-lg" />
          : file ? <FileImage className="h-9 w-9 text-emerald-300" /> : <Upload className="h-9 w-9 text-brand-300" />}
        <span className="text-sm font-medium text-white">{file ? file.name : t("wallet.uploadReceipt")}</span>
        <span className="text-xs text-slate-500">{t("wallet.receiptHint")}</span>
        <input type="file" className="hidden" accept="image/*,application/pdf" onChange={(e) => pick(e.target.files?.[0] ?? null)} />
      </label>
      <button className="btn-primary btn-lg w-full" disabled={busy || !file || !amount}>
        {busy ? <Spinner /> : <ShieldCheck className="h-5 w-5" />}{busy ? t("wallet.checking") : t("wallet.sendReceipt")}
      </button>
      {wallet.topup.ai_check && <p className="flex items-center justify-center gap-1.5 text-xs text-slate-500"><Sparkles className="h-3.5 w-3.5 text-brand-300" />{t("wallet.aiNote")}</p>}
    </form>
  );
}

function Convert({ wallet, onDone }: { wallet: any; onDone: () => void }) {
  const t = useT();
  const [coins, setCoins] = useState(String(Math.max(wallet.min_convert_coins, Math.floor(wallet.coins / 100) * 100)));
  const [busy, setBusy] = useState(false);
  const value = (Number(coins || 0) / wallet.coins_per_unit).toFixed(2);
  const submit = async (e: FormEvent) => {
    e.preventDefault();
    setBusy(true);
    try {
      const res = await api.post("/wallet/convert/", { coins: Number(coins) });
      toast.success(t("wallet.converted", { amount: res.amount, currency: wallet.currency }));
      onDone();
    } catch (error) {
      notifyError(error);
    } finally {
      setBusy(false);
    }
  };
  return (
    <form onSubmit={submit} className="space-y-4">
      <p className="text-sm text-slate-400">{t("wallet.rate", { coins: wallet.coins_per_unit, currency: wallet.currency })}</p>
      <Field label={t("wallet.coinsToConvert")} hint={t("wallet.minConvert", { n: wallet.min_convert_coins })}>
        <input className="input text-lg font-semibold" type="number" min={wallet.min_convert_coins} max={wallet.coins} value={coins} onChange={(e) => setCoins(e.target.value)} />
      </Field>
      <div className="flex items-center justify-between rounded-2xl bg-gradient-to-r from-amber-500/15 to-emerald-500/10 p-4">
        <span className="flex items-center gap-2 text-sm text-slate-300"><Coins className="h-4 w-4 text-amber-300" />{coins || 0}</span>
        <ArrowRightLeft className="h-4 w-4 text-slate-500" />
        <span className="font-display text-xl font-bold text-white">{value} {wallet.currency}</span>
      </div>
      <button className="btn-primary w-full" disabled={busy || Number(coins) < wallet.min_convert_coins || Number(coins) > wallet.coins}>{busy && <Spinner />}{t("wallet.convert")}</button>
    </form>
  );
}

export default function WalletPage() {
  const t = useT();
  const lang = useLang();
  const qc = useQueryClient();
  const [modal, setModal] = useState<"topup" | "convert" | null>(null);
  const [copied, setCopied] = useState(false);
  const { data: wallet } = useQuery({ queryKey: ["wallet"], queryFn: () => api.get("/wallet/") });
  const { data: topups } = useQuery({
    queryKey: ["wallet-topups"], queryFn: () => api.get("/wallet/topups/", { page_size: 20 }),
    refetchInterval: (q) => ((q.state.data as any)?.results ?? []).some((x: any) => ["checking", "review"].includes(x.status)) ? 4000 : false,
  });
  const { data: history } = useQuery({ queryKey: ["wallet-history"], queryFn: () => api.get("/wallet/transactions/", { page_size: 30 }) });
  const refresh = () => {
    setModal(null);
    ["wallet", "wallet-topups", "wallet-history"].forEach((k) => qc.invalidateQueries({ queryKey: [k] }));
  };
  if (!wallet) return <div className="flex min-h-[40vh] items-center justify-center"><Spinner className="h-7 w-7" /></div>;
  const link = wallet.referral.link;
  const shareText = encodeURIComponent(t("wallet.shareText"));

  return (
    <div className="space-y-6">
      <PageHeader icon={<WalletIcon className="h-6 w-6" />} title={t("wallet.title")} subtitle={t("wallet.subtitle")} />

      <div className="grid gap-5 lg:grid-cols-2">
        <motion.div initial={{ opacity: 0, y: 12 }} animate={{ opacity: 1, y: 0 }}
          className="relative overflow-hidden rounded-[1.75rem] bg-gradient-to-br from-emerald-500 via-teal-600 to-sky-700 p-6 text-white shadow-[0_20px_60px_-20px_rgba(16,185,129,.6)]">
          <div className="absolute -right-10 -top-10 h-48 w-48 rounded-full bg-white/15 blur-2xl" />
          <div className="relative flex items-center justify-between text-sm font-medium text-white/80"><span>{t("wallet.money")}</span><WalletIcon className="h-5 w-5" /></div>
          <div className="relative mt-4 font-sans text-5xl font-extrabold tracking-tight tabular-nums">{wallet.balance}<span className="ml-2 text-2xl font-bold text-white/80">{wallet.currency}</span></div>
          <div className="relative mt-6 flex flex-wrap gap-2">
            <button className="rounded-2xl bg-white px-4 py-2.5 text-sm font-bold text-emerald-700 shadow-lg transition hover:-translate-y-0.5" onClick={() => setModal("topup")}>
              <span className="flex items-center gap-2"><ArrowDownLeft className="h-4 w-4" />{t("wallet.topUp")}</span></button>
            <a href="/billing" className="rounded-2xl bg-white/15 px-4 py-2.5 text-sm font-semibold backdrop-blur transition hover:bg-white/25">
              <span className="flex items-center gap-2"><ArrowUpRight className="h-4 w-4" />{t("wallet.payPlan")}</span></a>
          </div>
        </motion.div>
        <motion.div initial={{ opacity: 0, y: 12 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: 0.08 }}
          className="relative overflow-hidden rounded-[1.75rem] bg-gradient-to-br from-amber-400 via-orange-500 to-fuchsia-600 p-6 text-white shadow-[0_20px_60px_-20px_rgba(245,158,11,.6)]">
          <div className="absolute -right-10 -top-10 h-48 w-48 rounded-full bg-white/15 blur-2xl" />
          <div className="relative flex items-center justify-between text-sm font-medium text-white/80"><span>{t("wallet.coins")}</span><Coins className="h-5 w-5" /></div>
          <div className="relative mt-4 font-sans text-5xl font-extrabold tracking-tight tabular-nums">{formatNumber(wallet.coins, lang)}</div>
          <div className="relative mt-1 text-sm text-white/80">≈ {wallet.coins_value} {wallet.currency}</div>
          <div className="relative mt-5 flex flex-wrap gap-2">
            <button className="rounded-2xl bg-white px-4 py-2.5 text-sm font-bold text-orange-600 shadow-lg transition hover:-translate-y-0.5 disabled:opacity-60"
              disabled={wallet.coins < wallet.min_convert_coins} onClick={() => setModal("convert")}>
              <span className="flex items-center gap-2"><ArrowRightLeft className="h-4 w-4" />{t("wallet.convertTo", { currency: wallet.currency })}</span></button>
          </div>
        </motion.div>
      </div>

      <Card className="relative overflow-hidden">
        <div className="pointer-events-none absolute -left-16 -top-16 h-56 w-56 rounded-full bg-fuchsia-500/20 blur-3xl" />
        <div className="relative grid gap-6 lg:grid-cols-[1fr_auto] lg:items-center">
          <div>
            <div className="flex items-center gap-2 text-sm font-semibold text-fuchsia-200"><Gift className="h-4 w-4" />{t("wallet.inviteTitle")}</div>
            <p className="mt-2 max-w-2xl text-sm text-slate-300">{t("wallet.inviteText", { reward: wallet.referral.reward_coins, welcome: wallet.referral.welcome_coins })}</p>
            <div className="mt-4 flex gap-2">
              <input className="input font-mono text-sm" readOnly value={link} onFocus={(e) => e.target.select()} />
              <button className="btn-primary shrink-0" onClick={async () => { await copyText(link); setCopied(true); toast.success(t("common.copied")); setTimeout(() => setCopied(false), 1500); }}>
                {copied ? <Check className="h-4 w-4" /> : <Copy className="h-4 w-4" />}<span className="hidden sm:inline">{t("common.copy")}</span>
              </button>
            </div>
            <div className="mt-3 flex flex-wrap gap-2">
              <a className="btn-glass btn-sm" target="_blank" rel="noreferrer" href={`https://t.me/share/url?url=${encodeURIComponent(link)}&text=${shareText}`}><Send className="h-3.5 w-3.5 text-sky-300" />Telegram</a>
              <a className="btn-glass btn-sm" target="_blank" rel="noreferrer" href={`https://wa.me/?text=${shareText}%20${encodeURIComponent(link)}`}><Send className="h-3.5 w-3.5 text-emerald-300" />WhatsApp</a>
            </div>
          </div>
          <div className="grid grid-cols-2 gap-3 lg:w-72">
            <div className="rounded-2xl border border-white/10 bg-white/[0.04] p-4 text-center">
              <UserPlus className="mx-auto h-5 w-5 text-fuchsia-300" />
              <div className="mt-2 font-sans text-3xl font-extrabold tabular-nums text-white">{wallet.referral.invited}</div>
              <div className="text-xs text-slate-400">{t("wallet.invited")}</div>
            </div>
            <div className="rounded-2xl border border-white/10 bg-white/[0.04] p-4 text-center">
              <Coins className="mx-auto h-5 w-5 text-amber-300" />
              <div className="mt-2 font-sans text-3xl font-extrabold tabular-nums text-white">{wallet.referral.coins_earned}</div>
              <div className="text-xs text-slate-400">{t("wallet.earned")}</div>
            </div>
          </div>
        </div>
      </Card>

      <div className="grid gap-6 xl:grid-cols-2">
        <Card>
          <h3 className="mb-4 font-sans text-base font-semibold text-white">{t("wallet.topups")}</h3>
          {!(topups?.results ?? []).length && <p className="text-sm text-slate-500">{t("common.empty")}</p>}
          <div className="space-y-2.5">
            {(topups?.results ?? []).map((x: any) => {
              const style = STATUS[x.status] ?? STATUS.review;
              return (
                <div key={x.id} className="rounded-2xl border border-white/10 bg-white/[0.03] p-3.5">
                  <div className="flex items-center justify-between gap-3">
                    <div className="flex items-center gap-3">
                      <span className="grid h-9 w-9 place-items-center rounded-xl bg-white/[0.07]"><style.icon className={cn("h-4 w-4", x.status === "checking" && "animate-pulse")} /></span>
                      <div>
                        <div className="font-semibold text-white">+{x.amount} {wallet.currency} <span className="font-mono text-xs text-slate-500">#{x.number}</span></div>
                        <div className="text-xs text-slate-500">{formatDate(x.created_at, lang)}</div>
                      </div>
                    </div>
                    <Badge tone={style.tone}>{t(`wallet.status.${x.status}`)}</Badge>
                  </div>
                  {x.status === "rejected" && x.reject_reason && <p className="mt-2 rounded-xl bg-rose-500/10 px-3 py-2 text-xs text-rose-200">{t("wallet.reason")}: {x.reject_reason}</p>}
                  {x.status === "review" && <p className="mt-2 text-xs text-amber-200/80">{t("wallet.reviewNote")}</p>}
                </div>
              );
            })}
          </div>
        </Card>
        <Card>
          <h3 className="mb-4 font-sans text-base font-semibold text-white">{t("wallet.history")}</h3>
          {!(history?.results ?? []).length && <EmptyState title={t("common.empty")} />}
          <div className="divide-y divide-white/[0.06]">
            {(history?.results ?? []).map((tx: any) => {
              const positive = Number(tx.amount) > 0;
              return (
                <div key={tx.id} className="flex items-center gap-3 py-2.5">
                  <span className={cn("grid h-9 w-9 shrink-0 place-items-center rounded-xl", positive ? "bg-emerald-400/15 text-emerald-300" : "bg-rose-400/15 text-rose-300")}>
                    {tx.unit === "coins" ? <Coins className="h-4 w-4" /> : positive ? <ArrowDownLeft className="h-4 w-4" /> : <ArrowUpRight className="h-4 w-4" />}
                  </span>
                  <div className="min-w-0 flex-1">
                    <div className="truncate text-sm text-slate-200">{t(`wallet.kind.${tx.kind}`)}</div>
                    <div className="truncate text-xs text-slate-500">{tx.description} · {formatDate(tx.created_at, lang)}</div>
                  </div>
                  <div className={cn("shrink-0 font-semibold tabular-nums", positive ? "text-emerald-300" : "text-rose-300")}>
                    {positive ? "+" : ""}{tx.unit === "coins" ? Math.round(Number(tx.amount)) : tx.amount} {tx.unit === "coins" ? "🪙" : wallet.currency}
                  </div>
                </div>
              );
            })}
          </div>
        </Card>
      </div>

      <Modal open={modal === "topup"} onClose={() => setModal(null)} title={t("wallet.topUp")}><TopUp wallet={wallet} onDone={refresh} /></Modal>
      <Modal open={modal === "convert"} onClose={() => setModal(null)} title={t("wallet.convertTo", { currency: wallet.currency })}><Convert wallet={wallet} onDone={refresh} /></Modal>
    </div>
  );
}
