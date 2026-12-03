import { KeyRound } from "lucide-react";
import { type FormEvent, useEffect, useRef, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { toast } from "sonner";
import { Field, OtpInput, Spinner } from "@/components/ui";
import { api } from "@/lib/api";
import { notifyError } from "@/lib/hooks";
import { useT } from "@/lib/i18n";
import { AuthShell, PasswordInput, useFinishAuth } from "./AuthShell";
import { useCountdown } from "./Verify";

export default function Forgot() {
  const t = useT();
  const [params] = useSearchParams();
  const finish = useFinishAuth();
  const urlEmail = params.get("email") || "";
  const urlCode = (params.get("code") || "").replace(/\D/g, "").slice(0, 6);
  const [step, setStep] = useState<"email" | "code" | "password">(urlEmail && urlCode ? "code" : "email");
  const [email, setEmail] = useState(urlEmail);
  const [code, setCode] = useState(urlCode);
  const [token, setToken] = useState("");
  const [password, setPassword] = useState("");
  const [confirm, setConfirm] = useState("");
  const [busy, setBusy] = useState(false);
  const [left, setLeft] = useCountdown(0);
  const autoChecked = useRef(false);

  const run = async (fn: () => Promise<void>) => {
    setBusy(true);
    try {
      await fn();
    } catch (error) {
      notifyError(error);
    } finally {
      setBusy(false);
    }
  };

  const sendCode = (e?: FormEvent) => {
    e?.preventDefault();
    run(async () => {
      const res = await api.post("/auth/password/forgot/", { email }, false);
      toast.success(res.detail);
      setLeft(res.resend_in || 60);
      setStep("code");
    });
  };

  const checkCode = (value = code) =>
    run(async () => {
      const res = await api.post("/auth/password/verify-code/", { email, code: value }, false);
      setToken(res.reset_token);
      setStep("password");
    });

  useEffect(() => {
    if (urlEmail && urlCode.length === 6 && !autoChecked.current) {
      autoChecked.current = true;
      checkCode(urlCode);
    }
  });

  const reset = (e: FormEvent) => {
    e.preventDefault();
    if (password !== confirm) {
      toast.error(t("auth.mismatch"));
      return;
    }
    run(async () => {
      const res = await api.post("/auth/password/reset/", { email, reset_token: token, new_password: password }, false);
      toast.success(t("auth.resetDone"));
      finish(res);
    });
  };

  const titles = { email: "auth.forgotTitle", code: "auth.codeTitle", password: "auth.newPasswordTitle" };
  return (
    <AuthShell title={t(titles[step])}
      subtitle={step === "email" ? t("auth.forgotSubtitle") : step === "code" ? t("auth.verifySubtitle", { email }) : t("auth.passwordHint")}
      footer={<Link to="/auth/login" className="font-semibold text-brand-300">{t("auth.backToLogin")}</Link>}>
      {step === "email" && (
        <form onSubmit={sendCode} className="space-y-4">
          <Field label={t("auth.email")}><input className="input" type="email" value={email} onChange={(e) => setEmail(e.target.value)} required autoFocus /></Field>
          <button className="btn-primary w-full py-3" disabled={busy}>{busy ? <Spinner /> : t("auth.sendCode")}</button>
        </form>
      )}
      {step === "code" && (
        <div>
          <div className="mb-7 flex justify-center">
            <div className="grid h-16 w-16 animate-float place-items-center rounded-3xl bg-gradient-to-br from-brand-500/40 to-aqua-500/30 ring-1 ring-white/15">
              <KeyRound className="h-8 w-8 text-white" />
            </div>
          </div>
          <OtpInput value={code} onChange={setCode} onComplete={checkCode} />
          <button className="btn-primary mt-7 w-full py-3" disabled={busy || code.length < 6} onClick={() => checkCode()}>{busy ? <Spinner /> : t("common.continue")}</button>
          <div className="mt-5 text-center text-sm">
            {left > 0 ? <span className="text-slate-500">{t("auth.resendIn", { s: left })}</span>
              : <button className="font-semibold text-brand-300" onClick={() => sendCode()}>{t("auth.resend")}</button>}
          </div>
        </div>
      )}
      {step === "password" && (
        <form onSubmit={reset} className="space-y-4">
          <Field label={t("auth.newPassword")}><PasswordInput value={password} onChange={setPassword} autoComplete="new-password" showStrength /></Field>
          <Field label={t("auth.confirmPassword")}><PasswordInput value={confirm} onChange={setConfirm} autoComplete="new-password" /></Field>
          <button className="btn-primary w-full py-3" disabled={busy}>{busy ? <Spinner /> : t("auth.setPassword")}</button>
        </form>
      )}
    </AuthShell>
  );
}
