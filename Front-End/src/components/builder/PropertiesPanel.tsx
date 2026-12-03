import { Plus, Sparkles, Trash2, X } from "lucide-react";
import { type KeyboardEvent, useState } from "react";
import { Field, Spinner, Switch } from "@/components/ui";
import { api } from "@/lib/api";
import { notifyError } from "@/lib/hooks";
import { useT } from "@/lib/i18n";
import { uid } from "@/lib/utils";

interface FieldSpec {
  name: string;
  type: string;
  label: string;
  required?: boolean;
  default?: any;
  options?: string[];
  help?: string;
  max_length?: number;
}

function ImproveButton({ value, onChange }: { value: string; onChange: (v: string) => void }) {
  const t = useT();
  const [busy, setBusy] = useState(false);
  if (!value?.trim()) return null;
  return (
    <button type="button" className="btn-ghost btn-sm mt-1.5 text-brand-300" disabled={busy}
      onClick={async () => {
        setBusy(true);
        try {
          onChange((await api.post("/ai/tools/text/", { action: "improve", text: value })).result);
        } catch (e) {
          notifyError(e);
        } finally {
          setBusy(false);
        }
      }}>
      {busy ? <Spinner className="h-3.5 w-3.5" /> : <Sparkles className="h-3.5 w-3.5" />} {busy ? t("builder.improving") : t("builder.improve")}
    </button>
  );
}

function ListEditor({ items, onChange, fields, addLabel, makeItem }: {
  items: any[]; onChange: (v: any[]) => void; fields: { key: string; placeholder: string; mono?: boolean }[];
  addLabel: string; makeItem: () => any;
}) {
  return (
    <div className="space-y-2">
      {items.map((item, index) => (
        <div key={item.id ?? index} className="flex gap-2">
          {fields.map((f) => (
            <input key={f.key} className={`input input-sm ${f.mono ? "font-mono text-xs" : ""}`} placeholder={f.placeholder}
              value={item[f.key] ?? ""} onChange={(e) => onChange(items.map((it, i) => (i === index ? { ...it, [f.key]: e.target.value } : it)))} />
          ))}
          <button type="button" className="btn-icon btn-ghost shrink-0" onClick={() => onChange(items.filter((_, i) => i !== index))}><X className="h-4 w-4" /></button>
        </div>
      ))}
      <button type="button" className="btn-glass btn-sm w-full" onClick={() => onChange([...items, makeItem()])}><Plus className="h-3.5 w-3.5" />{addLabel}</button>
    </div>
  );
}

function ChipsEditor({ items, onChange }: { items: string[]; onChange: (v: string[]) => void }) {
  const [draft, setDraft] = useState("");
  const add = () => {
    const value = draft.trim();
    if (value && !items.includes(value)) onChange([...items, value]);
    setDraft("");
  };
  const onKey = (e: KeyboardEvent) => {
    if (e.key === "Enter" || e.key === ",") {
      e.preventDefault();
      add();
    }
  };
  return (
    <div className="rounded-2xl border border-white/10 bg-white/[0.04] p-2">
      <div className="flex flex-wrap gap-1.5">
        {items.map((item) => (
          <span key={item} className="chip">{item}<button type="button" onClick={() => onChange(items.filter((x) => x !== item))}><X className="h-3 w-3" /></button></span>
        ))}
        <input className="min-w-[90px] flex-1 bg-transparent px-1 py-1 text-sm outline-none" value={draft} onChange={(e) => setDraft(e.target.value)}
          onKeyDown={onKey} onBlur={add} placeholder="+" />
      </div>
    </div>
  );
}

function JsonEditor({ value, onChange }: { value: any; onChange: (v: any) => void }) {
  const t = useT();
  const [text, setText] = useState(() => JSON.stringify(value ?? {}, null, 2));
  const [error, setError] = useState(false);
  return (
    <div>
      <textarea className="input min-h-[110px] font-mono text-xs" value={text} onChange={(e) => setText(e.target.value)}
        onBlur={() => {
          try {
            onChange(JSON.parse(text || "{}"));
            setError(false);
          } catch {
            setError(true);
          }
        }} />
      {error && <p className="mt-1 text-xs text-rose-300">{t("builder.jsonInvalid")}</p>}
    </div>
  );
}

export function PropertiesPanel({ node, spec, sequences, onChange, onDelete, onRemoveHandle }: {
  node: any; spec: any; sequences: any[]; onChange: (patch: Record<string, any>) => void; onDelete: () => void;
  onRemoveHandle: (handleId: string) => void;
}) {
  const t = useT();
  const data = node.data;
  const render = (f: FieldSpec) => {
    const value = data[f.name] ?? f.default ?? "";
    const set = (v: any) => onChange({ [f.name]: v });
    switch (f.type) {
      case "textarea":
        return <><textarea className="input min-h-[110px] text-sm" value={value} maxLength={f.max_length} onChange={(e) => set(e.target.value)} />
          <ImproveButton value={value} onChange={set} /></>;
      case "number":
        return <input className="input input-sm" type="number" value={value} onChange={(e) => set(e.target.value === "" ? "" : Number(e.target.value))} />;
      case "boolean":
        return <Switch checked={!!(data[f.name] ?? f.default)} onChange={set} label={value ? t("common.enabled") : t("common.disabled")} />;
      case "select":
        return (
          <select className="input input-sm" value={value} onChange={(e) => set(e.target.value)}>
            {(f.options ?? []).map((o) => <option key={o} value={o}>{o}</option>)}
          </select>
        );
      case "variable":
        return <input className="input input-sm font-mono" value={value} placeholder="variable_name"
          onChange={(e) => set(e.target.value.replace(/[^a-zA-Z0-9_]/g, "_"))} />;
      case "buttons":
        return <ListEditor items={value || []} addLabel={t("builder.addButton")} fields={[{ key: "label", placeholder: t("builder.label") }]}
          makeItem={() => ({ id: uid("btn"), label: "" })}
          onChange={(items) => {
            const removed = (value || []).filter((b: any) => !items.some((x: any) => x.id === b.id));
            removed.forEach((b: any) => onRemoveHandle(b.id));
            set(items);
          }} />;
      case "link_buttons":
        return <ListEditor items={value || []} addLabel={t("builder.addLink")}
          fields={[{ key: "label", placeholder: t("builder.label") }, { key: "url", placeholder: "https://", mono: true }]}
          makeItem={() => ({ label: "", url: "https://" })} onChange={set} />;
      case "string_list":
        return <ChipsEditor items={Array.isArray(value) ? value : []} onChange={set} />;
      case "keyvalue": {
        const entries = Object.entries(value || {}).map(([key, val]) => ({ key, value: val }));
        return <ListEditor items={entries} addLabel={t("builder.addItem")}
          fields={[{ key: "key", placeholder: t("builder.key"), mono: true }, { key: "value", placeholder: t("builder.value") }]}
          makeItem={() => ({ key: "", value: "" })}
          onChange={(items) => set(Object.fromEntries(items.filter((i: any) => i.key).map((i: any) => [i.key, i.value])))} />;
      }
      case "json":
        return <JsonEditor value={value} onChange={set} />;
      case "sequence":
        return (
          <select className="input input-sm" value={value} onChange={(e) => set(e.target.value)}>
            <option value="">{t("builder.chooseSequence")}</option>
            {sequences.map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}
          </select>
        );
      default:
        return <input className="input input-sm" value={value} maxLength={f.max_length} onChange={(e) => set(e.target.value)} />;
    }
  };

  return (
    <div className="space-y-5">
      <div className="flex items-start gap-3">
        <div className="h-10 w-1 rounded-full" style={{ background: spec?.color }} />
        <div className="min-w-0 flex-1">
          <div className="font-semibold text-white">{spec?.label}</div>
          <div className="mt-0.5 text-xs leading-snug text-slate-400">{spec?.description}</div>
        </div>
        {data.nodeType !== "start" && (
          <button className="btn-icon btn-danger shrink-0" title={t("builder.deleteBlock")} onClick={onDelete}><Trash2 className="h-4 w-4" /></button>
        )}
      </div>
      {(spec?.fields ?? []).map((f: FieldSpec) => (
        <Field key={f.name} label={<>{f.label}{f.required && <span className="text-rose-300"> *</span>}</>} hint={f.help}>
          {render(f)}
        </Field>
      ))}
      <div className="text-[11px] text-slate-600">id: <span className="font-mono">{node.id}</span></div>
    </div>
  );
}
