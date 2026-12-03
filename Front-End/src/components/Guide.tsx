import { AnimatePresence, motion } from "framer-motion";
import { AlertTriangle, BookOpenCheck, ChevronDown, Clock, ExternalLink, Lightbulb } from "lucide-react";
import { useState } from "react";
import { guide as getGuide } from "@/lib/guides";
import { useLang, useT } from "@/lib/i18n";
import { cn } from "@/lib/utils";

/** Collapsible step-by-step instructions ("How do I get this?") next to any field that needs an external value. */
export function Guide({ id, defaultOpen = false, className }: { id: string; defaultOpen?: boolean; className?: string }) {
  const t = useT();
  const lang = useLang();
  const [open, setOpen] = useState(defaultOpen);
  const data = getGuide(id, lang);
  if (!data) return null;
  return (
    <div className={cn("overflow-hidden rounded-2xl border border-sky-400/20 bg-sky-400/[0.05]", className)}>
      <button type="button" onClick={() => setOpen((v) => !v)}
        className="flex w-full items-center gap-3 px-4 py-3 text-left transition hover:bg-white/[0.03]">
        <span className="grid h-8 w-8 shrink-0 place-items-center rounded-xl bg-sky-400/15 text-sky-200"><BookOpenCheck className="h-4 w-4" /></span>
        <span className="min-w-0 flex-1">
          <span className="block truncate text-sm font-semibold text-sky-50">{data.title}</span>
          <span className="flex items-center gap-2 text-[11px] text-sky-200/70">
            <span>{t("guides.steps", { n: data.steps.length })}</span>·<span className="flex items-center gap-1"><Clock className="h-3 w-3" />{t("guides.minutes", { n: data.minutes })}</span>
          </span>
        </span>
        <ChevronDown className={cn("h-4 w-4 shrink-0 text-sky-200 transition", open && "rotate-180")} />
      </button>
      <AnimatePresence initial={false}>
        {open && (
          <motion.div initial={{ height: 0, opacity: 0 }} animate={{ height: "auto", opacity: 1 }} exit={{ height: 0, opacity: 0 }}>
            <div className="space-y-3 border-t border-sky-400/15 px-4 py-4">
              <ol className="space-y-2.5">
                {data.steps.map((step, i) => (
                  <li key={i} className="flex gap-3 text-sm leading-relaxed text-slate-200">
                    <span className="grid h-6 w-6 shrink-0 place-items-center rounded-full bg-gradient-to-br from-sky-400 to-brand-500 text-[11px] font-bold text-white">{i + 1}</span>
                    <span className="pt-0.5">
                      {step.text}
                      {step.link && (
                        <a href={step.link.url} target="_blank" rel="noreferrer"
                          className="ml-1.5 inline-flex items-center gap-1 rounded-lg bg-white/[0.07] px-2 py-0.5 text-xs font-medium text-aqua-300 hover:bg-white/[0.12]">
                          {step.link.label}<ExternalLink className="h-3 w-3" />
                        </a>
                      )}
                    </span>
                  </li>
                ))}
              </ol>
              {data.tips?.map((tip) => (
                <p key={tip} className="flex gap-2 rounded-xl bg-white/[0.04] px-3 py-2 text-xs text-slate-300"><Lightbulb className="h-4 w-4 shrink-0 text-amber-300" />{tip}</p>
              ))}
              {data.warning && (
                <p className="flex gap-2 rounded-xl border border-amber-400/25 bg-amber-400/[0.07] px-3 py-2 text-xs text-amber-100"><AlertTriangle className="h-4 w-4 shrink-0 text-amber-300" />{data.warning}</p>
              )}
            </div>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}
