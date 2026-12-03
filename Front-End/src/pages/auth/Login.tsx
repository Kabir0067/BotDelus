import { ArrowRight } from "lucide-react";
import { type FormEvent, useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import { Field, Spinner } from "@/components/ui";
import { api, ApiError } from "@/lib/api";
import { notifyError } from "@/lib/hooks";
import { useT } from "@/lib/i18n";
import { DemoButton } from "@/components/DemoButton";
import { AuthShell, GoogleButton, PasswordInput, useFinishAuth } from "./AuthShell";

export default function Login() {
  const t = useT();
  const navigate = useNavigate();
  const [params] = useSearchParams();
  const finish = useFinishAuth();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [busy, setBusy] = useState(false);

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    setBusy(true);
    try {
      finish(await api.post("/auth/login/", { email, password }, false));
    } catch (error) {
      if (error instanceof ApiError && error.code === "auth.email_not_verified") {
        navigate(`/auth/verify?email=${encodeURIComponent(email)}${params.get("next") ? `&next=${params.get("next")}` : ""}`);
      }
      notifyError(error);
    } finally {
      setBusy(false);
    }
  };

  return (
    <AuthShell title={t("auth.welcome")} subtitle={t("auth.loginSubtitle")}
      footer={<>{t("auth.noAccount")} <Link className="font-semibold text-brand-300 hover:text-brand-200" to={`/auth/register${window.location.search}`}>{t("auth.register")}</Link></>}>
      <form onSubmit={submit} className="space-y-4">
        <Field label={t("auth.email")}>
          <input className="input" type="email" autoComplete="email" value={email} onChange={(e) => setEmail(e.target.value)} required autoFocus />
        </Field>
        <Field label={<span className="flex justify-between">{t("auth.password")}
          <Link to="/auth/forgot-password" className="normal-case tracking-normal text-brand-300 hover:text-brand-200">{t("auth.forgot")}</Link></span>}>
          <PasswordInput value={password} onChange={setPassword} />
        </Field>
        <button className="btn-primary w-full py-3" disabled={busy}>
          {busy ? <Spinner /> : <>{t("auth.login")} <ArrowRight className="h-4 w-4" /></>}
        </button>
      </form>
      <GoogleButton />
      <DemoButton size="md" className="mt-3 w-full" />
    </AuthShell>
  );
}
