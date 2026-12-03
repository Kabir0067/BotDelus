import { useQuery } from "@tanstack/react-query";
import { Users } from "lucide-react";
import { useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { toast } from "sonner";
import { Spinner } from "@/components/ui";
import { api } from "@/lib/api";
import { notifyError } from "@/lib/hooks";
import { useT } from "@/lib/i18n";
import { useSession } from "@/lib/store";
import { AuthShell } from "./AuthShell";

export default function Invitation() {
  const t = useT();
  const { token } = useParams();
  const navigate = useNavigate();
  const { access, setWorkspace } = useSession();
  const [busy, setBusy] = useState(false);
  const { data, isLoading, error } = useQuery({ queryKey: ["invitation", token], queryFn: () => api.get(`/invitations/${token}/`, undefined, false) });

  const accept = async () => {
    setBusy(true);
    try {
      const workspace = await api.post(`/invitations/${token}/accept/`);
      setWorkspace(workspace.id);
      toast.success(t("auth.inviteAccepted"));
      navigate("/dashboard");
    } catch (e) {
      notifyError(e);
    } finally {
      setBusy(false);
    }
  };

  return (
    <AuthShell title={t("auth.inviteTitle")}>
      {isLoading && <div className="flex justify-center py-6"><Spinner className="h-6 w-6" /></div>}
      {error && <p className="text-sm text-rose-300">{(error as Error).message}</p>}
      {data && (
        <div className="text-center">
          <div className="mx-auto mb-5 grid h-16 w-16 place-items-center rounded-3xl bg-gradient-to-br from-brand-500/40 to-aqua-500/30 ring-1 ring-white/15">
            <Users className="h-8 w-8 text-white" />
          </div>
          <p className="text-slate-300">{t("auth.inviteText", { inviter: data.invited_by || "BotDelus", workspace: data.workspace_name, role: t(`team.roles.${data.role}`) })}</p>
          {access ? (
            <button className="btn-primary mt-7 w-full py-3" onClick={accept} disabled={busy || data.status !== "pending"}>
              {busy ? <Spinner /> : t("auth.acceptInvite")}
            </button>
          ) : (
            <>
              <p className="mt-5 text-sm text-slate-400">{t("auth.loginToAccept", { email: data.email })}</p>
              <div className="mt-5 grid grid-cols-2 gap-3">
                <Link className="btn-glass" to={`/auth/login?next=/invitations/${token}`}>{t("auth.login")}</Link>
                <Link className="btn-primary" to={`/auth/register?email=${encodeURIComponent(data.email)}&next=/invitations/${token}`}>{t("auth.register")}</Link>
              </div>
            </>
          )}
        </div>
      )}
    </AuthShell>
  );
}
