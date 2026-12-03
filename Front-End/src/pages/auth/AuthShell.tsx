import { GoogleLogin, GoogleOAuthProvider } from "@react-oauth/google";
import { useQuery } from "@tanstack/react-query";
import { motion } from "framer-motion";
import { CheckCircle2, Eye, EyeOff } from "lucide-react";
import { type ReactNode, useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import { LanguageSwitcher, Logo } from "@/components/ui";
import { api } from "@/lib/api";
import { notifyError } from "@/lib/hooks";
import { useLang, useT } from "@/lib/i18n";
import { getReferral } from "@/lib/referral";
import { type AuthPayload, useSession } from "@/lib/store";
import { cn } from "@/lib/utils";

export function useFinishAuth() {
  const navigate = useNavigate();
  const [params] = useSearchParams();
  const setSession = useSession((s) => s.setSession);
  return (payload: AuthPayload) => {
    setSession(payload);
    const next = params.get("next");
    navigate(next && next.startsWith("/") ? next : payload.is_new_user ? "/bots/new" : "/dashboard", { replace: true });
  };
}

export function AuthShell({ title, subtitle, children, footer }: {
  title: ReactNode; subtitle?: ReactNode; children: ReactNode; footer?: ReactNode;
}) {
  const t = useT();
  return (
    <div className="grid min-h-screen lg:grid-cols-[1fr_1.05fr]">
      <div className="relative hidden flex-col justify-between overflow-hidden p-10 lg:flex">
        <Link to="/"><Logo /></Link>
        <div className="relative max-w-md">
          <h2 className="text-4xl font-bold leading-tight text-white">{t("auth.sideTitle")}</h2>
          <ul className="mt-8 space-y-4">
            {["sidePoint1", "sidePoint2", "sidePoint3"].map((k, i) => (
              <motion.li key={k} initial={{ opacity: 0, x: -16 }} animate={{ opacity: 1, x: 0 }} transition={{ delay: 0.15 * i + 0.2 }}
                className="glass flex items-center gap-3 rounded-2xl px-4 py-3.5 text-slate-200">
                <CheckCircle2 className="h-5 w-5 shrink-0 text-aqua-300" /> {t(`auth.${k}`)}
              </motion.li>
            ))}
          </ul>
        </div>
        <p className="text-sm text-slate-500">© {new Date().getFullYear()} BotDelus</p>
      </div>
      <div className="flex flex-col p-4 sm:p-8">
        <div className="flex items-center justify-between">
          <Link to="/" className="lg:hidden"><Logo /></Link>
          <div className="ml-auto"><LanguageSwitcher /></div>
        </div>
        <div className="flex flex-1 items-center justify-center py-10">
          <motion.div initial={{ opacity: 0, y: 20 }} animate={{ opacity: 1, y: 0 }} className="glass-strong glass-shine w-full max-w-[440px] p-7 sm:p-9">
            <h1 className="text-2xl font-bold text-white">{title}</h1>
            {subtitle && <p className="mt-2 text-sm text-slate-400">{subtitle}</p>}
            <div className="mt-7">{children}</div>
            {footer && <div className="mt-7 text-center text-sm text-slate-400">{footer}</div>}
          </motion.div>
        </div>
      </div>
    </div>
  );
}

export function PasswordInput({ value, onChange, placeholder, autoComplete = "current-password", showStrength = false }: {
  value: string; onChange: (v: string) => void; placeholder?: string; autoComplete?: string; showStrength?: boolean;
}) {
  const [visible, setVisible] = useState(false);
  const t = useT();
  const lang = useLang();
  const score = [value.length >= 8, /[A-ZА-Я]/.test(value) && /[a-zа-я]/.test(value), /\d/.test(value), /[^\w\s]/.test(value) || value.length >= 12]
    .filter(Boolean).length;
  const labels = (lang === "ru"
    ? ["Слабый", "Средний", "Хороший", "Надёжный"]
    : lang === "tg"
      ? ["Заиф", "Миёна", "Хуб", "Боэътимод"]
      : ["Weak", "Fair", "Good", "Strong"]);
  return (
    <div>
      <div className="relative">
        <input className="input pr-12" type={visible ? "text" : "password"} value={value} placeholder={placeholder}
          autoComplete={autoComplete} onChange={(e) => onChange(e.target.value)} required />
        <button type="button" className="absolute right-3 top-1/2 -translate-y-1/2 text-slate-400 hover:text-white" onClick={() => setVisible((v) => !v)}>
          {visible ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
        </button>
      </div>
      {showStrength && value && (
        <div className="mt-2 flex items-center gap-2">
          <div className="flex flex-1 gap-1">
            {[0, 1, 2, 3].map((i) => (
              <span key={i} className={cn("h-1.5 flex-1 rounded-full transition",
                i < score ? ["bg-rose-400", "bg-amber-400", "bg-sky-400", "bg-emerald-400"][score - 1] : "bg-white/10")} />
            ))}
          </div>
          <span className="w-20 text-right text-xs text-slate-400">{labels[Math.max(0, score - 1)]}</span>
        </div>
      )}
      {showStrength && !value && <p className="mt-1.5 text-xs text-slate-500">{t("auth.passwordHint")}</p>}
    </div>
  );
}

export function GoogleButton() {
  const t = useT();
  const lang = useLang();
  const finish = useFinishAuth();
  const { data } = useQuery({ queryKey: ["google-config"], queryFn: () => api.get("/auth/google/config/", undefined, false), staleTime: Infinity });
  if (!data?.enabled) return null;
  return (
    <div>
      <div className="my-6 flex items-center gap-3 text-xs uppercase tracking-wider text-slate-500">
        <span className="h-px flex-1 bg-white/10" /> {t("auth.orContinue")} <span className="h-px flex-1 bg-white/10" />
      </div>
      <GoogleOAuthProvider clientId={data.client_id}>
        <div className="flex justify-center [&_iframe]:!rounded-2xl">
          <GoogleLogin theme="filled_black" shape="pill" size="large" text="continue_with" locale={lang} width="360"
            onSuccess={async (res) => {
              try {
                finish(await api.post("/auth/google/", { credential: res.credential, language: lang, ref: getReferral() }, false));
              } catch (e) {
                notifyError(e);
              }
            }}
            onError={() => undefined} />
        </div>
      </GoogleOAuthProvider>
    </div>
  );
}
