import { useQuery, useQueryClient } from "@tanstack/react-query";
import { BookOpen, FileText, Globe, HelpCircle, Search, Sparkles, Trash2, Type, Upload } from "lucide-react";
import { type FormEvent, useState } from "react";
import { useParams } from "react-router-dom";
import { toast } from "sonner";
import { Badge, Card, confirmAction, EmptyState, Field, Segmented, Spinner } from "@/components/ui";
import { api } from "@/lib/api";
import { notifyError } from "@/lib/hooks";
import { useLang, useT } from "@/lib/i18n";
import { formatDate } from "@/lib/utils";

type Kind = "text" | "url" | "file";

function AddSource({ botId, onDone }: { botId: string; onDone: () => void }) {
  const t = useT();
  const [kind, setKind] = useState<Kind>("text");
  const [title, setTitle] = useState("");
  const [content, setContent] = useState("");
  const [url, setUrl] = useState("");
  const [file, setFile] = useState<File | null>(null);
  const [busy, setBusy] = useState(false);

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    setBusy(true);
    try {
      if (kind === "text") await api.post(`/bots/${botId}/knowledge/text/`, { title, content });
      if (kind === "url") await api.post(`/bots/${botId}/knowledge/url/`, { url, title });
      if (kind === "file" && file) {
        const form = new FormData();
        form.append("file", file);
        form.append("title", title);
        await api.upload(`/bots/${botId}/knowledge/file/`, form);
      }
      setTitle(""); setContent(""); setUrl(""); setFile(null);
      toast.success(t("common.saved"));
      onDone();
    } catch (error) {
      notifyError(error);
    } finally {
      setBusy(false);
    }
  };

  return (
    <form onSubmit={submit} className="space-y-4">
      <Segmented value={kind} onChange={setKind} options={[
        { value: "text", label: <span className="flex items-center gap-1.5"><Type className="h-3.5 w-3.5" />{t("knowledge.text")}</span> },
        { value: "url", label: <span className="flex items-center gap-1.5"><Globe className="h-3.5 w-3.5" />{t("knowledge.url")}</span> },
        { value: "file", label: <span className="flex items-center gap-1.5"><FileText className="h-3.5 w-3.5" />{t("knowledge.file")}</span> },
      ]} />
      {kind !== "url" && <Field label={t("knowledge.titleField")}><input className="input" value={title} onChange={(e) => setTitle(e.target.value)} required={kind === "text"} /></Field>}
      {kind === "text" && <Field label={t("knowledge.content")}><textarea className="input min-h-[160px]" value={content} onChange={(e) => setContent(e.target.value)} required /></Field>}
      {kind === "url" && <Field label={t("knowledge.urlField")}><input className="input" type="url" placeholder="https://" value={url} onChange={(e) => setUrl(e.target.value)} required /></Field>}
      {kind === "file" && (
        <label className="flex cursor-pointer flex-col items-center gap-2 rounded-3xl border-2 border-dashed border-white/15 bg-white/[0.03] px-6 py-10 text-center transition hover:border-brand-400/50">
          <Upload className="h-8 w-8 text-brand-300" />
          <span className="text-sm text-white">{file ? file.name : t("knowledge.addFile")}</span>
          <span className="text-xs text-slate-500">{t("knowledge.fileHint")}</span>
          <input type="file" className="hidden" accept=".pdf,.docx,.txt,.md,.csv,.json,.html,.htm" onChange={(e) => setFile(e.target.files?.[0] ?? null)} />
        </label>
      )}
      <button className="btn-primary w-full" disabled={busy || (kind === "file" && !file)}>{busy ? <Spinner /> : t("common.add")}</button>
    </form>
  );
}

function FaqTab({ botId }: { botId: string }) {
  const t = useT();
  const lang = useLang();
  const qc = useQueryClient();
  const { data } = useQuery({ queryKey: ["faq", botId], queryFn: () => api.get(`/bots/${botId}/faq/`, { page_size: 200 }) });
  const [question, setQuestion] = useState("");
  const [answer, setAnswer] = useState("");
  const [business, setBusiness] = useState("");
  const [generating, setGenerating] = useState(false);
  const refresh = () => qc.invalidateQueries({ queryKey: ["faq", botId] });

  const add = async (e: FormEvent) => {
    e.preventDefault();
    try {
      await api.post(`/bots/${botId}/faq/`, { question, answer });
      setQuestion(""); setAnswer("");
      refresh();
    } catch (error) {
      notifyError(error);
    }
  };

  const generate = async () => {
    setGenerating(true);
    try {
      const res = await api.post("/ai/tools/faq/", { business, count: 8, language: lang });
      await api.post(`/bots/${botId}/faq/bulk/`, { items: res.faq.map((f: any) => ({ question: f.q, answer: f.a })) });
      toast.success(`+${res.faq.length} FAQ`);
      refresh();
    } catch (error) {
      notifyError(error);
    } finally {
      setGenerating(false);
    }
  };

  return (
    <div className="grid gap-6 lg:grid-cols-[1fr_380px]">
      <div className="space-y-3">
        {(data?.results ?? []).length === 0 && <EmptyState icon={<HelpCircle className="h-8 w-8" />} title={t("common.empty")} />}
        {(data?.results ?? []).map((f: any) => (
          <div key={f.id} className="glass p-4">
            <div className="flex items-start justify-between gap-3">
              <div>
                <div className="font-medium text-white">{f.question}</div>
                <div className="mt-1 whitespace-pre-line text-sm text-slate-400">{f.answer}</div>
              </div>
              <button className="btn-icon btn-ghost shrink-0" onClick={async () => {
                if (await confirmAction(t("common.confirmDelete"))) { await api.del(`/bots/${botId}/faq/${f.id}/`); refresh(); }
              }}><Trash2 className="h-4 w-4" /></button>
            </div>
          </div>
        ))}
      </div>
      <div className="space-y-6">
        <Card>
          <h3 className="mb-4 font-sans text-base font-semibold text-white">{t("knowledge.addFaq")}</h3>
          <form onSubmit={add} className="space-y-3">
            <Field label={t("knowledge.question")}><input className="input" value={question} onChange={(e) => setQuestion(e.target.value)} required /></Field>
            <Field label={t("knowledge.answer")}><textarea className="input min-h-[100px]" value={answer} onChange={(e) => setAnswer(e.target.value)} required /></Field>
            <button className="btn-glass w-full">{t("common.add")}</button>
          </form>
        </Card>
        <Card>
          <h3 className="mb-4 flex items-center gap-2 font-sans text-base font-semibold text-white"><Sparkles className="h-4 w-4 text-brand-300" />{t("knowledge.generateFaq")}</h3>
          <textarea className="input min-h-[100px]" placeholder={t("knowledge.business")} value={business} onChange={(e) => setBusiness(e.target.value)} />
          <button className="btn-primary mt-3 w-full" disabled={generating || business.trim().length < 5} onClick={generate}>
            {generating ? <Spinner /> : <Sparkles className="h-4 w-4" />}{t("knowledge.generateFaq")}
          </button>
        </Card>
      </div>
    </div>
  );
}

function SearchTab({ botId }: { botId: string }) {
  const t = useT();
  const [query, setQuery] = useState("");
  const [result, setResult] = useState<any>(null);
  const [busy, setBusy] = useState(false);
  const search = async (e: FormEvent) => {
    e.preventDefault();
    setBusy(true);
    try {
      setResult(await api.post(`/bots/${botId}/knowledge/search/`, { query }));
    } catch (error) {
      notifyError(error);
    } finally {
      setBusy(false);
    }
  };
  return (
    <Card>
      <form onSubmit={search} className="flex gap-2">
        <input className="input" placeholder={t("knowledge.searchPlaceholder")} value={query} onChange={(e) => setQuery(e.target.value)} />
        <button className="btn-primary" disabled={busy || !query.trim()}>{busy ? <Spinner /> : <Search className="h-4 w-4" />}</button>
      </form>
      {result && (
        <div className="mt-6 space-y-3">
          {[...result.faq.map((f: any) => ({ score: f.score, title: `FAQ · ${f.question}`, text: f.answer })),
            ...result.chunks.map((c: any) => ({ score: c.score, title: c.source, text: c.content }))].map((item, i) => (
            <div key={i} className="rounded-2xl border border-white/10 bg-white/[0.03] p-4">
              <div className="mb-1 flex items-center justify-between gap-3 text-sm"><span className="font-medium text-white">{item.title}</span>
                <Badge tone="brand">{Math.round(item.score * 100)}%</Badge></div>
              <p className="line-clamp-4 whitespace-pre-line text-sm text-slate-400">{item.text}</p>
            </div>
          ))}
          {!result.faq.length && !result.chunks.length && <p className="text-sm text-slate-500">{t("knowledge.noResults")}</p>}
        </div>
      )}
    </Card>
  );
}

export default function Knowledge() {
  const t = useT();
  const lang = useLang();
  const { botId = "" } = useParams();
  const qc = useQueryClient();
  const [tab, setTab] = useState<"sources" | "faq" | "search">("sources");
  const { data } = useQuery({
    queryKey: ["knowledge", botId], queryFn: () => api.get(`/bots/${botId}/knowledge/`, { page_size: 100 }),
    refetchInterval: (q) => ((q.state.data as any)?.results ?? []).some((s: any) => s.status === "pending") ? 3000 : false,
  });
  const refresh = () => qc.invalidateQueries({ queryKey: ["knowledge", botId] });
  const tone = { ready: "green", pending: "amber", failed: "red" } as const;
  const icons: Record<string, any> = { text: Type, url: Globe, file: FileText };

  return (
    <div className="space-y-6">
      <div className="flex flex-col justify-between gap-4 md:flex-row md:items-center">
        <div>
          <h2 className="text-xl font-bold text-white">{t("knowledge.title")}</h2>
          <p className="mt-1 text-sm text-slate-400">{t("knowledge.subtitle")}</p>
        </div>
        <Segmented value={tab} onChange={setTab} options={[
          { value: "sources", label: t("knowledge.sources") }, { value: "faq", label: t("knowledge.faq") }, { value: "search", label: t("knowledge.testSearch") },
        ]} />
      </div>
      {tab === "sources" && (
        <div className="grid gap-6 lg:grid-cols-[1fr_400px]">
          <div className="space-y-3">
            {(data?.results ?? []).length === 0 && <EmptyState icon={<BookOpen className="h-8 w-8" />} title={t("common.empty")} text={t("knowledge.subtitle")} />}
            {(data?.results ?? []).map((s: any) => {
              const Icon = icons[s.kind] || FileText;
              return (
                <div key={s.id} className="glass flex items-start gap-4 p-4">
                  <span className="grid h-10 w-10 shrink-0 place-items-center rounded-xl bg-white/[0.07] text-brand-200"><Icon className="h-5 w-5" /></span>
                  <div className="min-w-0 flex-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="truncate font-medium text-white">{s.title}</span>
                      <Badge tone={tone[s.status as keyof typeof tone]}>{t(`knowledge.statuses.${s.status}`)}</Badge>
                    </div>
                    <div className="mt-1 text-xs text-slate-500">{t("knowledge.chunks", { n: s.chunks_count })} · {formatDate(s.created_at, lang)}</div>
                    {s.error && <div className="mt-1 text-xs text-rose-300">{s.error}</div>}
                    {s.preview && <p className="mt-2 line-clamp-2 text-sm text-slate-400">{s.preview}</p>}
                  </div>
                  <button className="btn-icon btn-ghost" onClick={async () => {
                    if (await confirmAction(t("common.confirmDelete"))) { await api.del(`/bots/${botId}/knowledge/${s.id}/`); refresh(); }
                  }}><Trash2 className="h-4 w-4" /></button>
                </div>
              );
            })}
          </div>
          <Card><AddSource botId={botId} onDone={refresh} /></Card>
        </div>
      )}
      {tab === "faq" && <FaqTab botId={botId} />}
      {tab === "search" && <SearchTab botId={botId} />}
    </div>
  );
}
