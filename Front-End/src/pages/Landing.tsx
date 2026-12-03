import { useQuery } from "@tanstack/react-query";
import { AnimatePresence, motion } from "framer-motion";
import {
  ArrowRight, BarChart3, Bot, Brain, Camera, Check, ChevronDown, CreditCard, Globe, Layers, MessageCircle, Mic,
  PlugZap, Send, Sparkles, Star, Wand2, Zap,
} from "lucide-react";
import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { LanguageSwitcher, Logo } from "@/components/ui";
import { DemoButton } from "@/components/DemoButton";
import { api } from "@/lib/api";
import { plural, useLang, useT } from "@/lib/i18n";
import { useSession } from "@/lib/store";
import { cn, formatNumber } from "@/lib/utils";

const fade = { initial: { opacity: 0, y: 24 }, whileInView: { opacity: 1, y: 0 }, viewport: { once: true, margin: "-80px" } };

function ChatDemo() {
  const t = useT();
  const [step, setStep] = useState(0);
  useEffect(() => {
    const id = setInterval(() => setStep((s) => (s + 1) % 6), 1600);
    return () => clearInterval(id);
  }, []);
  const messages = [
    { me: false, text: t("landing.demo1") },
    { me: true, text: t("landing.demo2") },
    { me: false, text: t("landing.demo3") },
  ];
  return (
    <div className="relative mx-auto w-full max-w-[380px]">
      <div className="absolute -inset-10 rounded-full bg-gradient-to-tr from-brand-600/40 via-fuchsia-500/20 to-aqua-400/30 blur-3xl" />
      <motion.div initial={{ opacity: 0, y: 30, rotate: -2 }} animate={{ opacity: 1, y: 0, rotate: 0 }} transition={{ duration: 0.8 }}
        className="glass-strong glass-shine relative overflow-hidden rounded-[2.2rem] p-4 shadow-2xl">
        <div className="flex items-center gap-3 rounded-2xl bg-white/[0.06] px-3 py-2.5">
          <div className="grid h-10 w-10 place-items-center rounded-full bg-gradient-to-br from-amber-400 to-rose-500 text-lg">☕</div>
          <div>
            <div className="text-sm font-semibold text-white">{t("landing.demoName")}</div>
            <div className="flex items-center gap-1 text-[11px] text-emerald-300"><span className="h-1.5 w-1.5 rounded-full bg-emerald-400" />{t("landing.demoOnline")}</div>
          </div>
          <Sparkles className="ml-auto h-4 w-4 text-brand-300" />
        </div>
        <div className="mt-4 flex min-h-[300px] flex-col gap-3">
          <AnimatePresence>
            {messages.slice(0, Math.min(step + 1, 3)).map((m, i) => (
              <motion.div key={i + m.text} initial={{ opacity: 0, y: 12, scale: 0.96 }} animate={{ opacity: 1, y: 0, scale: 1 }}
                className={cn("max-w-[85%] rounded-3xl px-4 py-2.5 text-sm leading-relaxed",
                  m.me ? "self-end rounded-br-md bg-gradient-to-br from-brand-500 to-brand-700 text-white"
                    : "self-start rounded-bl-md bg-white/[0.09] text-slate-100")}>
                {m.text}
              </motion.div>
            ))}
            {step >= 3 && (
              <motion.div initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} className="flex flex-wrap gap-2">
                {["🍰 Cheesecake", "🍫 Brownie", "➡️ Menu"].map((b) => (
                  <span key={b} className="rounded-full border border-brand-400/40 bg-brand-500/10 px-3 py-1.5 text-xs text-brand-200">{b}</span>
                ))}
              </motion.div>
            )}
            {step === 1 && (
              <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }} className="flex gap-1 self-start rounded-full bg-white/[0.08] px-4 py-3">
                {[0, 1, 2].map((d) => <span key={d} className="h-1.5 w-1.5 animate-bounce rounded-full bg-slate-300" style={{ animationDelay: `${d * 120}ms` }} />)}
              </motion.div>
            )}
          </AnimatePresence>
        </div>
      </motion.div>
      <motion.div initial={{ opacity: 0, x: 30 }} animate={{ opacity: 1, x: 0 }} transition={{ delay: 0.6 }}
        className="glass absolute -right-6 top-16 hidden animate-float items-center gap-2 rounded-2xl px-4 py-3 text-sm sm:flex">
        <Star className="h-4 w-4 fill-amber-300 text-amber-300" /> <b className="text-white">250 Stars</b>
      </motion.div>
      <motion.div initial={{ opacity: 0, x: -30 }} animate={{ opacity: 1, x: 0 }} transition={{ delay: 0.9 }}
        className="glass absolute -left-8 bottom-20 hidden animate-float items-center gap-2 rounded-2xl px-4 py-3 text-sm sm:flex" style={{ animationDelay: "1.5s" }}>
        <Zap className="h-4 w-4 text-aqua-300" /> <span className="text-white">{t("landing.demo4")}</span>
      </motion.div>
    </div>
  );
}

function Faq() {
  const t = useT();
  const [open, setOpen] = useState(0);
  return (
    <div className="mx-auto max-w-3xl space-y-3">
      {[1, 2, 3, 4, 5].map((i) => (
        <motion.div {...fade} key={i} className="glass overflow-hidden">
          <button className="flex w-full items-center justify-between gap-4 px-6 py-5 text-left" onClick={() => setOpen(open === i ? 0 : i)}>
            <span className="font-semibold text-white">{t(`landing.q${i}`)}</span>
            <ChevronDown className={cn("h-5 w-5 shrink-0 text-slate-400 transition", open === i && "rotate-180")} />
          </button>
          <AnimatePresence initial={false}>
            {open === i && (
              <motion.p initial={{ height: 0, opacity: 0 }} animate={{ height: "auto", opacity: 1 }} exit={{ height: 0, opacity: 0 }}
                className="px-6 pb-5 text-sm leading-relaxed text-slate-300">{t(`landing.a${i}`)}</motion.p>
            )}
          </AnimatePresence>
        </motion.div>
      ))}
    </div>
  );
}

export default function Landing() {
  const t = useT();
  const lang = useLang();
  const authed = useSession((s) => !!s.access);
  const { data: plans } = useQuery({ queryKey: ["plans", lang], queryFn: () => api.get("/billing/plans/", undefined, false) });
  const startHref = authed ? "/dashboard" : "/auth/register";
  const features = [
    { icon: Wand2, title: "f1t", text: "f1d", tone: "from-brand-500/40" },
    { icon: Brain, title: "f2t", text: "f2d", tone: "from-fuchsia-500/40" },
    { icon: Layers, title: "f3t", text: "f3d", tone: "from-aqua-500/40" },
    { icon: CreditCard, title: "f4t", text: "f4d", tone: "from-amber-500/40" },
    { icon: Bot, title: "f5t", text: "f5d", tone: "from-emerald-500/40" },
    { icon: Mic, title: "f6t", text: "f6d", tone: "from-rose-500/40" },
    { icon: PlugZap, title: "f7t", text: "f7d", tone: "from-sky-500/40" },
    { icon: BarChart3, title: "f8t", text: "f8d", tone: "from-violet-500/40" },
  ];

  return (
    <div className="overflow-x-hidden">
      <header className="fixed inset-x-0 top-0 z-40 px-3 pt-3">
        <nav className="glass mx-auto flex h-16 max-w-6xl items-center gap-6 rounded-2xl px-4">
          <Link to="/"><Logo /></Link>
          <div className="hidden items-center gap-6 text-sm text-slate-300 md:flex">
            <a href="#features" className="hover:text-white">{t("landing.features")}</a>
            <a href="#how" className="hover:text-white">{t("landing.how")}</a>
            <a href="#pricing" className="hover:text-white">{t("landing.pricing")}</a>
            <a href="#faq" className="hover:text-white">{t("landing.faq")}</a>
          </div>
          <div className="ml-auto flex items-center gap-2">
            <LanguageSwitcher compact />
            {!authed && <Link to="/auth/login" className="btn-ghost hidden sm:inline-flex">{t("landing.login")}</Link>}
            <Link to={startHref} className="btn-primary">{authed ? t("nav.dashboard") : t("landing.start")}</Link>
          </div>
        </nav>
      </header>

      <section className="relative mx-auto grid max-w-6xl items-center gap-14 px-5 pb-24 pt-36 lg:grid-cols-[1.15fr_1fr] lg:pt-44">
        <div>
          <motion.div initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} className="chip mb-6 border-brand-400/30 bg-brand-500/10 text-brand-200">
            <Sparkles className="h-3.5 w-3.5" /> {t("landing.badge")}
          </motion.div>
          <motion.h1 initial={{ opacity: 0, y: 20 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: 0.1 }}
            className="text-4xl font-extrabold leading-[1.08] text-white sm:text-5xl lg:text-[64px]">
            {t("landing.title1")} <span className="gradient-text">{t("landing.title2")}</span>
          </motion.h1>
          <motion.p initial={{ opacity: 0, y: 20 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: 0.2 }}
            className="mt-6 max-w-xl text-lg leading-relaxed text-slate-300">{t("landing.subtitle")}</motion.p>
          <motion.div initial={{ opacity: 0, y: 20 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: 0.3 }} className="mt-9 flex flex-wrap gap-3">
            <Link to={startHref} className="btn-primary btn-lg">{t("landing.cta")} <ArrowRight className="h-5 w-5" /></Link>
            <DemoButton />
            <a href="#how" className="btn-ghost btn-lg">{t("landing.secondary")}</a>
          </motion.div>
          <p className="mt-4 text-sm text-slate-500">✓ {t("landing.note")}</p>
          <div className="mt-12 grid max-w-lg grid-cols-4 gap-3">
            {[["5", "statBots"], ["30+", "statAi"], ["4", "statChannels"], ["3", "statLang"]].map(([n, k]) => (
              <div key={k}>
                <div className="font-display text-2xl font-bold text-white">{n}</div>
                <div className="text-xs leading-tight text-slate-400">{t(`landing.${k}`)}</div>
              </div>
            ))}
          </div>
        </div>
        <ChatDemo />
      </section>

      <section className="mx-auto max-w-6xl space-y-4 px-5 pb-10">
        <motion.div {...fade} className="glass flex flex-wrap items-center justify-center gap-x-10 gap-y-4 px-6 py-6 text-slate-300">
          {[[Send, "Telegram"], [MessageCircle, "WhatsApp"], [Camera, "Instagram"], [Globe, "Website"], [Star, "Telegram Stars"]].map(([Icon, name]: any) => (
            <span key={name} className="flex items-center gap-2 text-sm font-semibold"><Icon className="h-5 w-5 text-brand-300" />{name}</span>
          ))}
        </motion.div>
        <motion.div {...fade} className="glass-strong glass-shine flex flex-col items-start justify-between gap-4 px-6 py-5 sm:flex-row sm:items-center">
          <div className="flex items-center gap-3.5">
            <span className="grid h-11 w-11 shrink-0 place-items-center rounded-2xl bg-gradient-to-br from-brand-500/40 to-aqua-500/30 text-aqua-300 ring-1 ring-white/10">
              <Brain className="h-5 w-5" />
            </span>
            <div>
              <div className="text-sm font-semibold text-white">{t("landing.engineTitle")}</div>
              <div className="text-xs text-slate-400">{t("landing.engineSub")}</div>
            </div>
          </div>
          <div className="flex flex-wrap gap-2">
            {["Groq", "OpenRouter", "Google Gemini", "Whisper Voice"].map((provider) => (
              <span key={provider} className="chip border-aqua-400/25 bg-aqua-500/10 text-aqua-200">{provider}</span>
            ))}
          </div>
        </motion.div>
      </section>

      <section id="features" className="mx-auto max-w-6xl scroll-mt-28 px-5 py-20">
        <motion.div {...fade} className="mb-12 text-center">
          <h2 className="text-3xl font-bold text-white md:text-4xl">{t("landing.featuresTitle")}</h2>
          <p className="mt-3 text-slate-400">{t("landing.featuresSubtitle")}</p>
        </motion.div>
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {features.map(({ icon: Icon, title, text, tone }, i) => (
            <motion.div {...fade} transition={{ delay: i * 0.05 }} key={title} className="glass glass-shine glass-hover p-6">
              <div className={cn("mb-5 grid h-12 w-12 place-items-center rounded-2xl bg-gradient-to-br to-transparent text-white ring-1 ring-white/10", tone)}>
                <Icon className="h-6 w-6" />
              </div>
              <h3 className="font-sans text-base font-semibold text-white">{t(`landing.${title}`)}</h3>
              <p className="mt-2 text-sm leading-relaxed text-slate-400">{t(`landing.${text}`)}</p>
            </motion.div>
          ))}
        </div>
      </section>

      <section id="how" className="mx-auto max-w-6xl scroll-mt-28 px-5 py-20">
        <motion.h2 {...fade} className="mb-12 text-center text-3xl font-bold text-white md:text-4xl">{t("landing.howTitle")}</motion.h2>
        <div className="grid gap-5 md:grid-cols-3">
          {[1, 2, 3].map((n) => (
            <motion.div {...fade} transition={{ delay: n * 0.1 }} key={n} className="glass glass-shine relative overflow-hidden p-7">
              <div className="absolute -right-4 -top-6 font-display text-[120px] font-extrabold leading-none text-white/[0.04]">{n}</div>
              <div className="mb-4 grid h-11 w-11 place-items-center rounded-2xl bg-gradient-to-br from-brand-500 to-aqua-500 font-display text-lg font-bold text-white shadow-glow">{n}</div>
              <h3 className="text-xl font-semibold text-white">{t(`landing.s${n}t`)}</h3>
              <p className="mt-2 text-sm leading-relaxed text-slate-400">{t(`landing.s${n}d`)}</p>
            </motion.div>
          ))}
        </div>
      </section>

      <section id="pricing" className="mx-auto max-w-6xl scroll-mt-28 px-5 py-20">
        <motion.div {...fade} className="mb-12 text-center">
          <h2 className="text-3xl font-bold text-white md:text-4xl">{t("landing.pricingTitle")}</h2>
          <p className="mt-3 text-slate-400">{t("landing.pricingSubtitle")}</p>
        </motion.div>
        <div className="grid gap-5 md:grid-cols-3">
          {(plans ?? []).map((plan: any) => {
            const popular = plan.code === "pro";
            return (
              <motion.div {...fade} key={plan.code}
                className={cn("glass glass-shine relative flex flex-col p-7", popular && "border-brand-400/40 shadow-glow md:-translate-y-3")}>
                {popular && <span className="badge absolute -top-3 left-7 bg-gradient-to-r from-brand-500 to-aqua-500 text-white">{t("landing.popular")}</span>}
                <h3 className="text-lg font-semibold text-white">{plan.name}</h3>
                <p className="mt-1 min-h-[40px] text-sm text-slate-400">{plan.description}</p>
                <div className="mt-5 flex items-end gap-1">
                  <span className="font-display text-4xl font-bold text-white">${Number(plan.price_monthly)}</span>
                  <span className="pb-1 text-sm text-slate-400">{t("landing.perMonth")}</span>
                </div>
                <ul className="mt-6 flex-1 space-y-2.5 text-sm text-slate-300">
                  <li className="flex gap-2"><Check className="h-4 w-4 shrink-0 text-emerald-300" />{formatNumber(plan.max_bots, lang)} {plural(lang, plan.max_bots, "bots")}</li>
                  <li className="flex gap-2"><Check className="h-4 w-4 shrink-0 text-emerald-300" />{formatNumber(plan.max_messages_month, lang)} {plural(lang, plan.max_messages_month, "messages")}</li>
                  <li className="flex gap-2"><Check className="h-4 w-4 shrink-0 text-emerald-300" />{formatNumber(plan.max_ai_requests_month, lang)} {plural(lang, plan.max_ai_requests_month, "aiRequests")}</li>
                  {plan.features.slice(0, 6).map((f: any) => (
                    <li key={f.code} className="flex gap-2"><Check className="h-4 w-4 shrink-0 text-emerald-300" />{f.label}</li>
                  ))}
                </ul>
                <Link to={startHref} className={cn("mt-7 w-full", popular ? "btn-primary" : "btn-glass")}>{t("landing.choose")}</Link>
              </motion.div>
            );
          })}
        </div>
      </section>

      <section id="faq" className="mx-auto max-w-6xl scroll-mt-28 px-5 py-20">
        <motion.h2 {...fade} className="mb-10 text-center text-3xl font-bold text-white md:text-4xl">{t("landing.faqTitle")}</motion.h2>
        <Faq />
      </section>

      <section className="mx-auto max-w-6xl px-5 pb-20">
        <motion.div {...fade} className="glass-strong glass-shine relative overflow-hidden px-8 py-14 text-center">
          <div className="absolute -left-20 top-0 h-64 w-64 rounded-full bg-brand-600/40 blur-3xl" />
          <div className="absolute -right-10 bottom-0 h-64 w-64 rounded-full bg-aqua-500/30 blur-3xl" />
          <h2 className="relative text-3xl font-bold text-white md:text-4xl">{t("landing.ctaTitle")}</h2>
          <p className="relative mx-auto mt-3 max-w-xl text-slate-300">{t("landing.ctaSubtitle")}</p>
          <Link to={startHref} className="btn-primary btn-lg relative mt-8">{t("landing.cta")} <ArrowRight className="h-5 w-5" /></Link>
        </motion.div>
      </section>

      <footer className="border-t border-white/10 px-5 py-10">
        <div className="mx-auto flex max-w-6xl flex-col items-center justify-between gap-4 md:flex-row">
          <div className="flex items-center gap-3"><Logo /><span className="text-sm text-slate-500">· {t("landing.footer")}</span></div>
          <div className="flex flex-wrap items-center gap-4 text-sm text-slate-500">
            <Link to="/legal/privacy" className="hover:text-slate-300">{t("legal.privacy")}</Link>
            <Link to="/legal/terms" className="hover:text-slate-300">{t("legal.terms")}</Link>
            <span>© {new Date().getFullYear()} BotDelus. {t("landing.rights")}</span>
          </div>
        </div>
      </footer>
    </div>
  );
}
