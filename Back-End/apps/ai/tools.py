"""AI text tools for the builder: improve / shorten / translate texts, FAQ and instruction generators."""
from __future__ import annotations

from apps.common.text import truncate

from .prompts import FAQ_PROMPT, IDENTITY_RULE, LANGUAGE_NAMES, SYSTEM_PROMPT_PROMPT, TOOL_PROMPTS
from .services import json_validator, run_completion

TEXT_ACTIONS = list(TOOL_PROMPTS)


def text_tool(*, action: str, text: str, target_language: str, user=None, workspace=None) -> str:
    instruction = TOOL_PROMPTS[action].format(target_name=LANGUAGE_NAMES[target_language])
    system = (f"You are a professional editor for chatbot texts. {instruction} Preserve placeholders like "
              f"{{{{first_name}}}}, URLs and line breaks. Return only the resulting text without quotes or comments. "
              f"{IDENTITY_RULE}")
    result = run_completion(
        [{"role": "system", "content": system}, {"role": "user", "content": truncate(text, 6000)}],
        feature=f"tools:{action}", workspace=workspace, user=user, temperature=0.4, max_tokens=2000,
        strategy="fast", raise_app_error=True,
    )
    return result.text.strip().strip('"').strip("«»")


def generate_faq(*, business: str, count: int, language: str, user=None, workspace=None) -> list[dict]:
    validator = json_validator(list_key="faq", min_items=1)
    system = FAQ_PROMPT.format(count=count, language_name=LANGUAGE_NAMES[language]) + "\n" + IDENTITY_RULE
    result = run_completion(
        [{"role": "system", "content": system}, {"role": "user", "content": truncate(business, 3000)}],
        feature="tools:faq", workspace=workspace, user=user, temperature=0.6, max_tokens=3000, validator=validator,
        raise_app_error=True,
    )
    return [{"q": truncate(str(i["q"]), 250), "a": truncate(str(i["a"]), 1000)}
            for i in result.parsed["faq"] if isinstance(i, dict) and i.get("q") and i.get("a")][:count]


def generate_system_prompt(*, business: str, language: str, user=None, workspace=None) -> str:
    system = SYSTEM_PROMPT_PROMPT.format(language_name=LANGUAGE_NAMES[language]) + "\n" + IDENTITY_RULE
    result = run_completion(
        [{"role": "system", "content": system}, {"role": "user", "content": truncate(business, 3000)}],
        feature="tools:system_prompt", workspace=workspace, user=user, temperature=0.5, max_tokens=1200,
        raise_app_error=True,
    )
    return result.text.strip()
