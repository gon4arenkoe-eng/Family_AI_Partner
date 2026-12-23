from __future__ import annotations

import re
from dataclasses import dataclass
from urllib.parse import quote_plus


@dataclass(frozen=True)
class ComputerIntent:
    capability: str
    command: str
    parameters: dict
    label: str


_APP_ALIASES: tuple[tuple[tuple[str, ...], str, str], ...] = (
    (("блокнот", "notepad"), "notepad.exe", "Блокнот"),
    (("калькулятор", "calculator", "calc"), "calc.exe", "Калькулятор"),
    (("проводник", "explorer", "файлы"), "explorer.exe", "Проводник"),
    (("paint", "паинт"), "mspaint.exe", "Paint"),
    (("edge", "эдж", "microsoft edge", "браузер"), "msedge.exe", "Microsoft Edge"),
    (("chrome", "хром", "google chrome"), "chrome.exe", "Google Chrome"),
    (("word", "ворд"), "winword.exe", "Microsoft Word"),
    (("excel", "эксель"), "excel.exe", "Microsoft Excel"),
    (("powerpoint", "пауэрпоинт", "презентации"), "powerpnt.exe", "Microsoft PowerPoint"),
    (("outlook", "аутлук"), "outlook.exe", "Microsoft Outlook"),
    (("vs code", "vscode", "visual studio code", "код"), "code.exe", "Visual Studio Code"),
)

_SITE_ALIASES: tuple[tuple[tuple[str, ...], str, str], ...] = (
    (("youtube", "ютуб"), "https://www.youtube.com", "YouTube"),
    (("google", "гугл"), "https://www.google.com", "Google"),
    (("яндекс", "yandex"), "https://ya.ru", "Яндекс"),
    (("gmail", "гмейл", "почту gmail"), "https://mail.google.com", "Gmail"),
)

_OPEN_WORDS = (
    "открой", "открыть", "запусти", "запустить", "включи",
    "open", "start", "launch",
)


def _normalized(text: str) -> str:
    value = " ".join((text or "").casefold().replace("ё", "е").strip().split())
    value = re.sub(r"^(?:фима|fima)[,.:;!?\s-]*", "", value)
    return value.strip()


def parse_computer_intent(text: str) -> ComputerIntent | None:
    value = _normalized(text)
    if not value or value.startswith(("не ", "не надо", "отмени", "как ", "почему ", "можешь ")):
        return None

    # Search is a deterministic browser action, not an LLM/tool hallucination.
    search = re.match(
        r"^(?:найди|поищи|найти|поиск)\s+(?:в\s+интернете\s+|в\s+гугле\s+)?(.+)$",
        value,
    )
    if search and search.group(1).strip():
        query = search.group(1).strip()
        return ComputerIntent(
            capability="computer.browser.open",
            command="open",
            parameters={"url": "https://www.google.com/search?q=" + quote_plus(query)},
            label=f"Поиск «{query[:80]}»",
        )

    if not any(value.startswith(word + " ") for word in _OPEN_WORDS):
        return None
    if re.search(r"\bи\s+(?:создай|удали|отправь|напиши|запиши|сохрани|выполни)\b", value):
        return None

    # Literal URLs/domains first.
    url_match = re.search(r"https?://[^\s]+", value)
    if url_match:
        url = url_match.group(0).rstrip(".,;!?)")
        return ComputerIntent(
            capability="computer.browser.open",
            command="open",
            parameters={"url": url},
            label=url,
        )

    domain_match = re.search(
        r"(?:сайт\s+)?([a-z0-9][a-z0-9.-]+\.(?:ru|com|net|org|io|ai|dev)(?:/[^\s]*)?)",
        value,
    )
    if domain_match:
        domain = domain_match.group(1).rstrip(".,;!?)")
        return ComputerIntent(
            capability="computer.browser.open",
            command="open",
            parameters={"url": "https://" + domain},
            label=domain,
        )

    for aliases, url, label in _SITE_ALIASES:
        if any(alias in value for alias in aliases):
            return ComputerIntent(
                capability="computer.browser.open",
                command="open",
                parameters={"url": url},
                label=label,
            )

    for aliases, target, label in _APP_ALIASES:
        if any(alias in value for alias in aliases):
            return ComputerIntent(
                capability="computer.apps.launch",
                command="launch",
                parameters={"target": target, "args": []},
                label=label,
            )

    return None


def parse_computer_intents(text: str) -> list[ComputerIntent] | None:
    """Bounded multi-step deterministic planner; reject partial/unrecognized work."""
    normalized = _normalized(text)
    # Split only explicit action sequencing, not conjunctions in site names.
    parts = re.split(r"\s*(?:;|\bзатем\b|\bпотом\b|\bпосле этого\b|\s+и\s+(?=открой\b|запусти\b|найди\b))\s*", normalized)
    parts = [re.sub(r"^и\s+", "", p.strip()) for p in parts if p.strip()]
    if len(parts) > 5:
        return None
    found = [parse_computer_intent(p) for p in parts]
    if not found or any(i is None for i in found):
        return None
    return found
