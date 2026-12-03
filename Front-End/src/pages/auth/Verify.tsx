import { Check, ClipboardPaste, Copy, MailCheck } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { Link, useLocation, useSearchParams } from "react-router-dom";
import { toast } from "sonner";
import { OtpInput, Spinner } from "@/components/ui";
import { api } from "@/lib/api";
import { notifyError } from "@/lib/hooks";
import { useLang, useT } from "@/lib/i18n";
import { copyText } from "@/lib/utils";
import { AuthShell, useFinishAuth } from "./AuthShell";

export function useCountdown(initial: number) {
  const [left, setLeft] = useState(initial);
  useEffect(() => {
    if (left <= 0) return;
    const id = setTimeout(() => setLeft((v) => v - 1), 1000);
    return () => clearTimeout(id);
  }, [left]);
  return [left, setLeft] as const;
}

export default function Verify() {
  const t = useT();
  const lang = useLang();
  const [params] = useSearchParams();
  const location = useLocation();
  const finish = useFinishAuth();
  const email = params.get("email") || "";
  const urlCode = (params.get("code") || "").replace(/\D/g, "").slice(0, 6);
  const [code, setCode] = useState(urlCode);
  const [busy, setBusy] = useState(false);
  const [copied, setCopied] = useState(false);
  const [left, setLeft] = useCountdown((location.state as any)?.resendIn ?? 60);
  const autoTried = useRef(false);

  const verify = async (value = code) => {
    if (value.length < 6) return;
    setBusy(true);
    try {
      finish({ ...(await api.post("/auth/verify-email/", { email, code: value }, false)), is_new_user: true });
    } catch (error) {
      notifyError(error);
      setCode("");
    } finally {
      setBusy(false);
    }
  };

  useEffect(() => {
    if (urlCode.length === 6 && email && !autoTried.current) {
      autoTried.current = true;
      verify(urlCode);
    }
  });

  const resend = async () => {
    try {
      const res = await api.post("/auth/resend-code/", { email, purpose: "verify_email" }, false);
      toast.success(res.detail);
      setLeft(res.resend_in || 60);
    } catch (error) {
      notifyError(error);
    }
  };

  const pasteFromClipboard = async () => {
    try {
      const raw = await navigator.clipboard.readText();
      const digits = raw.replace(/\D/g, "").slice(0, 6);
      if (digits) {
        setCode(digits);
        if (digits.length === 6) verify(digits);
      }
    } catch {
      /* clipboard permission blocked by browser */
    }
  };

  return (
    <AuthShell title={t("auth.verifyTitle")} subtitle={t("auth.verifySubtitle", { email })}
      footer={<>{t("auth.wrongEmail")} <Link to="/auth/register" className="font-semibold text-brand-300">{t("auth.register")}</Link></>}>
      <div className="mb-7 flex justify-center">
        <div className="grid h-16 w-16 animate-float place-items-center rounded-3xl bg-gradient-to-br from-brand-500/40 to-aqua-500/30 text-white ring-1 ring-white/15">
          <MailCheck className="h-8 w-8" />
        </div>
      </div>
      <OtpInput value={code} onChange={setCode} onComplete={verify} />
      <div className="mt-4 flex justify-center gap-2">
        {code.length > 0 && (
          <button type="button" className="btn-glass btn-sm" onClick={async () => {
            await copyText(code);
            setCopied(true);
            setTimeout(() => setCopied(false), 1500);
          }}>
            {copied ? <Check className="h-3.5 w-3.5 text-emerald-300" /> : <Copy className="h-3.5 w-3.5" />}
            {copied ? t("common.copied") : t("common.copy")}
          </button>
        )}
        <button type="button" className="btn-glass btn-sm" onClick={pasteFromClipboard}>
          <ClipboardPaste className="h-3.5 w-3.5" />{t("auth.pasteCode")}
        </button>
      </div>
      <button className="btn-primary mt-5 w-full py-3" disabled={busy || code.length < 6} onClick={() => verify()}>
        {busy ? <Spinner /> : t("auth.verify")}
      </button>
      <div className="mt-5 text-center text-sm">
        {left > 0 ? <span className="text-slate-500">{t("auth.resendIn", { s: left })}</span>
          : <button className="font-semibold text-brand-300 hover:text-brand-200" onClick={resend}>{t("auth.resend")}</button>}
      </div>
      <span className="sr-only">{lang}</span>
    </AuthShell>
  );
}
