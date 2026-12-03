import { useQueryClient } from "@tanstack/react-query";
import { Copy, Trash2 } from "lucide-react";
import { type FormEvent, useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { toast } from "sonner";
import { Card, confirmAction, Field, Segmented, Spinner } from "@/components/ui";
import { api } from "@/lib/api";
import { notifyError } from "@/lib/hooks";
import { useT } from "@/lib/i18n";
import { useBotContext } from "./BotLayout";

export default function BotSettings() {
  const t = useT();
  const navigate = useNavigate();
  const qc = useQueryClient();
  const { bot, refetch } = useBotContext();
  const [name, setName] = useState(bot.name);
  const [description, setDescription] = useState(bot.description ?? "");
  const [language, setLanguage] = useState<string>(bot.language);
  const [busy, setBusy] = useState(false);
  useEffect(() => { setName(bot.name); setDescription(bot.description ?? ""); setLanguage(bot.language); }, [bot]);

  const save = async (e: FormEvent) => {
    e.preventDefault();
    setBusy(true);
    try {
      await api.patch(`/bots/${bot.id}/`, { name, description, language });
      toast.success(t("common.saved"));
      refetch();
      qc.invalidateQueries({ queryKey: ["bots"] });
    } catch (error) {
      notifyError(error);
    } finally {
      setBusy(false);
    }
  };

  const duplicate = async () => {
    try {
      const copy = await api.post(`/bots/${bot.id}/duplicate/`, {});
      toast.success(t("bots.duplicated"));
      qc.invalidateQueries({ queryKey: ["bots"] });
      navigate(`/bots/${copy.id}`);
    } catch (error) {
      notifyError(error);
    }
  };

  const remove = async () => {
    if (!(await confirmAction(t("botSettings.deleteText")))) return;
    try {
      await api.del(`/bots/${bot.id}/`);
      toast.success(t("bots.deleted"));
      qc.invalidateQueries({ queryKey: ["bots"] });
      navigate("/bots");
    } catch (error) {
      notifyError(error);
    }
  };

  return (
    <div className="grid max-w-4xl gap-6">
      <Card>
        <h3 className="mb-5 font-sans text-lg font-semibold text-white">{t("botSettings.general")}</h3>
        <form onSubmit={save} className="space-y-4">
          <Field label={t("botSettings.name")}><input className="input" value={name} onChange={(e) => setName(e.target.value)} maxLength={120} required /></Field>
          <Field label={t("botSettings.description")}><textarea className="input min-h-[100px]" value={description} onChange={(e) => setDescription(e.target.value)} /></Field>
          <Field label={t("botSettings.language")}>
            <Segmented value={language} onChange={setLanguage} options={[
              { value: "auto", label: t("create.langAuto") },
              { value: "tg", label: "🇹🇯 Тоҷикӣ" },
              { value: "ru", label: "🇷🇺 Русский" },
              { value: "en", label: "🇬🇧 English" },
            ]} />
          </Field>
          <div className="flex justify-end"><button className="btn-primary" disabled={busy}>{busy && <Spinner />}{t("common.save")}</button></div>
        </form>
      </Card>
      <Card>
        <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
          <div>
            <h3 className="font-sans text-base font-semibold text-white">{t("botSettings.duplicate")}</h3>
            <p className="mt-1 text-sm text-slate-400">{bot.name} → {bot.name} (copy)</p>
          </div>
          <button className="btn-glass" onClick={duplicate}><Copy className="h-4 w-4" />{t("bots.duplicate")}</button>
        </div>
      </Card>
      <div className="rounded-3xl border border-rose-500/25 bg-rose-500/[0.05] p-6">
        <h3 className="font-sans text-base font-semibold text-rose-200">{t("botSettings.danger")}</h3>
        <div className="mt-3 flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
          <p className="text-sm text-slate-400">{t("botSettings.deleteText")}</p>
          <button className="btn-danger" onClick={remove}><Trash2 className="h-4 w-4" />{t("botSettings.deleteBot")}</button>
        </div>
      </div>
    </div>
  );
}
