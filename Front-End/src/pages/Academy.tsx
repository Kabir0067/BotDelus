import { useQueries, useQuery } from "@tanstack/react-query";
import { motion } from "framer-motion";
import { CheckCircle2, Circle, Clock, GraduationCap, PlayCircle, Rocket, Sparkles, TrendingUp, Trophy } from "lucide-react";
import { Link } from "react-router-dom";
import { Badge, Card, PageHeader, Skeleton } from "@/components/ui";
import { api } from "@/lib/api";
import { useLang, useT } from "@/lib/i18n";
import { cn } from "@/lib/utils";

const ICONS: Record<string, any> = { rocket: Rocket, sparkles: Sparkles, "trending-up": TrendingUp };
const LEVEL_TONE: Record<string, any> = { beginner: "green", intermediate: "amber", advanced: "red" };

function ProgressRing({ value }: { value: number }) {
  const r = 44;
  const c = 2 * Math.PI * r;
  return (
    <div className="relative h-28 w-28 shrink-0">
      <svg viewBox="0 0 100 100" className="h-full w-full -rotate-90">
        <defs><linearGradient id="pg" x1="0" x2="1"><stop offset="0%" stopColor="#8b5cf6" /><stop offset="100%" stopColor="#22d3ee" /></linearGradient></defs>
        <circle cx="50" cy="50" r={r} stroke="rgba(255,255,255,.08)" strokeWidth="9" fill="none" />
        <motion.circle cx="50" cy="50" r={r} stroke="url(#pg)" strokeWidth="9" fill="none" strokeLinecap="round" strokeDasharray={c}
          initial={{ strokeDashoffset: c }} animate={{ strokeDashoffset: c - (c * value) / 100 }} transition={{ duration: 1.2 }} />
      </svg>
      <div className="absolute inset-0 grid place-items-center font-display text-2xl font-bold text-white">{value}%</div>
    </div>
  );
}

export default function Academy() {
  const t = useT();
  const lang = useLang();
  const { data: courses } = useQuery<any[]>({ queryKey: ["courses", lang], queryFn: () => api.get("/academy/courses/") });
  const { data: progress } = useQuery({ queryKey: ["academy-progress", lang], queryFn: () => api.get("/academy/progress/") });
  const details = useQueries({
    queries: (courses ?? []).map((c) => ({ queryKey: ["course", c.slug, lang], queryFn: () => api.get(`/academy/courses/${c.slug}/`) })),
  });

  return (
    <div>
      <PageHeader icon={<GraduationCap className="h-6 w-6" />} title={t("academy.title")} subtitle={t("academy.subtitle")} />
      <Card className="relative mb-8 overflow-hidden">
        <div className="pointer-events-none absolute -right-16 -top-24 h-72 w-72 rounded-full bg-aqua-500/15 blur-3xl" />
        <div className="relative flex flex-col gap-6 md:flex-row md:items-center">
          <ProgressRing value={progress?.progress_percent ?? 0} />
          <div className="flex-1">
            <h3 className="font-sans text-lg font-semibold text-white">{t("academy.progress")}</h3>
            <p className="mt-1 text-sm text-slate-400">{progress?.lessons_completed ?? 0} / {progress?.lessons_total ?? 0} · {t("academy.lessons", { n: progress?.lessons_total ?? 0 })}</p>
            <div className="mt-4">
              <div className="mb-2 flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wider text-slate-500"><Trophy className="h-3.5 w-3.5" />{t("academy.achievements")}</div>
              <div className="flex flex-wrap gap-2">
                {(progress?.achievements ?? []).map((a: any) => (
                  <motion.span key={a.code} initial={{ scale: 0.8, opacity: 0 }} animate={{ scale: 1, opacity: 1 }}
                    className="flex items-center gap-1.5 rounded-full border border-amber-300/30 bg-amber-300/10 px-3 py-1.5 text-xs font-medium text-amber-100">
                    <span className="text-base">{a.emoji}</span>{a.title}
                  </motion.span>
                ))}
                {!progress?.achievements?.length && <span className="text-sm text-slate-500">—</span>}
              </div>
            </div>
          </div>
        </div>
      </Card>

      {!courses && <div className="grid gap-6 lg:grid-cols-3">{[0, 1, 2].map((i) => <Skeleton key={i} className="h-96 rounded-3xl" />)}</div>}
      <div className="grid gap-6 lg:grid-cols-3">
        {(courses ?? []).map((course, ci) => {
          const Icon = ICONS[course.icon] ?? GraduationCap;
          const lessons: any[] = details[ci]?.data?.lessons ?? [];
          const next = lessons.find((l) => l.status !== "completed") ?? lessons[0];
          return (
            <motion.div key={course.slug} initial={{ opacity: 0, y: 16 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: ci * 0.08 }}
              className="glass glass-shine flex flex-col overflow-hidden">
              <div className="relative p-6" style={{ background: `linear-gradient(135deg, ${course.color}55, transparent 70%)` }}>
                <div className="mb-4 flex items-start justify-between">
                  <span className="grid h-12 w-12 place-items-center rounded-2xl text-white shadow-glow" style={{ background: course.color }}><Icon className="h-6 w-6" /></span>
                  <Badge tone={LEVEL_TONE[course.level]}>{t(`academy.levels.${course.level}`)}</Badge>
                </div>
                <h3 className="font-sans text-xl font-semibold text-white">{course.title}</h3>
                <p className="mt-1.5 text-sm text-slate-300">{course.description}</p>
                <div className="mt-4 flex items-center gap-3">
                  <div className="h-1.5 flex-1 overflow-hidden rounded-full bg-white/10">
                    <div className="h-full rounded-full transition-all" style={{ width: `${course.progress_percent}%`, background: course.color }} />
                  </div>
                  <span className="text-xs text-slate-400">{course.lessons_completed}/{course.lessons_total}</span>
                </div>
              </div>
              <ol className="flex-1 space-y-1 p-3">
                {lessons.map((lesson, i) => (
                  <li key={lesson.id}>
                    <Link to={`/academy/lessons/${lesson.id}`} className="group flex items-center gap-3 rounded-xl px-3 py-2.5 transition hover:bg-white/[0.06]">
                      {lesson.status === "completed" ? <CheckCircle2 className="h-5 w-5 shrink-0 text-emerald-400" />
                        : lesson.status === "started" ? <PlayCircle className="h-5 w-5 shrink-0 text-brand-300" /> : <Circle className="h-5 w-5 shrink-0 text-slate-600" />}
                      <span className="min-w-0 flex-1">
                        <span className={cn("block truncate text-sm", lesson.status === "completed" ? "text-slate-400" : "text-slate-100")}>{i + 1}. {lesson.title}</span>
                      </span>
                      <span className="flex shrink-0 items-center gap-1 text-[11px] text-slate-500"><Clock className="h-3 w-3" />{t("academy.minutes", { n: lesson.duration_minutes })}</span>
                    </Link>
                  </li>
                ))}
                {!lessons.length && [0, 1, 2].map((i) => <Skeleton key={i} className="m-2 h-8 rounded-xl" />)}
              </ol>
              {next && (
                <div className="p-4 pt-0">
                  <Link to={`/academy/lessons/${next.id}`} className="btn-primary w-full">
                    {course.lessons_completed === course.lessons_total && course.lessons_total > 0 ? <CheckCircle2 className="h-4 w-4" /> : <PlayCircle className="h-4 w-4" />}
                    {course.lessons_completed === course.lessons_total && course.lessons_total > 0 ? t("academy.completed") : course.lessons_completed ? t("academy.continue") : t("academy.start")}
                  </Link>
                </div>
              )}
            </motion.div>
          );
        })}
      </div>
    </div>
  );
}
