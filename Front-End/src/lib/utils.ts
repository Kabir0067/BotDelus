import { clsx, type ClassValue } from "clsx";
import { twMerge } from "tailwind-merge";

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs));
}

export function localeTag(lang = "ru") {
  if (lang === "ru") return "ru-RU";
  if (lang === "tg") return "tg-TJ";
  return "en-US";
}

export function formatNumber(value: number | null | undefined, lang = "ru") {
  return new Intl.NumberFormat(localeTag(lang)).format(value ?? 0);
}

export function formatDate(value?: string | null, lang = "ru", withTime = true) {
  if (!value) return "—";
  const date = new Date(value);
  return new Intl.DateTimeFormat(localeTag(lang), {
    day: "2-digit",
    month: "short",
    ...(withTime ? { hour: "2-digit", minute: "2-digit" } : { year: "numeric" }),
  }).format(date);
}

export function timeAgo(value?: string | null, lang = "ru") {
  if (!value) return "—";
  const diff = (Date.now() - new Date(value).getTime()) / 1000;
  let rtf: Intl.RelativeTimeFormat;
  try {
    rtf = new Intl.RelativeTimeFormat(lang, { numeric: "auto" });
  } catch {
    rtf = new Intl.RelativeTimeFormat("en", { numeric: "auto" });
  }
  if (diff < 60) return rtf.format(-Math.round(diff), "second");
  if (diff < 3600) return rtf.format(-Math.round(diff / 60), "minute");
  if (diff < 86400) return rtf.format(-Math.round(diff / 3600), "hour");
  return rtf.format(-Math.round(diff / 86400), "day");
}

export function initials(name?: string) {
  if (!name) return "?";
  return name
    .split(/[\s@.]+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((p) => p[0]?.toUpperCase())
    .join("");
}

export function uid(prefix = "n") {
  return `${prefix}_${Math.random().toString(36).slice(2, 8)}`;
}

/** Tiny, safe markdown → HTML for AI answers (bold, italic, code, lists, headings, links). */
export function renderMarkdown(text: string) {
  const esc = (s: string) => s.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
  const lines = esc(text || "").split("\n");
  const html: string[] = [];
  let list: "ul" | "ol" | null = null;
  const inline = (s: string) =>
    s
      .replace(/`([^`]+)`/g, "<code>$1</code>")
      .replace(/\*\*(.+?)\*\*/g, "<b>$1</b>")
      .replace(/(^|[^*])\*([^*\n]+)\*/g, "$1<i>$2</i>")
      .replace(/\[([^\]]+)\]\((https?:\/\/[^)\s]+)\)/g, '<a href="$2" target="_blank" rel="noopener" class="text-aqua-300 underline">$1</a>');
  const close = () => {
    if (list) html.push(`</${list}>`);
    list = null;
  };
  for (const raw of lines) {
    const line = raw.trimEnd();
    const ol = line.match(/^\s*\d+[.)]\s+(.*)/);
    const ul = line.match(/^\s*[-*•]\s+(.*)/);
    if (ol || ul) {
      const kind = ol ? "ol" : "ul";
      if (list !== kind) {
        close();
        html.push(`<${kind}>`);
        list = kind;
      }
      html.push(`<li>${inline((ol || ul)![1])}</li>`);
      continue;
    }
    close();
    if (/^#{1,6}\s/.test(line)) html.push(`<h3>${inline(line.replace(/^#{1,6}\s/, ""))}</h3>`);
    else if (/^&gt;\s?/.test(line)) html.push(`<blockquote>${inline(line.replace(/^&gt;\s?/, ""))}</blockquote>`);
    else if (line.trim()) html.push(`<p>${inline(line)}</p>`);
  }
  close();
  return html.join("");
}

export async function copyText(text: string) {
  try {
    await navigator.clipboard.writeText(text);
    return true;
  } catch {
    return false;
  }
}
