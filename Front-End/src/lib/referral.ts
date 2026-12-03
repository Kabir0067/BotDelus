// Remembers an invitation code (?ref=CODE) from any page for 30 days, so it survives browsing before sign-up.
const KEY = "bg-ref";
const TTL = 30 * 24 * 3600 * 1000;

export function captureReferral(search: string = window.location.search) {
  const code = new URLSearchParams(search).get("ref");
  if (!code || !/^[A-Za-z0-9]{4,16}$/.test(code)) return;
  try {
    localStorage.setItem(KEY, JSON.stringify({ code: code.toUpperCase(), at: Date.now() }));
  } catch {
    /* storage unavailable */
  }
}

export function getReferral(): string {
  try {
    const raw = JSON.parse(localStorage.getItem(KEY) || "null");
    return raw && Date.now() - raw.at < TTL ? raw.code : "";
  } catch {
    return "";
  }
}
