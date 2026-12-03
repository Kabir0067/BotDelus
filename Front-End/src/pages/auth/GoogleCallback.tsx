import { useEffect, useRef } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import { Spinner } from "@/components/ui";
import { api } from "@/lib/api";
import { notifyError } from "@/lib/hooks";
import { useLang } from "@/lib/i18n";
import { useFinishAuth } from "./AuthShell";

export default function GoogleCallback() {
  const [params] = useSearchParams();
  const navigate = useNavigate();
  const finish = useFinishAuth();
  const lang = useLang();
  const started = useRef(false);
  useEffect(() => {
    if (started.current) return;
    started.current = true;
    const code = params.get("code");
    if (!code) {
      navigate("/auth/login", { replace: true });
      return;
    }
    api.post("/auth/google/", { code, state: params.get("state") || undefined, language: lang,
      redirect_uri: `${window.location.origin}/auth/google/callback` }, false)
      .then(finish)
      .catch((e) => { notifyError(e); navigate("/auth/login", { replace: true }); });
  }, [params, navigate, finish, lang]);
  return <div className="grid min-h-screen place-items-center text-brand-300"><Spinner className="h-8 w-8" /></div>;
}
