"""AI idea generator: business brief → ready-to-build chatbot ideas."""
from __future__ import annotations

from apps.common.i18n import localized
from apps.common.text import truncate

from .models import IdeaSession
from .prompts import IDEAS_PROMPT, IDENTITY_RULE, LANGUAGE_NAMES
from .router import AIUnavailableError
from .services import json_validator, run_completion

DIFFICULTIES = {"easy", "medium", "advanced"}
CHANNELS = {"telegram", "web", "both"}


def _str_list(value, limit: int, item_len: int = 200) -> list[str]:
    if not isinstance(value, list):
        return []
    return [truncate(str(v).strip(), item_len) for v in value if str(v).strip()][:limit]


def normalize_idea(raw: dict, template_slugs: set[str]) -> dict:
    if not isinstance(raw, dict) or not str(raw.get("title", "")).strip():
        raise ValueError("idea without title")
    faq = []
    for item in raw.get("faq") or []:
        if isinstance(item, dict) and item.get("q") and item.get("a"):
            faq.append({"q": truncate(str(item["q"]), 200), "a": truncate(str(item["a"]), 600)})
    template = str(raw.get("template", "")).strip()
    return {
        "title": truncate(str(raw["title"]).strip(), 80),
        "summary": truncate(str(raw.get("summary", "")).strip(), 500),
        "audience": truncate(str(raw.get("audience", "")).strip(), 200),
        "problem": truncate(str(raw.get("problem", "")).strip(), 300),
        "features": _str_list(raw.get("features"), 8),
        "user_flow": _str_list(raw.get("user_flow"), 8),
        "welcome_message": truncate(str(raw.get("welcome_message", "")).strip(), 600),
        "faq": faq[:8],
        "monetization": truncate(str(raw.get("monetization", "")).strip(), 300),
        "kpis": _str_list(raw.get("kpis"), 5, 120),
        "difficulty": raw.get("difficulty") if raw.get("difficulty") in DIFFICULTIES else "easy",
        "template": template if template in template_slugs else "ai-assistant",
        "channel": raw.get("channel") if raw.get("channel") in CHANNELS else "both",
    }


def brief_text(brief: dict) -> str:
    labels = {"industry": "Business / industry", "goal": "Main goal", "audience": "Audience", "channel": "Channel",
              "tone": "Tone of voice", "details": "Details"}
    return "\n".join(f"{labels[k]}: {brief[k]}" for k in labels if brief.get(k))


def fallback_ideas(brief: dict, language: str, count: int) -> list[dict]:
    from apps.flows.templates import TEMPLATES, match_templates

    ideas = []
    for template in match_templates(" ".join(str(v) for v in brief.values()), limit=count) or TEMPLATES[:count]:
        ideas.append({
            "title": localized(template["name"], language),
            "summary": localized(template["description"], language),
            "audience": "",
            "problem": "",
            "features": [localized(f, language) for f in template.get("features", [])],
            "user_flow": [],
            "welcome_message": "",
            "faq": [],
            "monetization": "",
            "kpis": [],
            "difficulty": "easy",
            "template": template["slug"],
            "channel": "both",
        })
    return ideas


def generate_ideas(*, user, workspace, brief: dict, language: str, count: int = 3) -> IdeaSession:
    from apps.flows.templates import TEMPLATE_SLUGS

    slugs = set(TEMPLATE_SLUGS)
    validate_json = json_validator(list_key="ideas", min_items=1)

    def validator(text: str):
        data = validate_json(text)
        ideas = []
        for raw in data["ideas"]:
            try:
                ideas.append(normalize_idea(raw, slugs))
            except ValueError:
                continue
        if not ideas:
            raise ValueError("no usable ideas")
        return ideas

    system = IDEAS_PROMPT.format(templates=", ".join(sorted(slugs)), count=count,
                                 language_name=LANGUAGE_NAMES[language]) + "\n" + IDENTITY_RULE
    try:
        result = run_completion(
            [{"role": "system", "content": system}, {"role": "user", "content": brief_text(brief)}],
            feature="ideas", workspace=workspace, user=user, temperature=0.85, max_tokens=4000, validator=validator,
        )
        ideas, source, model = result.parsed[:count], "ai", result.model
    except AIUnavailableError:
        ideas, source, model = fallback_ideas(brief, language, count), "fallback", ""
    return IdeaSession.objects.create(user=user, workspace=workspace, brief=brief, ideas=ideas, language=language,
                                      source=source, model_id=model)


def idea_to_description(idea: dict) -> str:
    parts = [idea.get("title", ""), idea.get("summary", "")]
    if idea.get("features"):
        parts.append("Features: " + "; ".join(idea["features"]))
    if idea.get("user_flow"):
        parts.append("Flow: " + " → ".join(idea["user_flow"]))
    return "\n".join(p for p in parts if p)
