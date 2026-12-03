import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Clock, Pencil, Plus, Trash2, X, Zap } from "lucide-react";
import { type FormEvent, useState } from "react";
import { useParams } from "react-router-dom";
import { toast } from "sonner";
import { Badge, confirmAction, EmptyState, Field, Modal, Spinner, Switch } from "@/components/ui";
import { api } from "@/lib/api";
import { notifyError } from "@/lib/hooks";
import { useT } from "@/lib/i18n";
import { cn } from "@/lib/utils";

interface Step { delay_minutes: number; text: string }

const UNITS = [{ key: "m", mult: 1 }, { key: "h", mult: 60 }, { key: "d", mult: 1440 }];

function humanDelay(minutes: number) {
  if (minutes >= 1440 && minutes % 1440 === 0) return `${minutes / 1440}d`;
  if (minutes >= 60 && minutes % 60 === 0) return `${minutes / 60}h`;
  return `${minutes}m`;
}

function DelayInput({ minutes, onChange }: { minutes: number; onChange: (m: number) => void }) {
  const unit = minutes >= 1440 && minutes % 1440 === 0 ? UNITS[2] : minutes >= 60 && minutes % 60 === 0 ? UNITS[1] : UNITS[0];
  const [mult, setMult] = useState(unit.mult);
  const value = Math.round(minutes / mult);
  return (
    <div className="flex gap-1.5">
      <input type="number" min={0} className="input input-sm w-20" value={value} onChange={(e) => onChange(Math.max(0, Number(e.target.value)) * mult)} />
      <select className="input input-sm w-20" value={mult} onChange={(e) => { const m = Number(e.target.value); setMult(m); onChange(value * m); }}>
        {UNITS.map((u) => <option key={u.key} value={u.mult}>{u.key}</option>)}
      </select>
    </div>
  );
}

function Editor({ botId, sequence, onClose }: { botId: string; sequence: any | null; onClose: () => void }) {
  const t = useT();
  const qc = useQueryClient();
  const [name, setName] = useState(sequence?.name ?? "");
  const [trigger, setTrigger] = useState(sequence?.trigger ?? "manual");
  const [active, setActive] = useState(sequence?.is_active ?? true);
  const [steps, setSteps] = useState<Step[]>(sequence?.steps?.map((s: any) => ({ delay_minutes: s.delay_minutes, text: s.text })) ?? [{ delay_minutes: 60, text: "" }]);
  const [busy, setBusy] = useState(false);

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    setBusy(true);
    try {
      const body = { name, trigger, is_active: active, steps: steps.filter((s) => s.text.trim()) };
      if (sequence) await api.patch(`/bots/${botId}/sequences/${sequence.id}/`, body);
      else await api.post(`/bots/${botId}/sequences/`, body);
      toast.success(t("common.saved"));
      qc.invalidateQueries({ queryKey: ["sequences", botId] });
      onClose();
    } catch (error) {
      notifyError(error);
    } finally {
      setBusy(false);
    }
  };

  return (
    <Modal open onClose={onClose} title={sequence ? sequence.name : t("automations.new")} wide>
      <form onSubmit={submit} className="space-y-5">
        <div className="grid gap-4 sm:grid-cols-2">
          <Field label={t("automations.name")}><input className="input" value={name} onChange={(e) => setName(e.target.value)} required /></Field>
          <Field label={t("automations.trigger")}>
            <select className="input" value={trigger} onChange={(e) => setTrigger(e.target.value)}>
              <option value="manual">{t("automations.manual")}</option>
              <option value="first_message">{t("automations.firstMessage")}</option>
            </select>
          </Field>
        </div>
        <Switch checked={active} onChange={setActive} label={active ? t("common.enabled") : t("common.disabled")} />
        <div>
          <span className="field-label">{t("automations.steps")}</span>
          <ol className="relative space-y-4 border-l border-dashed border-white/15 pl-6">
            {steps.map((step, i) => (
              <li key={i} className="relative">
                <span className="absolute -left-[35px] top-2 grid h-6 w-6 place-items-center rounded-full bg-gradient-to-br from-brand-500 to-aqua-500 text-[11px] font-bold text-white">{i + 1}</span>
                <div className="rounded-2xl border border-white/10 bg-white/[0.04] p-3">
                  <div className="mb-2 flex items-center gap-2 text-xs text-slate-400">
                    <Clock className="h-3.5 w-3.5" />{t("automations.after")}
                    <DelayInput minutes={step.delay_minutes} onChange={(m) => setSteps(steps.map((s, j) => (j === i ? { ...s, delay_minutes: m } : s)))} />
                    <button type="button" className="btn-icon btn-ghost ml-auto" onClick={() => setSteps(steps.filter((_, j) => j !== i))}><X className="h-4 w-4" /></button>
                  </div>
                  <textarea className="input min-h-[80px] text-sm" placeholder={t("automations.stepText")} value={step.text}
                    onChange={(e) => setSteps(steps.map((s, j) => (j === i ? { ...s, text: e.target.value } : s)))} />
                </div>
              </li>
            ))}
          </ol>
          <button type="button" className="btn-glass btn-sm mt-3" disabled={steps.length >= 30}
            onClick={() => setSteps([...steps, { delay_minutes: 1440, text: "" }])}><Plus className="h-3.5 w-3.5" />{t("automations.addStep")}</button>
        </div>
        <div className="flex justify-end gap-2">
          <button type="button" className="btn-glass" onClick={onClose}>{t("common.cancel")}</button>
          <button className="btn-primary" disabled={busy || !name.trim() || !steps.some((s) => s.text.trim())}>{busy && <Spinner />}{t("common.save")}</button>
        </div>
      </form>
    </Modal>
  );
}

export default function Automations() {
  const t = useT();
  const { botId = "" } = useParams();
  const qc = useQueryClient();
  const [editing, setEditing] = useState<any | null | undefined>(undefined);
  const { data } = useQuery({ queryKey: ["sequences", botId], queryFn: () => api.get(`/bots/${botId}/sequences/`, { page_size: 100 }) });
  const list: any[] = Array.isArray(data) ? data : data?.results ?? [];

  return (
    <div className="space-y-6">
      <div className="flex flex-col justify-between gap-4 md:flex-row md:items-center">
        <div>
          <h2 className="text-xl font-bold text-white">{t("automations.title")}</h2>
          <p className="mt-1 text-sm text-slate-400">{t("automations.subtitle")}</p>
        </div>
        <button className="btn-primary" onClick={() => setEditing(null)}><Plus className="h-4 w-4" />{t("automations.new")}</button>
      </div>
      {!list.length && <EmptyState icon={<Zap className="h-8 w-8" />} title={t("common.empty")} text={t("automations.subtitle")}
        action={<button className="btn-primary" onClick={() => setEditing(null)}><Plus className="h-4 w-4" />{t("automations.new")}</button>} />}
      <div className="grid gap-4 lg:grid-cols-2">
        {list.map((s) => (
          <div key={s.id} className="glass glass-hover p-5">
            <div className="flex items-start justify-between gap-3">
              <div className="min-w-0">
                <div className="flex items-center gap-2">
                  <span className={cn("h-2 w-2 rounded-full", s.is_active ? "bg-emerald-400" : "bg-slate-500")} />
                  <h3 className="truncate font-sans text-base font-semibold text-white">{s.name}</h3>
                </div>
                <div className="mt-1 text-xs text-slate-400">{s.trigger === "first_message" ? t("automations.firstMessage") : t("automations.manual")}</div>
              </div>
              <div className="flex shrink-0 gap-1">
                <button className="btn-icon btn-ghost" onClick={() => setEditing(s)}><Pencil className="h-4 w-4" /></button>
                <button className="btn-icon btn-ghost" onClick={async () => {
                  if (await confirmAction(t("common.confirmDelete"))) { await api.del(`/bots/${botId}/sequences/${s.id}/`); qc.invalidateQueries({ queryKey: ["sequences", botId] }); }
                }}><Trash2 className="h-4 w-4" /></button>
              </div>
            </div>
            <div className="mt-4 flex flex-wrap items-center gap-1.5">
              {(s.steps ?? []).map((step: any, i: number) => (
                <span key={step.id ?? i} className="flex items-center gap-1.5">
                  {i > 0 && <span className="h-px w-3 bg-white/20" />}
                  <span className="chip py-1" title={step.text}><Clock className="h-3 w-3" />{humanDelay(step.delay_minutes)}</span>
                </span>
              ))}
            </div>
            <div className="mt-4 flex gap-2 text-xs">
              <Badge tone="green">{t("automations.activeCount", { n: s.subscribers?.active ?? 0 })}</Badge>
              {!!s.subscribers?.completed && <Badge>{t("common.done")}: {s.subscribers.completed}</Badge>}
            </div>
          </div>
        ))}
      </div>
      {editing !== undefined && <Editor botId={botId} sequence={editing} onClose={() => setEditing(undefined)} />}
    </div>
  );
}
