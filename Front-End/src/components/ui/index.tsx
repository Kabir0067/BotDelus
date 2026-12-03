import { AnimatePresence, motion } from "framer-motion";
import { Check, ChevronDown, Globe, Loader2, X } from "lucide-react";
import {
  type ClipboardEvent, type KeyboardEvent, type ReactNode, useEffect, useRef, useState,
} from "react";
import { createPortal } from "react-dom";
import { create } from "zustand";
import { useT } from "@/lib/i18n";
import { type Lang, useSession } from "@/lib/store";
import { cn } from "@/lib/utils";

/* ------------------------------------------------------------------ brand */
export function Logo({ className, compact = false }: { className?: string; compact?: boolean }) {
  return (
    <div className={cn("flex items-center gap-2.5", className)}>
      <div className="relative grid h-9 w-9 grid-cols-2 gap-[3px] rounded-xl bg-gradient-to-br from-brand-400 via-brand-600 to-aqua-500 p-[7px] shadow-glow">
        <span className="rounded-[3px] bg-white" />
        <span className="rounded-[3px] bg-white/55" />
        <span className="rounded-[3px] bg-white/55" />
        <span className="rounded-[3px] bg-white" />
      </div>
      {!compact && (
        <span className="font-display text-xl font-bold tracking-tight">
          Bot<span className="gradient-text">Delus</span>
        </span>
      )}
    </div>
  );
}

export function AuroraBackground() {
  return (
    <div aria-hidden className="pointer-events-none fixed inset-0 -z-10 overflow-hidden bg-ink-950">
      <div className="absolute -left-40 -top-40 h-[620px] w-[620px] animate-aurora rounded-full bg-brand-600/35 blur-[120px]" />
      <div className="absolute -right-32 top-1/4 h-[540px] w-[540px] animate-aurora-slow rounded-full bg-aqua-500/20 blur-[130px]" />
      <div className="absolute bottom-[-220px] left-1/3 h-[600px] w-[700px] animate-aurora rounded-full bg-fuchsia-600/20 blur-[140px]" />
      <div
        className="absolute inset-0 opacity-[0.07]"
        style={{
          backgroundImage:
            "linear-gradient(rgba(255,255,255,.5) 1px, transparent 1px), linear-gradient(90deg, rgba(255,255,255,.5) 1px, transparent 1px)",
          backgroundSize: "56px 56px",
          maskImage: "radial-gradient(ellipse at 50% 30%, black 20%, transparent 75%)",
        }}
      />
    </div>
  );
}

/* ------------------------------------------------------------------ primitives */
export function Spinner({ className }: { className?: string }) {
  return <Loader2 className={cn("h-4 w-4 animate-spin", className)} />;
}

/** Lightweight placeholder shown while a lazy page chunk loads. */
export function PageLoader() {
  return (
    <div className="flex min-h-[40vh] items-center justify-center">
      <Loader2 className="h-7 w-7 animate-spin text-brand-300" />
    </div>
  );
}

export function Card({ className, children, hover = false }: { className?: string; children: ReactNode; hover?: boolean }) {
  return <div className={cn("glass glass-shine p-6", hover && "glass-hover", className)}>{children}</div>;
}

export function Field({ label, hint, error, children, className }: {
  label?: ReactNode; hint?: ReactNode; error?: string | string[] | null; children: ReactNode; className?: string;
}) {
  const message = Array.isArray(error) ? error[0] : error;
  return (
    <div className={cn("block", className)}>
      {label && <span className="field-label">{label}</span>}
      {children}
      {message ? <span className="mt-1.5 block text-xs text-rose-300">{message}</span>
        : hint ? <span className="mt-1.5 block text-xs text-slate-500">{hint}</span> : null}
    </div>
  );
}

export function Switch({ checked, onChange, label, disabled }: {
  checked: boolean; onChange: (value: boolean) => void; label?: ReactNode; disabled?: boolean;
}) {
  return (
    <button type="button" disabled={disabled} onClick={() => onChange(!checked)}
      className="group flex items-center gap-3 text-left text-sm text-slate-200 disabled:opacity-50">
      <span className={cn("relative h-6 w-11 shrink-0 rounded-full border transition",
        checked ? "border-brand-400/60 bg-gradient-to-r from-brand-500 to-aqua-500" : "border-white/15 bg-white/10")}>
        <span className={cn("absolute top-0.5 h-[18px] w-[18px] rounded-full bg-white shadow transition-all",
          checked ? "left-[22px]" : "left-0.5")} />
      </span>
      {label && <span>{label}</span>}
    </button>
  );
}

export function Badge({ tone = "slate", children, className }: {
  tone?: "slate" | "green" | "amber" | "red" | "brand" | "aqua"; children: ReactNode; className?: string;
}) {
  const tones = {
    slate: "bg-white/10 text-slate-300",
    green: "bg-emerald-400/15 text-emerald-300 ring-1 ring-emerald-400/25",
    amber: "bg-amber-400/15 text-amber-200 ring-1 ring-amber-400/25",
    red: "bg-rose-500/15 text-rose-300 ring-1 ring-rose-400/25",
    brand: "bg-brand-500/20 text-brand-300 ring-1 ring-brand-400/30",
    aqua: "bg-aqua-500/15 text-aqua-300 ring-1 ring-aqua-400/25",
  };
  return <span className={cn("badge", tones[tone], className)}>{children}</span>;
}

export function StatusDot({ status }: { status: string }) {
  const color = { active: "bg-emerald-400", paused: "bg-amber-400", error: "bg-rose-400" }[status] || "bg-slate-500";
  return (
    <span className="relative inline-flex h-2.5 w-2.5">
      {status === "active" && <span className={cn("absolute inset-0 animate-pulse-ring rounded-full", color)} />}
      <span className={cn("relative inline-flex h-2.5 w-2.5 rounded-full", color)} />
    </span>
  );
}

export function PageHeader({ title, subtitle, actions, icon }: {
  title: ReactNode; subtitle?: ReactNode; actions?: ReactNode; icon?: ReactNode;
}) {
  return (
    <div className="mb-8 flex flex-col gap-4 md:flex-row md:items-end md:justify-between">
      <div className="flex items-start gap-4">
        {icon && <div className="grid h-12 w-12 shrink-0 place-items-center rounded-2xl bg-gradient-to-br from-brand-500/30 to-aqua-500/20 text-brand-200 ring-1 ring-white/10">{icon}</div>}
        <div>
          <h1 className="text-2xl font-bold text-white md:text-3xl">{title}</h1>
          {subtitle && <p className="mt-1.5 max-w-2xl text-sm text-slate-400 md:text-base">{subtitle}</p>}
        </div>
      </div>
      {actions && <div className="flex flex-wrap items-center gap-2">{actions}</div>}
    </div>
  );
}

export function EmptyState({ icon, title, text, action }: { icon?: ReactNode; title: string; text?: string; action?: ReactNode }) {
  return (
    <div className="glass flex flex-col items-center px-6 py-14 text-center">
      {icon && <div className="mb-4 grid h-16 w-16 place-items-center rounded-3xl bg-gradient-to-br from-brand-500/30 to-aqua-500/20 text-brand-200 ring-1 ring-white/10 animate-float">{icon}</div>}
      <h3 className="text-lg font-semibold text-white">{title}</h3>
      {text && <p className="mt-2 max-w-md text-sm text-slate-400">{text}</p>}
      {action && <div className="mt-6">{action}</div>}
    </div>
  );
}

export function Skeleton({ className }: { className?: string }) {
  return <div className={cn("skeleton h-4", className)} />;
}

export function StatCard({ label, value, delta, icon, accent = "brand" }: {
  label: string; value: ReactNode; delta?: number | null; icon?: ReactNode; accent?: "brand" | "aqua" | "pink" | "green";
}) {
  const accents = {
    brand: "from-brand-500/35 to-brand-700/10 text-brand-200",
    aqua: "from-aqua-500/30 to-sky-700/10 text-aqua-200",
    pink: "from-fuchsia-500/30 to-rose-700/10 text-fuchsia-200",
    green: "from-emerald-500/30 to-teal-700/10 text-emerald-200",
  };
  return (
    <div className="glass glass-shine glass-hover p-4 sm:p-5">
      <div className="flex items-start justify-between">
        <span className="text-xs text-slate-400 sm:text-sm">{label}</span>
        {icon && <span className={cn("grid h-9 w-9 place-items-center rounded-xl bg-gradient-to-br", accents[accent])}>{icon}</span>}
      </div>
      <div className="mt-3 font-sans text-[1.75rem] font-extrabold leading-none tracking-tight text-white tabular-nums sm:text-[2rem]">{value}</div>
      {delta !== undefined && delta !== null && (
        <div className={cn("mt-2 text-xs font-semibold", delta >= 0 ? "text-emerald-300" : "text-rose-300")}>
          {delta >= 0 ? "▲" : "▼"} {Math.abs(delta)}%
        </div>
      )}
    </div>
  );
}

/* ------------------------------------------------------------------ dropdowns */
/** Closes a dropdown / popover on a click outside of it or on Escape. Attach the returned ref to the wrapper. */
export function useDismiss<T extends HTMLElement = HTMLDivElement>(open: boolean, close: () => void) {
  const ref = useRef<T>(null);
  const closeRef = useRef(close);
  closeRef.current = close;
  useEffect(() => {
    if (!open) return;
    const onPointer = (e: PointerEvent) => {
      if (ref.current && !ref.current.contains(e.target as Node)) closeRef.current();
    };
    const onKey = (e: globalThis.KeyboardEvent) => e.key === "Escape" && closeRef.current();
    document.addEventListener("pointerdown", onPointer, true);
    document.addEventListener("keydown", onKey);
    return () => {
      document.removeEventListener("pointerdown", onPointer, true);
      document.removeEventListener("keydown", onKey);
    };
  }, [open]);
  return ref;
}

/* ------------------------------------------------------------------ modal */
export function Modal({ open, onClose, title, children, wide = false, footer }: {
  open: boolean; onClose: () => void; title?: ReactNode; children: ReactNode; wide?: boolean; footer?: ReactNode;
}) {
  useEffect(() => {
    if (!open) return;
    const onKey = (e: globalThis.KeyboardEvent) => e.key === "Escape" && onClose();
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [open, onClose]);
  return createPortal(
    <AnimatePresence>
      {open && (
        <motion.div className="fixed inset-0 z-50 flex items-center justify-center p-4" initial={{ opacity: 0 }}
          animate={{ opacity: 1 }} exit={{ opacity: 0 }}>
          <div className="absolute inset-0 bg-ink-950/70 backdrop-blur-sm" onClick={onClose} />
          <motion.div
            initial={{ opacity: 0, y: 24, scale: 0.97 }} animate={{ opacity: 1, y: 0, scale: 1 }}
            exit={{ opacity: 0, y: 16, scale: 0.98 }} transition={{ type: "spring", damping: 26, stiffness: 320 }}
            className={cn("glass-strong glass-shine relative max-h-[90vh] w-full overflow-y-auto p-6", wide ? "max-w-3xl" : "max-w-lg")}>
            <div className="mb-5 flex items-start justify-between gap-4">
              <h3 className="text-lg font-semibold text-white">{title}</h3>
              <button className="btn-icon btn-ghost -mr-2 -mt-2" onClick={onClose}><X className="h-4 w-4" /></button>
            </div>
            {children}
            {footer && <div className="mt-6 flex justify-end gap-2">{footer}</div>}
          </motion.div>
        </motion.div>
      )}
    </AnimatePresence>,
    document.body,
  );
}

/* ------------------------------------------------------------------ confirm */
interface ConfirmState {
  message: string | null;
  resolve: ((ok: boolean) => void) | null;
  ask: (message: string) => Promise<boolean>;
  done: (ok: boolean) => void;
}

const useConfirmStore = create<ConfirmState>((set, get) => ({
  message: null,
  resolve: null,
  ask: (message) => new Promise((resolve) => set({ message, resolve })),
  done: (ok) => {
    get().resolve?.(ok);
    set({ message: null, resolve: null });
  },
}));

export const confirmAction = (message: string) => useConfirmStore.getState().ask(message);

export function ConfirmHost() {
  const { message, done } = useConfirmStore();
  const t = useT();
  return (
    <Modal open={!!message} onClose={() => done(false)} title={t("common.delete")}
      footer={<><button className="btn-glass" onClick={() => done(false)}>{t("common.cancel")}</button>
        <button className="btn-danger" onClick={() => done(true)}>{t("common.yes")}</button></>}>
      <p className="text-sm text-slate-300">{message}</p>
    </Modal>
  );
}

/* ------------------------------------------------------------------ OTP input */
export function OtpInput({ value, onChange, length = 6, onComplete, autoFocus = true }: {
  value: string; onChange: (v: string) => void; length?: number; onComplete?: (v: string) => void; autoFocus?: boolean;
}) {
  const refs = useRef<(HTMLInputElement | null)[]>([]);
  const digits = Array.from({ length }, (_, i) => value[i] || "");
  const update = (next: string) => {
    const clean = next.replace(/\D/g, "").slice(0, length);
    onChange(clean);
    if (clean.length === length) onComplete?.(clean);
  };
  const onKey = (i: number, e: KeyboardEvent<HTMLInputElement>) => {
    if (e.key === "Backspace" && !digits[i] && i > 0) refs.current[i - 1]?.focus();
    if (e.key === "ArrowLeft" && i > 0) refs.current[i - 1]?.focus();
    if (e.key === "ArrowRight" && i < length - 1) refs.current[i + 1]?.focus();
  };
  const onPaste = (e: ClipboardEvent) => {
    e.preventDefault();
    update(e.clipboardData.getData("text"));
  };
  return (
    <div className="flex justify-center gap-2 sm:gap-3" onPaste={onPaste}>
      {digits.map((digit, i) => (
        <input key={i} ref={(el) => (refs.current[i] = el)} value={digit} inputMode="numeric" maxLength={1}
          autoFocus={autoFocus && i === 0} aria-label={`digit ${i + 1}`}
          onKeyDown={(e) => onKey(i, e)}
          onChange={(e) => {
            const char = e.target.value.replace(/\D/g, "").slice(-1);
            const next = digits.map((d, j) => (j === i ? char : d)).join("");
            update(next);
            if (char && i < length - 1) refs.current[i + 1]?.focus();
          }}
          className={cn("h-14 w-11 rounded-2xl border bg-white/[0.06] text-center font-mono text-2xl font-bold text-white outline-none transition sm:h-16 sm:w-14",
            digit ? "border-brand-400/70 shadow-glow" : "border-white/10 focus:border-brand-400/60")} />
      ))}
    </div>
  );
}

/* ------------------------------------------------------------------ language switcher */
export function LanguageSwitcher({ compact = false, onChange }: { compact?: boolean; onChange?: (l: Lang) => void }) {
  const { lang, setLang } = useSession();
  const [open, setOpen] = useState(false);
  const ref = useDismiss(open, () => setOpen(false));
  const t = useT();
  const choose = (l: Lang) => {
    setLang(l);
    setOpen(false);
    onChange?.(l);
  };
  return (
    <div ref={ref} className="relative">
      <button className="btn-glass btn-sm h-9" onClick={() => setOpen((v) => !v)}>
        <Globe className="h-4 w-4" /> {compact ? lang.toUpperCase() : t(`lang.${lang}`)} <ChevronDown className="h-3 w-3 opacity-60" />
      </button>
      <AnimatePresence>
        {open && (
          <motion.div initial={{ opacity: 0, y: -6 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, y: -6 }}
            className="glass-strong absolute right-0 z-40 mt-2 w-40 overflow-hidden p-1.5">
            {(["tg", "ru", "en"] as Lang[]).map((l) => (
              <button key={l} onClick={() => choose(l)}
                className="flex w-full items-center justify-between rounded-xl px-3 py-2 text-sm text-slate-200 hover:bg-white/10">
                <span>{l === "tg" ? "🇹🇯" : l === "ru" ? "🇷🇺" : "🇬🇧"} {t(`lang.${l}`)}</span>
                {lang === l && <Check className="h-4 w-4 text-brand-300" />}
              </button>
            ))}
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}

/* ------------------------------------------------------------------ segmented control */
export function Segmented<T extends string>({ value, options, onChange, className }: {
  value: T; options: { value: T; label: ReactNode }[]; onChange: (v: T) => void; className?: string;
}) {
  return (
    <div className={cn("inline-flex flex-wrap gap-1 rounded-2xl border border-white/10 bg-white/[0.04] p-1", className)}>
      {options.map((o) => (
        <button key={o.value} type="button" onClick={() => onChange(o.value)}
          className={cn("tab py-1.5", value === o.value && "active")}>{o.label}</button>
      ))}
    </div>
  );
}

export function Avatar({ name, src, size = 36 }: { name?: string; src?: string; size?: number }) {
  if (src) return <img src={src} alt="" className="rounded-full object-cover ring-2 ring-white/10" style={{ width: size, height: size }} />;
  const letters = (name || "?").split(/[\s@.]+/).filter(Boolean).slice(0, 2).map((p) => p[0]?.toUpperCase()).join("");
  return (
    <div className="grid place-items-center rounded-full bg-gradient-to-br from-brand-500 to-aqua-500 font-semibold text-white ring-2 ring-white/10"
      style={{ width: size, height: size, fontSize: size * 0.38 }}>{letters}</div>
  );
}
