import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Check, Copy, KeyRound, Mail, Plus, Trash2, UserPlus, Users } from "lucide-react";
import { type FormEvent, useState } from "react";
import { toast } from "sonner";
import { Avatar, Badge, Card, confirmAction, Field, Modal, PageHeader, Spinner } from "@/components/ui";
import { api } from "@/lib/api";
import { notifyError } from "@/lib/hooks";
import { useLang, useT } from "@/lib/i18n";
import { useSession } from "@/lib/store";
import { copyText, formatDate, timeAgo } from "@/lib/utils";

const ROLE_TONE: Record<string, any> = { owner: "brand", admin: "aqua", editor: "green", viewer: "slate" };
const ASSIGNABLE = ["admin", "editor", "viewer"];

export default function Team() {
  const t = useT();
  const lang = useLang();
  const qc = useQueryClient();
  const me = useSession((s) => s.user);
  const workspaceId = useSession((s) => s.workspaceId);
  const { data: current } = useQuery({ queryKey: ["workspace-current", workspaceId], queryFn: () => api.get("/workspaces/current/") });
  const wsId = current?.id ?? workspaceId;
  const base = `/workspaces/${wsId}`;
  const canManage = ["owner", "admin"].includes(current?.role);
  const asList = (d: any) => (Array.isArray(d) ? d : d?.results ?? []);
  const { data: members } = useQuery({ queryKey: ["members", wsId], queryFn: () => api.get(`${base}/members/`), enabled: !!wsId });
  const { data: invites } = useQuery({ queryKey: ["invitations", wsId], queryFn: () => api.get(`${base}/invitations/`), enabled: !!wsId && canManage });
  const { data: keys } = useQuery({ queryKey: ["api-keys", wsId], queryFn: () => api.get(`${base}/api-keys/`), enabled: !!wsId && canManage });

  const [email, setEmail] = useState("");
  const [role, setRole] = useState("editor");
  const [inviting, setInviting] = useState(false);
  const [keyName, setKeyName] = useState("");
  const [newKey, setNewKey] = useState<string | null>(null);
  const [copied, setCopied] = useState(false);

  const invite = async (e: FormEvent) => {
    e.preventDefault();
    setInviting(true);
    try {
      await api.post(`${base}/invitations/`, { email, role });
      toast.success(t("team.invited"));
      setEmail("");
      qc.invalidateQueries({ queryKey: ["invitations", wsId] });
    } catch (error) {
      notifyError(error);
    } finally {
      setInviting(false);
    }
  };

  const createKey = async (e: FormEvent) => {
    e.preventDefault();
    try {
      const res = await api.post(`${base}/api-keys/`, { name: keyName });
      setNewKey(res.key);
      setKeyName("");
      qc.invalidateQueries({ queryKey: ["api-keys", wsId] });
    } catch (error) {
      notifyError(error);
    }
  };

  const act = async (fn: () => Promise<any>, key: string) => {
    try {
      await fn();
      qc.invalidateQueries({ queryKey: [key, wsId] });
    } catch (error) {
      notifyError(error);
    }
  };

  return (
    <div>
      <PageHeader icon={<Users className="h-6 w-6" />} title={t("team.title")} subtitle={t("team.subtitle")} />
      <div className="grid gap-6 xl:grid-cols-[1fr_380px]">
        <div className="space-y-6">
          <Card>
            <h3 className="mb-4 font-sans text-base font-semibold text-white">{t("team.members")}</h3>
            <div className="divide-y divide-white/[0.06]">
              {asList(members).map((m: any) => (
                <div key={m.id} className="flex items-center gap-3 py-3">
                  <Avatar name={m.user.full_name || m.user.email} src={m.user.avatar_url || undefined} size={40} />
                  <div className="min-w-0 flex-1">
                    <div className="truncate font-medium text-white">{m.user.full_name || m.user.email}
                      {m.user.id === me?.id && <span className="ml-2 text-xs text-slate-500">({t("team.you")})</span>}</div>
                    <div className="truncate text-xs text-slate-500">{m.user.email}</div>
                  </div>
                  {canManage && m.role !== "owner" && m.user.id !== me?.id ? (
                    <select className="input input-sm w-36" value={m.role}
                      onChange={(e) => act(() => api.patch(`${base}/members/${m.id}/`, { role: e.target.value }), "members")}>
                      {ASSIGNABLE.map((r) => <option key={r} value={r}>{t(`team.roles.${r}`)}</option>)}
                    </select>
                  ) : <Badge tone={ROLE_TONE[m.role]}>{t(`team.roles.${m.role}`)}</Badge>}
                  {canManage && m.role !== "owner" && m.user.id !== me?.id && (
                    <button className="btn-icon btn-ghost" onClick={async () => {
                      if (await confirmAction(`${t("common.remove")} ${m.user.email}?`)) act(() => api.del(`${base}/members/${m.id}/`), "members");
                    }}><Trash2 className="h-4 w-4" /></button>
                  )}
                </div>
              ))}
            </div>
          </Card>

          {canManage && !!asList(invites).filter((i: any) => i.status === "pending").length && (
            <Card>
              <h3 className="mb-4 font-sans text-base font-semibold text-white">{t("team.invitations")}</h3>
              <div className="divide-y divide-white/[0.06]">
                {asList(invites).filter((i: any) => i.status === "pending").map((inv: any) => (
                  <div key={inv.id} className="flex items-center gap-3 py-3">
                    <span className="grid h-10 w-10 place-items-center rounded-full bg-white/[0.07] text-slate-300"><Mail className="h-4 w-4" /></span>
                    <div className="min-w-0 flex-1">
                      <div className="truncate text-white">{inv.email}</div>
                      <div className="text-xs text-slate-500">{timeAgo(inv.created_at, lang)}</div>
                    </div>
                    <Badge tone={ROLE_TONE[inv.role]}>{t(`team.roles.${inv.role}`)}</Badge>
                    <button className="btn-icon btn-ghost" onClick={() => act(() => api.del(`${base}/invitations/${inv.id}/`), "invitations")}><Trash2 className="h-4 w-4" /></button>
                  </div>
                ))}
              </div>
            </Card>
          )}

          {canManage && (
            <Card>
              <div className="mb-4 flex items-center gap-2"><KeyRound className="h-4 w-4 text-brand-300" /><h3 className="font-sans text-base font-semibold text-white">{t("team.apiKeys")}</h3></div>
              <form onSubmit={createKey} className="mb-4 flex gap-2">
                <input className="input input-sm" placeholder={t("team.newKey")} value={keyName} onChange={(e) => setKeyName(e.target.value)} required maxLength={80} />
                <button className="btn-glass btn-sm shrink-0"><Plus className="h-3.5 w-3.5" />{t("common.create")}</button>
              </form>
              <div className="divide-y divide-white/[0.06]">
                {asList(keys).filter((k: any) => !k.revoked_at).map((k: any) => (
                  <div key={k.id} className="flex items-center gap-3 py-3 text-sm">
                    <div className="min-w-0 flex-1">
                      <div className="text-white">{k.name}</div>
                      <div className="font-mono text-xs text-slate-500">{k.preview} · {k.last_used_at ? timeAgo(k.last_used_at, lang) : formatDate(k.created_at, lang, false)}</div>
                    </div>
                    <Badge tone={ROLE_TONE[k.role]}>{t(`team.roles.${k.role}`)}</Badge>
                    <button className="btn-icon btn-ghost" onClick={async () => {
                      if (await confirmAction(t("common.confirmDelete"))) act(() => api.del(`${base}/api-keys/${k.id}/`), "api-keys");
                    }}><Trash2 className="h-4 w-4" /></button>
                  </div>
                ))}
              </div>
            </Card>
          )}
        </div>

        {canManage && (
          <Card className="h-fit">
            <div className="mb-4 flex items-center gap-2"><UserPlus className="h-4 w-4 text-brand-300" /><h3 className="font-sans text-base font-semibold text-white">{t("team.invite")}</h3></div>
            <form onSubmit={invite} className="space-y-3">
              <Field label={t("team.inviteEmail")}><input className="input" type="email" value={email} onChange={(e) => setEmail(e.target.value)} required /></Field>
              <Field label={t("team.role")}>
                <select className="input" value={role} onChange={(e) => setRole(e.target.value)}>
                  {ASSIGNABLE.map((r) => <option key={r} value={r}>{t(`team.roles.${r}`)}</option>)}
                </select>
              </Field>
              <button className="btn-primary w-full" disabled={inviting}>{inviting ? <Spinner /> : <Mail className="h-4 w-4" />}{t("team.invite")}</button>
            </form>
          </Card>
        )}
      </div>

      <Modal open={!!newKey} onClose={() => { setNewKey(null); setCopied(false); }} title={t("team.apiKeys")}>
        <p className="mb-3 text-sm text-amber-200">{t("team.keyOnce")}</p>
        <div className="flex gap-2">
          <input className="input font-mono text-xs" readOnly value={newKey ?? ""} onFocus={(e) => e.target.select()} />
          <button className="btn-primary shrink-0" onClick={async () => { await copyText(newKey!); setCopied(true); }}>{copied ? <Check className="h-4 w-4" /> : <Copy className="h-4 w-4" />}</button>
        </div>
      </Modal>
    </div>
  );
}
