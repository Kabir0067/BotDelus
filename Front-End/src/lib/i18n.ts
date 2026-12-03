import { useCallback } from "react";
import en from "@/locales/en";
import ru from "@/locales/ru";
import tg from "@/locales/tg";
import { type Lang, useSession } from "./store";

const dictionaries: Record<Lang, Record<string, any>> = { en, ru, tg };

function lookup(dict: Record<string, any>, key: string): any {
  return key.split(".").reduce<any>((node, part) => (node == null ? undefined : node[part]), dict);
}

export function translate(lang: Lang, key: string, params?: Record<string, string | number>): string {
  let value = lookup(dictionaries[lang], key);
  if (typeof value !== "string") value = lookup(dictionaries.en, key);
  if (typeof value !== "string") return key;
  if (params) {
    value = value.replace(/\{(\w+)\}/g, (_: string, name: string) => String(params[name] ?? `{${name}}`));
  }
  return value;
}

export type TFunction = (key: string, params?: Record<string, string | number>) => string;

export function useT(): TFunction {
  const lang = useSession((s) => s.lang);
  return useCallback((key, params) => translate(lang, key, params), [lang]);
}

export function useLang(): Lang {
  return useSession((s) => s.lang);
}

const pluralRules: Partial<Record<Lang, Intl.PluralRules>> = {};

/** Correct plural word for a number: plural("ru", 3, "bots") → "бота", plural("ru", 15, "bots") → "ботов". */
export function plural(lang: Lang, n: number, key: string): string {
  const loc = lang === "ru" ? "ru-RU" : lang === "tg" ? "tg-TJ" : "en-US";
  const rules = (pluralRules[lang] ??= new Intl.PluralRules(loc));
  const forms = lookup(dictionaries[lang], `plural.${key}`) || lookup(dictionaries.en, `plural.${key}`) || {};
  return forms[rules.select(n)] ?? forms.other ?? key;
}

/** Pick a value from {en, ru, tg} objects returned by some endpoints. */
export function pick(value: any, lang: Lang) {
  if (value && typeof value === "object" && ("en" in value || "ru" in value || "tg" in value)) {
    return value[lang] || value.en || value.ru || value.tg;
  }
  return value;
}
