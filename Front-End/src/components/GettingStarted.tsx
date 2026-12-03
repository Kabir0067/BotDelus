import { useQuery } from "@tanstack/react-query";
import { motion } from "framer-motion";
import { ArrowRight, Check, Rocket, X } from "lucide-react";
import { useState } from "react";
import { Link } from "react-router-dom";
import { api } from "@/lib/api";
import { useT } from "@/lib/i18n";
import { useSession } from "@/lib/store";
import { cn } from "@/lib/utils";

const KEY = "bg-onboarding-hidden";

/** First-week checklist: every step links straight to the place where it is done. */
export function GettingStarted() {
  const t = useT();
  const workspaceId = useSession((s) => s.workspaceId);
  const [hidden, setHidden] = useState(() => {
    try { return localStorage.getItem(KEY) === "1"; } catch { return false; }
  });
  const { data: bots } = useQuery({ queryKey: ["bots", "onboarding", workspaceId], queryFn: () => api.get("/bots/", { page_size: 50 }), enabled: !hidden });
  const { data: progress } = useQuery({ queryKey: ["academy-progress", "onboarding"], queryFn: () => api.get("/academy/progress/"), enabled: !hidden });
  if (hidden || !bots) return null;

  const list: any[] = bots.results ?? [];
  const first = list[0];
  const steps = [
    { key: "create", done: list.length > 0, to: "/ai/agent" },
    { key: "channel", done: list.some((b) => b.telegram?.connected || b.web_enabled || b.channels?.length), to: first ? `/bots/${first.id}/channels` : "/ai/agent" },
    { key: "publish", done: list.some((b) => b.status === "active"), to: first ? `/bots/${first.id}` : "/ai/agent" },
    { key: "customers", done: list.some((b) => (b.contacts_count ?? 0) > 0), to: first ? `/bots/${first.id}/playground` : "/ai/agent" },
    { key: "learn", done: (progress?.lessons_completed ?? 0) > 0, to: "/academy" },
  ];
  const done = steps.filter((s) => s.done).length;
  if (done === steps.length) return null;
  const next = steps.find((s) => !s.done)!;
  const hide = () => {
    try { localStorage.setItem(KEY, "1"); } catch { /* storage unavailable */ }
    setHidden(true);
  };

  return (
    <motion.div initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} className="glass glass-shine relative p-6">
      <button className="absolute right-4 top-4 grid h-8 w-8 place-items-center rounded-xl text-slate-500 hover:bg-white/10 hover:text-white" onClick={hide} aria-label={t("common.close")}>
        <X className="h-4 w-4" />
      </button>
      <div className="flex flex-col gap-6 lg:flex-row lg:items-center">
        <div className="lg:w-72">
          <div className="flex items-center gap-2 text-sm font-semibold text-brand-200"><Rocket className="h-4 w-4" />{t("onboarding.title")}</div>
          <div className="mt-2 font-display text-3xl font-bold text-white">{done}/{steps.length}</div>
          <div className="mt-3 h-2 overflow-hidden rounded-full bg-white/10">
            <motion.div className="h-full rounded-full bg-gradient-to-r from-brand-500 to-aqua-400" initial={{ width: 0 }} animate={{ width: `${(done / steps.length) * 100}%` }} transition={{ duration: 0.8 }} />
          </div>
          <Link to={next.to} className="btn-primary btn-sm mt-4">{t(`onboarding.${next.key}`)}<ArrowRight className="h-3.5 w-3.5" /></Link>
        </div>
        <ol className="grid flex-1 gap-2 sm:grid-cols-2 xl:grid-cols-5">
          {steps.map((step, i) => (
            <li key={step.key}>
              <Link to={step.to} className={cn("flex h-full items-start gap-3 rounded-2xl border p-3 text-sm transition",
                step.done ? "border-emerald-400/25 bg-emerald-400/[0.06] text-slate-300" : "border-white/10 bg-white/[0.03] text-slate-200 hover:border-brand-400/40 hover:bg-white/[0.06]")}>
                <span className={cn("grid h-6 w-6 shrink-0 place-items-center rounded-full text-[11px] font-bold",
                  step.done ? "bg-emerald-400/25 text-emerald-200" : "bg-white/10 text-slate-300")}>
                  {step.done ? <Check className="h-3.5 w-3.5" /> : i + 1}
                </span>
                <span>
                  <span className={cn("block font-medium", step.done && "line-through decoration-emerald-400/50")}>{t(`onboarding.${step.key}`)}</span>
                  <span className="mt-0.5 block text-xs text-slate-500">{t(`onboarding.${step.key}Hint`)}</span>
                </span>
              </Link>
            </li>
          ))}
        </ol>
      </div>
    </motion.div>
  );
}
