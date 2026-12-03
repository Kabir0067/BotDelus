import { ArrowRight } from "lucide-react";
import { type FormEvent, useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import { Field, Spinner } from "@/components/ui";
import { api } from "@/lib/api";
import { fieldErrors, notifyError } from "@/lib/hooks";
import { useLang, useT } from "@/lib/i18n";
import { getReferral } from "@/lib/referral";
import { AuthShell, GoogleButton, PasswordInput, useFinishAuth } from "./AuthShell";

export default function Register() {
  const t = useT();
  const lang = useLang();
  const navigate = useNavigate();
  const [params] = useSearchParams();
  const finish = useFinishAuth();
  const [form, setForm] = useState({ first_name: "", last_name: "", email: params.get("email") || "", password: "" });
  const [errors, setErrors] = useState<Record<string, string[]>>({});
  const [busy, setBusy] = useState(false);
  const set = (key: string) => (e: { target: { value: string } }) => setForm((f) => ({ ...f, [key]: e.target.value }));

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setErrors({});
    try {
      const res = await api.post("/auth/register/", { ...form, language: lang, ref: getReferral() }, false);
      if (res.verification_required) {
        navigate(`/auth/verify?email=${encodeURIComponent(form.email)}${params.get("next") ? `&next=${params.get("next")}` : ""}`,
          { state: { resendIn: res.resend_in } });
      } else {
        finish({ user: res.user, tokens: res.tokens, is_new_user: true });
      }
    } catch (error) {
      setErrors(fieldErrors(error));
      notifyError(error);
    } finally {
      setBusy(false);
    }
  };

  return (
    <AuthShell title={t("auth.createAccount")} subtitle={t("auth.registerSubtitle")}
      footer={<>{t("auth.haveAccount")} <Link className="font-semibold text-brand-300 hover:text-brand-200" to={`/auth/login${window.location.search}`}>{t("auth.login")}</Link></>}>
      {getReferral() && (
        <div className="mb-5 flex items-center gap-3 rounded-2xl border border-amber-300/30 bg-gradient-to-r from-amber-400/15 to-fuchsia-500/10 px-4 py-3 text-sm text-amber-50">
          <span className="text-2xl">🎁</span><span>{t("wallet.invitedBanner")}</span>
        </div>
      )}
      <form onSubmit={submit} className="space-y-4">
        <div className="grid grid-cols-2 gap-3">
          <Field label={t("auth.firstName")} error={errors.first_name}><input className="input" value={form.first_name} onChange={set("first_name")} autoComplete="given-name" autoFocus /></Field>
          <Field label={t("auth.lastName")} error={errors.last_name}><input className="input" value={form.last_name} onChange={set("last_name")} autoComplete="family-name" /></Field>
        </div>
        <Field label={t("auth.email")} error={errors.email}>
          <input className="input" type="email" value={form.email} onChange={set("email")} autoComplete="email" required />
        </Field>
        <Field label={t("auth.password")} error={errors.password}>
          <PasswordInput value={form.password} onChange={(v) => setForm((f) => ({ ...f, password: v }))} autoComplete="new-password" showStrength />
        </Field>
        <button className="btn-primary w-full py-3" disabled={busy}>
          {busy ? <Spinner /> : <>{t("auth.register")} <ArrowRight className="h-4 w-4" /></>}
        </button>
        <p className="text-center text-xs text-slate-500">{t("auth.terms")}{" "}
          <Link to="/legal/terms" target="_blank" className="text-brand-300 hover:underline">{t("legal.terms")}</Link> ·{" "}
          <Link to="/legal/privacy" target="_blank" className="text-brand-300 hover:underline">{t("legal.privacy")}</Link></p>
      </form>
      <GoogleButton />
    </AuthShell>
  );
}
