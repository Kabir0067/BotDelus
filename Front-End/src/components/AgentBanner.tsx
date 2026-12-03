import { motion } from "framer-motion";
import { ArrowRight, BotMessageSquare, KeyRound, Rocket } from "lucide-react";
import { Link } from "react-router-dom";
import { useT } from "@/lib/i18n";
import { cn } from "@/lib/utils";

/** Prominent entry point to BotDelus Architect (the bot-building AI agent). */
export function AgentBanner({ title, text, cta, className }: { title: string; text: string; cta: string; className?: string }) {
  const t = useT();
  return (
    <motion.div initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }}
      className={cn("relative overflow-hidden rounded-[1.75rem] p-[1px]", className)}>
      <div className="absolute -inset-[60%] animate-[spin_9s_linear_infinite] bg-[conic-gradient(from_120deg,#7c6cff,#22d3ee,#e879f9,#7c6cff)] opacity-70" />
      <div className="relative flex flex-col gap-6 overflow-hidden rounded-[1.7rem] bg-ink-950/90 p-6 backdrop-blur-xl md:flex-row md:items-center md:p-7">
        <div className="pointer-events-none absolute -left-10 -top-16 h-48 w-48 rounded-full bg-brand-500/30 blur-3xl" />
        <div className="pointer-events-none absolute -bottom-20 right-10 h-48 w-48 rounded-full bg-aqua-500/20 blur-3xl" />
        <div className="relative flex flex-1 items-start gap-4">
          <span className="grid h-14 w-14 shrink-0 place-items-center rounded-2xl bg-gradient-to-br from-brand-400 via-fuchsia-500 to-aqua-400 text-white shadow-glow animate-float">
            <BotMessageSquare className="h-7 w-7" />
          </span>
          <div>
            <h2 className="font-sans text-xl font-bold text-white md:text-2xl">{title}</h2>
            <p className="mt-1.5 max-w-xl text-sm leading-relaxed text-slate-300">{text}</p>
            <Link to="/ai/agent" className="btn-primary mt-4">{cta}<ArrowRight className="h-4 w-4" /></Link>
          </div>
        </div>
        <div className="relative hidden w-[300px] shrink-0 space-y-2 lg:block">
          <div className="ml-auto w-fit max-w-[90%] rounded-2xl rounded-br-md bg-gradient-to-br from-brand-500 to-brand-700 px-3 py-2 text-xs text-white">
            ☕ {t("agent.working1")}
          </div>
          <div className="flex items-center gap-2 rounded-2xl border border-emerald-400/30 bg-emerald-400/[0.08] px-3 py-2 text-xs text-emerald-200">
            <Rocket className="h-3.5 w-3.5" />{t("agent.steps.build")} ✓
          </div>
          <div className="flex items-center gap-2 rounded-2xl border border-sky-400/30 bg-sky-400/[0.08] px-3 py-2 text-xs text-sky-100">
            <KeyRound className="h-3.5 w-3.5" />{t("agent.steps.telegram")} ✓
          </div>
          <div className="flex items-center gap-2 rounded-2xl border border-brand-400/30 bg-brand-500/[0.12] px-3 py-2 text-xs text-brand-100">
            <Rocket className="h-3.5 w-3.5" />{t("agent.steps.publish")} 🚀
          </div>
        </div>
      </div>
    </motion.div>
  );
}
