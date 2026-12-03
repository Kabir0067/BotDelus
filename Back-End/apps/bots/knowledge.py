"""Knowledge base: text extraction, chunking and bilingual (EN/RU) BM25 retrieval.

Works without paid embedding APIs: light stemming handles Russian/English morphology,
BM25 ranks chunks, FAQ pairs can answer instantly without spending AI requests.
"""
from __future__ import annotations

import io
import logging
import difflib
import math
import re
import zipfile
from collections import Counter
from html.parser import HTMLParser

from django.core.cache import cache
from django.db import transaction

logger = logging.getLogger("botdelus.knowledge")

WORD_RE = re.compile(r"[a-zа-яё0-9]+", re.I)
STOPWORDS = set("""
a an the and or but if of to in on at by for with from as is are was were be been being it its this that these those
i you he she we they me my your our their what which who whom how why when where do does did can could would should
will shall may might not no yes so than then there here about into over also just very
и в во не что он на я с со как а то все она так его но да ты к у же вы за бы по только ее мне было вот от меня еще
нет о из ему теперь когда даже ну вдруг ли если уже или ни быть был него до вас нибудь опять уж вам ведь там потом
себя ничего ей может они тут где есть надо ней для мы тебя их чем была сам чтоб без будто чего раз тоже себе под
будет ж тогда кто этот того потому этого какой совсем ним здесь этом один почти мой тем чтобы нее сейчас были куда
зачем всех никогда можно при наконец два об другой хоть после над больше тот через эти нас про всего них какая много
разве три эту моя впрочем хорошо свою этой перед иногда лучше чуть том нельзя такой им более всегда конечно всю между
""".split())
RU_ENDINGS = sorted("""
иями ями ами ией иям ием иях ого его ому ему ыми ими ыми ость ости ение ения ание ания ться тся ешь ете ишь ите ает
яет ует ют ут ат ят ит ет ем им ым ом ой ей ий ый ая яя ое ее ие ые ую юю ах ях ам ям ов ев ия ья ью ть ти а я о е ы
и у ю ь й
""".split(), key=len, reverse=True)
EN_SUFFIXES = ("ingly", "edly", "ing", "ies", "ied", "ed", "es", "ly", "s")


def stem(word: str) -> str:
    word = word.lower().replace("ё", "е")
    if re.search("[а-я]", word):
        if len(word) > 4:
            for ending in RU_ENDINGS:
                if word.endswith(ending) and len(word) - len(ending) >= 3:
                    word = word[: -len(ending)]
                    break
        if len(word) > 4 and word[-1] in "аяоеыиуюьй":
            word = word[:-1]
        return word[:8]
    for suffix in EN_SUFFIXES:
        if word.endswith(suffix) and len(word) - len(suffix) >= 3:
            word = word[: -len(suffix)]
            break
    return word[:10]


def tokenize(text: str) -> list[str]:
    return [stem(w) for w in WORD_RE.findall((text or "").lower()) if w.lower() not in STOPWORDS and len(w) > 1]


def chunk_text(text: str, size: int = 900, overlap: int = 150) -> list[str]:
    text = re.sub(r"[ \t]+", " ", (text or "").replace("\r", "")).strip()
    if not text:
        return []
    paragraphs = [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]
    chunks, current = [], ""
    for paragraph in paragraphs:
        while len(paragraph) > size:
            cut = paragraph.rfind(". ", 0, size)
            cut = cut + 1 if cut > size * 0.5 else size
            piece, paragraph = paragraph[:cut].strip(), paragraph[cut:].strip()
            if current:
                chunks.append(current)
                current = ""
            chunks.append(piece)
        if len(current) + len(paragraph) + 2 <= size:
            current = f"{current}\n\n{paragraph}".strip()
        else:
            if current:
                chunks.append(current)
            current = paragraph
    if current:
        chunks.append(current)
    if overlap and len(chunks) > 1:
        chunks = [chunks[0]] + [f"{chunks[i - 1][-overlap:]} {chunks[i]}".strip() for i in range(1, len(chunks))]
    return chunks


# --------------------------------------------------------------------------- extraction
class _HTMLText(HTMLParser):
    SKIP = {"script", "style", "noscript", "svg", "nav", "footer", "header", "form", "iframe"}
    BLOCK = {"p", "div", "br", "li", "h1", "h2", "h3", "h4", "h5", "h6", "tr", "section", "article"}

    def __init__(self):
        super().__init__()
        self.parts: list[str] = []
        self.skip = 0
        self.title = ""
        self._in_title = False

    def handle_starttag(self, tag, attrs):
        if tag in self.SKIP:
            self.skip += 1
        elif tag == "title":
            self._in_title = True
        elif tag in self.BLOCK:
            self.parts.append("\n")

    def handle_endtag(self, tag):
        if tag in self.SKIP and self.skip:
            self.skip -= 1
        elif tag == "title":
            self._in_title = False
        elif tag in self.BLOCK:
            self.parts.append("\n")

    def handle_data(self, data):
        if self._in_title:
            self.title += data
        elif not self.skip:
            self.parts.append(data)


def html_to_text(html: str) -> tuple[str, str]:
    parser = _HTMLText()
    parser.feed(html or "")
    text = re.sub(r"\n\s*\n\s*\n+", "\n\n", "".join(parser.parts))
    text = re.sub(r"[ \t]+", " ", text)
    return parser.title.strip()[:200], text.strip()


def _decode(raw: bytes) -> str:
    for encoding in ("utf-8-sig", "cp1251", "latin-1"):
        try:
            return raw.decode(encoding)
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", errors="replace")


def extract_pdf(raw: bytes) -> str:
    from pypdf import PdfReader

    reader = PdfReader(io.BytesIO(raw))
    return "\n\n".join((page.extract_text() or "") for page in reader.pages[:300])


def extract_docx(raw: bytes) -> str:
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        xml = archive.read("word/document.xml").decode("utf-8", errors="ignore")
    xml = re.sub(r"</w:p>", "\n", xml)
    return re.sub(r"<[^>]+>", "", xml)


def extract_file(name: str, raw: bytes) -> str:
    lower = name.lower()
    if lower.endswith(".pdf"):
        return extract_pdf(raw)
    if lower.endswith(".docx"):
        return extract_docx(raw)
    if lower.endswith((".html", ".htm")):
        return html_to_text(_decode(raw))[1]
    if lower.endswith((".txt", ".md", ".csv", ".json", ".tsv", ".xml", ".yaml", ".yml")):
        return _decode(raw)
    raise ValueError("unsupported")


def fetch_url(url: str) -> tuple[str, str]:
    from apps.common.net import safe_request

    response = safe_request("GET", url, timeout=15, max_bytes=3_000_000,
                            headers={"Accept": "text/html,text/plain;q=0.9,*/*;q=0.5"})
    if response.status_code >= 400:
        raise ValueError(f"HTTP {response.status_code}")
    content_type = response.headers.get("content-type", "")
    if "pdf" in content_type:
        return url, extract_pdf(response.content)
    if "html" in content_type or response.text.lstrip().startswith("<"):
        return html_to_text(response.text)
    return url, response.text


# --------------------------------------------------------------------------- indexing
@transaction.atomic
def index_source(source, *, max_chars: int = 400_000) -> int:
    from .models import Bot, KnowledgeChunk, KnowledgeSource

    text = (source.content or "")[:max_chars]
    KnowledgeChunk.objects.filter(source=source).delete()
    chunks = []
    for position, piece in enumerate(chunk_text(text)):
        terms = Counter(tokenize(piece))
        if terms:
            chunks.append(KnowledgeChunk(source=source, bot_id=source.bot_id, position=position, content=piece,
                                         terms=dict(terms), length=sum(terms.values())))
    KnowledgeChunk.objects.bulk_create(chunks, batch_size=500)
    KnowledgeSource.objects.filter(pk=source.pk).update(
        status=KnowledgeSource.Status.READY, chunks_count=len(chunks), characters=len(text), error=""
    )
    bump_version(source.bot_id)
    return len(chunks)


def bump_version(bot_id):
    from django.db.models import F

    from .models import Bot

    Bot.objects.filter(pk=bot_id).update(knowledge_version=F("knowledge_version") + 1)


def faq_terms(question: str) -> list[str]:
    return sorted(set(tokenize(question)))


def expand_terms(terms: set[str], vocab) -> dict[str, float]:
    """Weighted query terms. Unknown words (typos, other word forms) map to their closest known terms.

    "открываетес" / "достовка" still find "открыва…" / "доставк…" — customers rarely type perfectly.
    """
    weights: dict[str, float] = {}
    known = vocab if isinstance(vocab, (set, dict)) else set(vocab)
    candidates = None
    for term in terms:
        if term in known:
            weights[term] = 1.0
            continue
        if len(term) < 4 or len(known) > 60000:
            continue
        if candidates is None:
            candidates = [t for t in known if len(t) >= 3]
        for close in difflib.get_close_matches(term, candidates, n=2, cutoff=0.78):
            weights[close] = max(weights.get(close, 0.0), 0.7)
    return weights


# --------------------------------------------------------------------------- retrieval
def _corpus(bot):
    key = f"kb:corpus:{bot.pk}:{bot.knowledge_version}"
    corpus = cache.get(key)
    if corpus is None:
        from .models import KnowledgeChunk

        rows = list(KnowledgeChunk.objects.filter(bot=bot, source__status="ready")
                    .values_list("id", "terms", "length")[:20000])
        df: Counter = Counter()
        for _, terms, _ in rows:
            df.update(terms.keys())
        avg = (sum(r[2] for r in rows) / len(rows)) if rows else 0
        corpus = {"rows": rows, "df": dict(df), "avg": avg}
        cache.set(key, corpus, 3600)
    return corpus


def search_chunks(bot, query: str, top_k: int = 4, k1: float = 1.4, b: float = 0.75) -> list[dict]:
    from .models import KnowledgeChunk

    q_terms = set(tokenize(query))
    if not q_terms:
        return []
    corpus = _corpus(bot)
    rows, df, avg = corpus["rows"], corpus["df"], corpus["avg"] or 1
    weights = expand_terms(q_terms, df)
    if not weights:
        return []
    n = len(rows)
    scored = []
    for chunk_id, terms, length in rows:
        score = 0.0
        for term, weight in weights.items():
            tf = terms.get(term)
            if not tf:
                continue
            idf = math.log(1 + (n - df[term] + 0.5) / (df[term] + 0.5))
            score += weight * idf * tf * (k1 + 1) / (tf + k1 * (1 - b + b * length / avg))
        if score > 0:
            scored.append((score, chunk_id))
    scored.sort(reverse=True)
    top = scored[:top_k]
    if not top:
        return []
    chunks = {c.id: c for c in KnowledgeChunk.objects.select_related("source").filter(id__in=[cid for _, cid in top])}
    best = top[0][0]
    return [
        {"score": round(score / best, 3), "raw_score": round(score, 3), "content": chunks[cid].content,
         "source": chunks[cid].source.title, "source_id": str(chunks[cid].source_id)}
        for score, cid in top if cid in chunks
    ]


def match_faq(bot, query: str, top_k: int = 3) -> list[dict]:
    from .models import FAQEntry

    q_terms = set(tokenize(query))
    if not q_terms:
        return []
    entries = []
    vocab: set[str] = set()
    for entry in FAQEntry.objects.filter(bot=bot, is_active=True).only("id", "question", "answer", "terms")[:2000]:
        terms = set(entry.terms or faq_terms(entry.question))
        if terms:
            entries.append((entry, terms))
            vocab |= terms
    weights = expand_terms(q_terms, vocab)
    results = []
    for entry, terms in entries:
        overlap = sum(w for t, w in weights.items() if t in terms)
        if not overlap:
            continue
        score = overlap / len(q_terms | terms) * 0.6 + overlap / len(terms) * 0.4
        results.append({"id": str(entry.id), "question": entry.question, "answer": entry.answer,
                        "score": round(score, 3)})
    results.sort(key=lambda r: -r["score"])
    return results[:top_k]


def build_context(bot, query: str, max_chars: int = 5000) -> str:
    parts, used = [], 0
    for item in match_faq(bot, query, 3):
        block = f"Q: {item['question']}\nA: {item['answer']}"
        parts.append(block)
        used += len(block)
    for item in search_chunks(bot, query, 5):
        if item["score"] < 0.25 or used > max_chars:
            continue
        block = f"[{item['source']}]\n{item['content']}"
        parts.append(block)
        used += len(block)
    return "\n\n---\n\n".join(parts)[:max_chars]
