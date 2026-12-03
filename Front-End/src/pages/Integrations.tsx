import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Briefcase, Copy, KeyRound, Plug, Plus, Send, Sheet, Trash2, Webhook, Zap } from "lucide-react";
import { type FormEvent, useState } from "react";
import { toast } from "sonner";
import { Guide } from "@/components/Guide";
import { Badge, Card, confirmAction, EmptyState, Field, Modal, PageHeader, Segmented, Spinner } from "@/components/ui";
import { api } from "@/lib/api";
import { notifyError } from "@/lib/hooks";
import { useLang, useT } from "@/lib/i18n";
import { cn, copyText, timeAgo } from "@/lib/utils";

interface FormField { name: string; where: "config" | "secrets"; type?: "text" | "password" | "json" | "select"; options?: string[]; required?: boolean }

const FORMS: Record<string, FormField[]> = {
  google_sheets: [
    { name: "spreadsheet_id", where: "config", required: true },
    { name: "sheet_name", where: "config" },
    { name: "service_account", where: "secrets", type: "json", required: true },
  ],
  bitrix24: [{ name: "webhook_url", where: "secrets", type: "password", required: true }],
  amocrm: [
    { name: "subdomain", where: "config", required: true },
    { name: "domain", where: "config", type: "select", options: ["amocrm.ru", "kommo.com", "amocrm.com"] },
    { name: "access_token", where: "secrets", type: "password", required: true },
    { name: "pipeline_id", where: "config" },
  ],
  webhook: [{ name: "url", where: "config", required: true }],
};

const KIND_STYLE: Record<string, { icon: any; gradient: string }> = {
  google_sheets: { icon: Sheet, gradient: "from-emerald-400 to-green-600" },
  bitrix24: { icon: Briefcase, gradient: "from-sky-400 to-blue-600" },
  amocrm: { icon: Briefcase, gradient: "from-indigo-400 to-blue-700" },
  webhook: { icon: Webhook, gradient: "from-fuchsia-500 to-brand-600" },
};

function ConnectModal({ item, events, onClose }: { item: any; events: string[]; onClose: () => void }) {
  const t = useT();
  const qc = useQueryClient();
  const [name, setName] = useState(item.name);
  const [values, setValues] = useState<Record<string, string>>({ domain: "amocrm.ru", sheet_name: "Sheet1" });
  const [selected, setSelected] = useState<string[]>(["lead.created"]);
  const [busy, setBusy] = useState(false);
  const fields = FORMS[item.kind] ?? [];

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    setBusy(true);
    const config: Record<string, any> = {};
    const secrets: Record<string, any> = {};
    fields.forEach((f) => { if (values[f.name]) (f.where === "config" ? config : secrets)[f.name] = values[f.name]; });
    try {
      await api.post("/integrations/", { kind: item.kind, name, config, secrets, events: selected });
      toast.success(t("common.connected"));
      qc.invalidateQueries({ queryKey: ["integrations"] });
      onClose();
    } catch (error) {
      notifyError(error);
    } finally {
      setBusy(false);
    }
  };

  return (
    <Modal open onClose={onClose} title={`${t("integrations.connect")} · ${item.name}`}>
      <form onSubmit={submit} className="space-y-4">
        <p className="text-sm text-slate-400">{item.description}</p>
        <Guide id={item.kind} defaultOpen />
        <Field label={t("common.name")}><input className="input input-sm" value={name} onChange={(e) => setName(e.target.value)} required /></Field>
        {fields.map((f) => (
          <Field key={f.name} label={<>{t(`integrations.fields.${f.name}`) || f.name}{f.required && <span className="text-rose-300"> *</span>}</>}>
            {f.type === "json" ? (
              <textarea className="input min-h-[120px] font-mono text-xs" placeholder='{"type": "service_account", "client_email": "...", "private_key": "..."}'
                value={values[f.name] ?? ""} onChange={(e) => setValues({ ...values, [f.name]: e.target.value })} required={f.required} />
            ) : f.type === "select" ? (
              <select className="input input-sm" value={values[f.name] ?? ""} onChange={(e) => setValues({ ...values, [f.name]: e.target.value })}>
                {f.options!.map((o) => <option key={o}>{o}</option>)}
              </select>
            ) : (
              <input className="input input-sm font-mono" type={f.type === "password" ? "password" : "text"} value={values[f.name] ?? ""}
                onChange={(e) => setValues({ ...values, [f.name]: e.target.value })} required={f.required} placeholder={f.name === "url" || f.name === "webhook_url" ? "https://" : undefined} />
            )}
          </Field>
        ))}
        <Field label={t("integrations.events")}>
          <div className="flex flex-wrap gap-2">
            {events.map((ev) => {
              const on = selected.includes(ev);
              return (
                <button key={ev} type="button" onClick={() => setSelected(on ? selected.filter((x) => x !== ev) : [...selected, ev])}
                  className={cn("rounded-full border px-3 py-1.5 text-xs transition", on ? "border-brand-400/60 bg-brand-500/20 text-white" : "border-white/10 text-slate-400 hover:bg-white/[0.05]")}>
                  {t(`integrations.eventNames.${ev}`)}
                </button>
              );
            })}
          </div>
        </Field>
        <div className="flex justify-end gap-2 pt-2">
          <button type="button" className="btn-glass" onClick={onClose}>{t("common.cancel")}</button>
          <button className="btn-primary" disabled={busy || !selected.length}>{busy && <Spinner />}{t("integrations.connect")}</button>
        </div>
      </form>
    </Modal>
  );
}

function Connectors() {
  const t = useT();
  const lang = useLang();
  const qc = useQueryClient();
  const [connecting, setConnecting] = useState<any>(null);
  const [testing, setTesting] = useState<string | null>(null);
  const { data: catalog } = useQuery({ queryKey: ["integration-catalog", lang], queryFn: () => api.get("/integrations/catalog/") });
  const { data } = useQuery({ queryKey: ["integrations"], queryFn: () => api.get("/integrations/", { page_size: 100 }) });
  const list: any[] = Array.isArray(data) ? data : data?.results ?? [];

  const test = async (id: string) => {
    setTesting(id);
    try {
      const res = await api.post(`/integrations/${id}/test/`, {});
      if (res.status === "success" || res.status === "ok") toast.success(t("integrations.testOk"));
      else toast.error(t("integrations.testFail", { error: res.error || res.status }));
      qc.invalidateQueries({ queryKey: ["integrations"] });
    } catch (e) {
      notifyError(e);
    } finally {
      setTesting(null);
    }
  };

  return (
    <div className="space-y-8">
      <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-4">
        {(catalog?.integrations ?? []).map((item: any) => {
          const style = KIND_STYLE[item.kind] ?? KIND_STYLE.webhook;
          return (
            <div key={item.kind} className="glass glass-hover flex flex-col p-5">
              <span className={cn("mb-4 grid h-12 w-12 place-items-center rounded-2xl bg-gradient-to-br text-white shadow-glow", style.gradient)}><style.icon className="h-6 w-6" /></span>
              <h3 className="font-sans text-base font-semibold text-white">{item.name}</h3>
              <p className="mt-1 flex-1 text-sm text-slate-400">{item.description}</p>
              <button className="btn-glass btn-sm mt-4" onClick={() => setConnecting(item)}><Plus className="h-3.5 w-3.5" />{t("integrations.connect")}</button>
            </div>
          );
        })}
      </div>

      <div>
        <h2 className="mb-4 text-lg font-bold text-white">{t("integrations.connected")}</h2>
        {!list.length && <EmptyState icon={<Plug className="h-8 w-8" />} title={t("common.empty")} text={t("integrations.subtitle")} />}
        <div className="space-y-3">
          {list.map((it) => {
            const style = KIND_STYLE[it.kind] ?? KIND_STYLE.webhook;
            return (
              <div key={it.id} className="glass flex flex-col gap-4 p-4 md:flex-row md:items-center">
                <span className={cn("grid h-10 w-10 shrink-0 place-items-center rounded-xl bg-gradient-to-br text-white", style.gradient)}><style.icon className="h-5 w-5" /></span>
                <div className="min-w-0 flex-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="font-medium text-white">{it.name}</span>
                    {it.last_status === "failed" ? <Badge tone="red">{t("common.error")}</Badge> : it.last_success_at ? <Badge tone="green">OK</Badge> : <Badge>{t("common.new")}</Badge>}
                  </div>
                  <div className="mt-1 flex flex-wrap gap-1.5">{(it.events ?? []).map((ev: string) => <span key={ev} className="chip py-0.5 text-[11px]">{t(`integrations.eventNames.${ev}`)}</span>)}</div>
                  {it.last_success_at && <div className="mt-1 text-xs text-slate-500">{t("integrations.lastOk")}: {timeAgo(it.last_success_at, lang)}</div>}
                  {it.last_error && <div className="mt-1 text-xs text-rose-300">{it.last_error}</div>}
                  {it.info?.signing_secret && (
                    <button className="mt-1 flex items-center gap-1 text-xs text-slate-400 hover:text-white" onClick={async () => { await copyText(it.info.signing_secret); toast.success(t("common.copied")); }}>
                      <Copy className="h-3 w-3" />{t("integrations.signingSecret")}
                    </button>
                  )}
                </div>
                <div className="flex gap-2">
                  <button className="btn-glass btn-sm" disabled={testing === it.id} onClick={() => test(it.id)}>{testing === it.id ? <Spinner /> : <Send className="h-3.5 w-3.5" />}{t("integrations.test")}</button>
                  <button className="btn-icon btn-ghost" onClick={async () => {
                    if (await confirmAction(t("common.confirmDelete"))) { await api.del(`/integrations/${it.id}/`); qc.invalidateQueries({ queryKey: ["integrations"] }); }
                  }}><Trash2 className="h-4 w-4" /></button>
                </div>
              </div>
            );
          })}
        </div>
      </div>
      {connecting && <ConnectModal item={connecting} events={catalog?.events ?? []} onClose={() => setConnecting(null)} />}
    </div>
  );
}

function AIKeys() {
  const t = useT();
  const qc = useQueryClient();
  const { data: providers = [] } = useQuery<any[]>({ queryKey: ["ai-providers"], queryFn: () => api.get("/ai/providers/") });
  const { data } = useQuery({ queryKey: ["ai-credentials"], queryFn: () => api.get("/ai/credentials/") });
  const list: any[] = Array.isArray(data) ? data : data?.results ?? [];
  const [form, setForm] = useState({ provider: "", name: "", api_key: "", default_model: "", base_url: "" });
  const [busy, setBusy] = useState(false);
  const [testing, setTesting] = useState<string | null>(null);
  const provider = providers.find((p) => p.code === form.provider) ?? providers[0];

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    setBusy(true);
    try {
      const body: Record<string, any> = { ...form, provider: form.provider || provider?.code, name: form.name || provider?.name };
      if (!body.base_url) delete body.base_url;
      await api.post("/ai/credentials/", body);
      setForm({ provider: form.provider, name: "", api_key: "", default_model: "", base_url: "" });
      toast.success(t("common.saved"));
      qc.invalidateQueries({ queryKey: ["ai-credentials"] });
    } catch (error) {
      notifyError(error);
    } finally {
      setBusy(false);
    }
  };

  const test = async (id: string) => {
    setTesting(id);
    try {
      const res = await api.post(`/ai/credentials/${id}/test/`, {});
      res.ok ? toast.success(`✅ ${res.model} · ${res.latency_ms} ms`) : toast.error(res.error || t("common.error"));
      qc.invalidateQueries({ queryKey: ["ai-credentials"] });
    } catch (e) {
      notifyError(e);
    } finally {
      setTesting(null);
    }
  };

  return (
    <div className="grid gap-6 lg:grid-cols-[1fr_400px]">
      <div className="space-y-3">
        {!list.length && <EmptyState icon={<KeyRound className="h-8 w-8" />} title={t("common.empty")} text={t("integrations.aiKeysDesc")} />}
        {list.map((c) => (
          <div key={c.id} className="glass flex items-center gap-4 p-4">
            <span className="grid h-10 w-10 shrink-0 place-items-center rounded-xl bg-gradient-to-br from-brand-500 to-aqua-500 text-white"><KeyRound className="h-5 w-5" /></span>
            <div className="min-w-0 flex-1">
              <div className="flex flex-wrap items-center gap-2">
                <span className="font-medium text-white">{c.name}</span>
                <Badge tone="brand">{c.provider}</Badge>
                {c.last_tested_at && (c.last_test_ok ? <Badge tone="green">OK</Badge> : <Badge tone="red">{t("common.error")}</Badge>)}
              </div>
              <div className="mt-0.5 font-mono text-xs text-slate-500">{c.masked_key}{c.default_model && ` · ${c.default_model}`}</div>
              {c.last_error && !c.last_test_ok && <div className="mt-1 text-xs text-rose-300">{c.last_error}</div>}
            </div>
            <button className="btn-glass btn-sm" disabled={testing === c.id} onClick={() => test(c.id)}>{testing === c.id ? <Spinner /> : <Zap className="h-3.5 w-3.5" />}{t("common.test")}</button>
            <button className="btn-icon btn-ghost" onClick={async () => {
              if (await confirmAction(t("common.confirmDelete"))) { await api.del(`/ai/credentials/${c.id}/`); qc.invalidateQueries({ queryKey: ["ai-credentials"] }); }
            }}><Trash2 className="h-4 w-4" /></button>
          </div>
        ))}
      </div>
      <Card>
        <h3 className="mb-4 font-sans text-base font-semibold text-white">{t("integrations.addKey")}</h3>
        <Guide id="ai_keys" className="mb-4" />
        <form onSubmit={submit} className="space-y-3">
          <Field label={t("integrations.provider")}>
            <select className="input input-sm" value={form.provider || provider?.code || ""} onChange={(e) => setForm({ ...form, provider: e.target.value })}>
              {providers.map((p) => <option key={p.code} value={p.code}>{p.name}</option>)}
            </select>
            {provider?.keys_url && <a href={provider.keys_url} target="_blank" rel="noreferrer" className="mt-1.5 inline-block text-xs text-brand-300 underline">{provider.keys_url}</a>}
          </Field>
          <Field label={t("integrations.keyName")}><input className="input input-sm" value={form.name} placeholder={provider?.name} onChange={(e) => setForm({ ...form, name: e.target.value })} /></Field>
          <Field label={t("integrations.apiKey")}><input className="input input-sm font-mono" type="password" value={form.api_key} onChange={(e) => setForm({ ...form, api_key: e.target.value })} required /></Field>
          {(form.provider || provider?.code) === "custom" && (
            <Field label="Base URL"><input className="input input-sm font-mono" value={form.base_url} placeholder="https://api.example.com/v1" onChange={(e) => setForm({ ...form, base_url: e.target.value })} required /></Field>
          )}
          <Field label={t("integrations.defaultModel")}>
            <input className="input input-sm font-mono" list="models" value={form.default_model} onChange={(e) => setForm({ ...form, default_model: e.target.value })} />
            <datalist id="models">{(provider?.suggested_models ?? []).map((m: string) => <option key={m} value={m} />)}</datalist>
          </Field>
          <button className="btn-primary w-full" disabled={busy || !form.api_key}>{busy ? <Spinner /> : <Plus className="h-4 w-4" />}{t("integrations.addKey")}</button>
        </form>
      </Card>
    </div>
  );
}

export default function Integrations() {
  const t = useT();
  const [tab, setTab] = useState<"apps" | "ai">("apps");
  return (
    <div>
      <PageHeader icon={<Plug className="h-6 w-6" />} title={t("integrations.title")} subtitle={tab === "apps" ? t("integrations.subtitle") : t("integrations.aiKeysDesc")}
        actions={<Segmented value={tab} onChange={setTab} options={[
          { value: "apps", label: <span className="flex items-center gap-1.5"><Plug className="h-3.5 w-3.5" />CRM · Sheets · Webhook</span> },
          { value: "ai", label: <span className="flex items-center gap-1.5"><KeyRound className="h-3.5 w-3.5" />{t("integrations.aiKeys")}</span> },
        ]} />} />
      {tab === "apps" ? <Connectors /> : <AIKeys />}
    </div>
  );
}
