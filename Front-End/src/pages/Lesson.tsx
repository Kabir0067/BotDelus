import { useQuery, useQueryClient } from "@tanstack/react-query";
import { motion } from "framer-motion";
import { ArrowLeft, ArrowRight, CheckCircle2, Clock, GraduationCap, MessageCircleQuestion, Send, XCircle } from "lucide-react";
import { type FormEvent, useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { Card, Skeleton, Spinner } from "@/components/ui";
import { api } from "@/lib/api";
import { notifyError } from "@/lib/hooks";
import { useLang, useT } from "@/lib/i18n";
import { cn, renderMarkdown } from "@/lib/utils";

function Tutor({ lessonId }: { lessonId: string }) {
  const t = useT();
  const [question, setQuestion] = useState("");
  const [log, setLog] = useState<{ q: string; a: string }[]>([]);
  const [busy, setBusy] = useState(false);
  const ask = async (e: FormEvent) => {
    e.preventDefault();
    const q = question.trim();
    if (!q) return;
    setBusy(true);
    setQuestion("");
    try {
      const res = await api.post(`/academy/lessons/${lessonId}/ask/`, { question: q });
      setLog((l) => [...l, { q, a: res.answer }]);
    } catch (error) {
      notifyError(error);
    } finally {
      setBusy(false);
    }
  };
  return (
    <Card>
      <h3 className="mb-4 flex items-center gap-2 font-sans text-base font-semibold text-white"><MessageCircleQuestion className="h-4 w-4 text-brand-300" />{t("academy.askTutor")}</h3>
      <div className="mb-3 max-h-80 space-y-3 overflow-y-auto">
        {log.map((item, i) => (
          <div key={i} className="space-y-2 text-sm">
            <div className="ml-auto w-fit max-w-[90%] rounded-2xl rounded-br-md bg-brand-600/80 px-3 py-2 text-white">{item.q}</div>
            <div className="prose-chat w-fit max-w-[95%] rounded-2xl rounded-bl-md bg-white/[0.07] px-3 py-2 text-slate-100" dangerouslySetInnerHTML={{ __html: renderMarkdown(item.a) }} />
          </div>
        ))}
        {busy && <Spinner />}
      </div>
      <form onSubmit={ask} className="flex gap-2">
        <input className="input input-sm" value={question} onChange={(e) => setQuestion(e.target.value)} placeholder={t("academy.tutorPlaceholder")} />
        <button className="btn-primary btn-sm px-3" disabled={busy || !question.trim()}><Send className="h-3.5 w-3.5" /></button>
      </form>
    </Card>
  );
}

export default function Lesson() {
  const t = useT();
  const lang = useLang();
  const navigate = useNavigate();
  const qc = useQueryClient();
  const { lessonId = "" } = useParams();
  const { data: lesson } = useQuery({ queryKey: ["lesson", lessonId, lang], queryFn: () => api.get(`/academy/lessons/${lessonId}/`) });
  const [answers, setAnswers] = useState<(number | null)[]>([]);
  const [result, setResult] = useState<any>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    setResult(null);
    setAnswers((lesson?.quiz ?? []).map(() => null));
    window.scrollTo({ top: 0 });
  }, [lesson?.id]); // eslint-disable-line react-hooks/exhaustive-deps

  const submit = async () => {
    setBusy(true);
    try {
      const res = await api.post(`/academy/lessons/${lessonId}/complete/`, { answers: answers.map((a) => a ?? 0) });
      setResult(res);
      qc.invalidateQueries({ queryKey: ["courses"] });
      qc.invalidateQueries({ queryKey: ["course"] });
      qc.invalidateQueries({ queryKey: ["academy-progress"] });
    } catch (e) {
      notifyError(e);
    } finally {
      setBusy(false);
    }
  };

  if (!lesson) return <div className="space-y-4"><Skeleton className="h-10 w-2/3 rounded-xl" /><Skeleton className="h-96 rounded-3xl" /></div>;
  const quiz: any[] = lesson.quiz ?? [];

  return (
    <div className="grid gap-6 xl:grid-cols-[1fr_360px]">
      <div className="min-w-0 space-y-6">
        <Link to="/academy" className="btn-ghost btn-sm -ml-2"><ArrowLeft className="h-4 w-4" />{t("academy.title")}</Link>
        <div>
          <div className="mb-2 flex items-center gap-3 text-sm text-slate-400">
            <GraduationCap className="h-4 w-4 text-brand-300" />
            <span className="flex items-center gap-1"><Clock className="h-3.5 w-3.5" />{t("academy.minutes", { n: lesson.duration_minutes })}</span>
            {lesson.status === "completed" && <span className="flex items-center gap-1 text-emerald-300"><CheckCircle2 className="h-4 w-4" />{t("academy.completed")}</span>}
          </div>
          <h1 className="text-2xl font-bold text-white md:text-4xl">{lesson.title}</h1>
          {lesson.summary && <p className="mt-3 text-slate-400">{lesson.summary}</p>}
        </div>
        <Card>
          <article className="prose-chat lesson-content text-[15px] leading-7 text-slate-200" dangerouslySetInnerHTML={{ __html: renderMarkdown(lesson.content) }} />
        </Card>

        {quiz.length > 0 && (
          <Card>
            <h2 className="mb-5 text-xl font-bold text-white">🧠 {t("academy.quiz")}</h2>
            <div className="space-y-6">
              {quiz.map((q, qi) => (
                <div key={qi}>
                  <div className="mb-3 font-medium text-white">{qi + 1}. {q.question}</div>
                  <div className="grid gap-2">
                    {q.options.map((option: string, oi: number) => {
                      const chosen = answers[qi] === oi;
                      const verdict = result && chosen ? (result.correct[qi] ? "ok" : "bad") : null;
                      return (
                        <button key={oi} type="button" disabled={!!result?.passed} onClick={() => { setResult(null); setAnswers(answers.map((a, i) => (i === qi ? oi : a))); }}
                          className={cn("flex items-center gap-3 rounded-2xl border px-4 py-3 text-left text-sm transition",
                            verdict === "ok" ? "border-emerald-400/60 bg-emerald-400/10 text-white"
                              : verdict === "bad" ? "border-rose-400/60 bg-rose-400/10 text-white"
                                : chosen ? "border-brand-400/60 bg-brand-500/15 text-white" : "border-white/10 bg-white/[0.03] text-slate-300 hover:bg-white/[0.06]")}>
                          <span className={cn("grid h-5 w-5 shrink-0 place-items-center rounded-full border", chosen ? "border-brand-300" : "border-white/30")}>
                            {chosen && <span className="h-2.5 w-2.5 rounded-full bg-brand-300" />}
                          </span>
                          <span className="flex-1">{option}</span>
                          {verdict === "ok" && <CheckCircle2 className="h-4 w-4 text-emerald-300" />}
                          {verdict === "bad" && <XCircle className="h-4 w-4 text-rose-300" />}
                        </button>
                      );
                    })}
                  </div>
                </div>
              ))}
            </div>
            {result && (
              <motion.div initial={{ opacity: 0, scale: 0.97 }} animate={{ opacity: 1, scale: 1 }}
                className={cn("mt-6 rounded-2xl border p-4 text-sm", result.passed ? "border-emerald-400/40 bg-emerald-400/10 text-emerald-100" : "border-amber-400/40 bg-amber-400/10 text-amber-100")}>
                <div className="font-semibold">{result.passed ? t("academy.passed") : t("academy.failed")}</div>
                <div className="mt-0.5 opacity-80">{t("academy.score", { n: result.score })}</div>
              </motion.div>
            )}
            <div className="mt-6 flex flex-wrap justify-end gap-2">
              {!result?.passed && <button className="btn-primary" disabled={busy || answers.some((a) => a === null)} onClick={submit}>{busy && <Spinner />}{t("academy.submit")}</button>}
              {result?.passed && lesson.next_lesson_id && <button className="btn-primary" onClick={() => navigate(`/academy/lessons/${lesson.next_lesson_id}`)}>{t("academy.nextLesson")}<ArrowRight className="h-4 w-4" /></button>}
              {result?.passed && !lesson.next_lesson_id && <Link className="btn-primary" to="/academy">{t("academy.title")}</Link>}
            </div>
          </Card>
        )}
        {!quiz.length && (
          <div className="flex justify-end gap-2">
            {lesson.status !== "completed" && <button className="btn-glass" disabled={busy} onClick={submit}>{t("academy.completed")} ✓</button>}
            {lesson.next_lesson_id && <button className="btn-primary" onClick={() => navigate(`/academy/lessons/${lesson.next_lesson_id}`)}>{t("academy.nextLesson")}<ArrowRight className="h-4 w-4" /></button>}
          </div>
        )}
      </div>
      <div className="xl:sticky xl:top-24 xl:self-start"><Tutor key={lessonId} lessonId={lessonId} /></div>
    </div>
  );
}
