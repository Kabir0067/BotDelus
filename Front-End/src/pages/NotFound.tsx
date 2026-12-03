import { motion } from "framer-motion";
import { Home } from "lucide-react";
import { Link } from "react-router-dom";
import { AuroraBackground, Logo } from "@/components/ui";
import { useT } from "@/lib/i18n";

export default function NotFound() {
  const t = useT();
  return (
    <div className="relative flex min-h-screen flex-col items-center justify-center px-6 text-center">
      <AuroraBackground />
      <Link to="/" className="absolute left-6 top-6"><Logo /></Link>
      <motion.div initial={{ opacity: 0, scale: 0.9 }} animate={{ opacity: 1, scale: 1 }} className="glass-strong glass-shine max-w-md px-10 py-12">
        <div className="gradient-text font-display text-8xl font-bold">404</div>
        <div className="my-4 text-5xl animate-float">🤖</div>
        <h1 className="text-2xl font-bold text-white">{t("notFound.title")}</h1>
        <p className="mt-2 text-slate-400">{t("notFound.text")}</p>
        <Link to="/" className="btn-primary mt-8"><Home className="h-4 w-4" />{t("notFound.home")}</Link>
      </motion.div>
    </div>
  );
}
