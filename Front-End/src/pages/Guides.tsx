import { BookOpenCheck, Search } from "lucide-react";
import { useState } from "react";
import { Guide } from "@/components/Guide";
import { PageHeader } from "@/components/ui";
import { GUIDE_IDS, guide } from "@/lib/guides";
import { useLang, useT } from "@/lib/i18n";

/** Every "how do I get this?" instruction in one searchable place. */
export default function Guides() {
  const t = useT();
  const lang = useLang();
  const [query, setQuery] = useState("");
  const items = GUIDE_IDS.map((id) => ({ id, data: guide(id, lang)! }))
    .filter(({ data }) => !query || `${data.title} ${data.steps.map((s) => s.text).join(" ")}`.toLowerCase().includes(query.toLowerCase()));
  const categories = [...new Set(items.map((i) => i.data.category))];
  return (
    <div className="max-w-4xl">
      <PageHeader icon={<BookOpenCheck className="h-6 w-6" />} title={t("guides.title")} subtitle={t("guides.subtitle")} />
      <div className="relative mb-6">
        <Search className="pointer-events-none absolute left-4 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-500" />
        <input className="input pl-11" placeholder={t("guides.search")} value={query} onChange={(e) => setQuery(e.target.value)} />
      </div>
      <div className="space-y-8">
        {categories.map((category) => (
          <section key={category}>
            <h2 className="mb-3 text-sm font-semibold uppercase tracking-[0.14em] text-slate-500">{category}</h2>
            <div className="space-y-3">
              {items.filter((i) => i.data.category === category).map((i) => <Guide key={i.id} id={i.id} defaultOpen={!!query} />)}
            </div>
          </section>
        ))}
        {!items.length && <p className="text-sm text-slate-500">{t("common.empty")}</p>}
      </div>
    </div>
  );
}
