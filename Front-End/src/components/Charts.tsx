import { Area, AreaChart, Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";

const tooltipStyle = {
  background: "rgba(19,17,43,.92)",
  border: "1px solid rgba(255,255,255,.12)",
  borderRadius: 16,
  backdropFilter: "blur(12px)",
  color: "#fff",
  fontSize: 12,
};

export function ActivityChart({ data, series, height = 280 }: {
  data: any[]; series: { key: string; label: string; color: string }[]; height?: number;
}) {
  return (
    <ResponsiveContainer width="100%" height={height}>
      <AreaChart data={data} margin={{ top: 10, right: 6, left: -18, bottom: 0 }}>
        <defs>
          {series.map((s) => (
            <linearGradient key={s.key} id={`g-${s.key}`} x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor={s.color} stopOpacity={0.45} />
              <stop offset="100%" stopColor={s.color} stopOpacity={0} />
            </linearGradient>
          ))}
        </defs>
        <CartesianGrid stroke="rgba(255,255,255,.06)" vertical={false} />
        <XAxis dataKey="label" stroke="rgba(255,255,255,.35)" fontSize={11} tickLine={false} axisLine={false} minTickGap={24} />
        <YAxis stroke="rgba(255,255,255,.35)" fontSize={11} tickLine={false} axisLine={false} allowDecimals={false} />
        <Tooltip contentStyle={tooltipStyle} cursor={{ stroke: "rgba(255,255,255,.2)" }} />
        {series.map((s) => (
          <Area key={s.key} type="monotone" dataKey={s.key} name={s.label} stroke={s.color} strokeWidth={2.5}
            fill={`url(#g-${s.key})`} dot={false} activeDot={{ r: 5, strokeWidth: 0 }} />
        ))}
      </AreaChart>
    </ResponsiveContainer>
  );
}

export function HourChart({ data, height = 200, label }: { data: { hour: number; messages: number }[]; height?: number; label: string }) {
  return (
    <ResponsiveContainer width="100%" height={height}>
      <BarChart data={data} margin={{ top: 6, right: 0, left: -24, bottom: 0 }}>
        <defs>
          <linearGradient id="bar" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stopColor="#67e8f9" />
            <stop offset="100%" stopColor="#7c6cff" />
          </linearGradient>
        </defs>
        <XAxis dataKey="hour" stroke="rgba(255,255,255,.35)" fontSize={10} tickLine={false} axisLine={false} interval={2} />
        <YAxis stroke="rgba(255,255,255,.35)" fontSize={10} tickLine={false} axisLine={false} allowDecimals={false} />
        <Tooltip contentStyle={tooltipStyle} cursor={{ fill: "rgba(255,255,255,.05)" }} />
        <Bar dataKey="messages" name={label} fill="url(#bar)" radius={[6, 6, 0, 0]} />
      </BarChart>
    </ResponsiveContainer>
  );
}

export function withLabels(series: any[], lang: string) {
  const loc = lang === "ru" ? "ru-RU" : lang === "tg" ? "tg-TJ" : "en-US";
  const fmt = new Intl.DateTimeFormat(loc, { day: "numeric", month: "short" });
  return (series || []).map((row) => ({ ...row, label: fmt.format(new Date(row.date)) }));
}
