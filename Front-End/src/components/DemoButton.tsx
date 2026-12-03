import { useQuery } from "@tanstack/react-query";
import { PlayCircle } from "lucide-react";
import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { Spinner } from "@/components/ui";
import { api } from "@/lib/api";
import { notifyError } from "@/lib/hooks";
import { useT } from "@/lib/i18n";
import { useSession } from "@/lib/store";
import { cn } from "@/lib/utils";

/** "Try the demo" — opens a ready account with live sample data (only when the server allows demos). */
export function DemoButton({ className, size = "lg" }: { className?: string; size?: "lg" | "md" }) {
  const t = useT();
  const navigate = useNavigate();
  const setSession = useSession((s) => s.setSession);
  const [busy, setBusy] = useState(false);
  const { data } = useQuery({ queryKey: ["demo-config"], queryFn: () => api.get("/auth/demo/", undefined, false), staleTime: 300_000 });
  if (!data?.enabled) return null;
  const open = async () => {
    setBusy(true);
    try {
      setSession(await api.post("/auth/demo/", {}, false));
      navigate("/dashboard", { replace: true });
    } catch (e) {
      notifyError(e);
    } finally {
      setBusy(false);
    }
  };
  return (
    <button type="button" onClick={open} disabled={busy} className={cn("btn-glass", size === "lg" && "btn-lg", className)}>
      {busy ? <Spinner /> : <PlayCircle className="h-5 w-5 text-aqua-300" />}{busy ? t("demo.preparing") : t("demo.try")}
    </button>
  );
}
