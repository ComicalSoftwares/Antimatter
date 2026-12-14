import json
from pathlib import Path

LOCALES_DIR = Path(__file__).resolve().parent / "locales"
SUPPORTED_LANGUAGES = {
    "en": "English",
    "fr": "Français",
    "es": "Español",
    "pt": "Português",
    "de": "Deutsch",
    "it": "Italiano",
    "nl": "Nederlands",
    "pl": "Polski",
    "tr": "Türkçe",
    "bn": "Bengali",
}

_current_lang = "en"
_strings: dict[str, str] = {}
_fallback: dict[str, str] = {}


def _load_locale(lang: str) -> dict[str, str]:
    path = LOCALES_DIR / f"{lang}.json"
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return (
            {str(k): str(v) for k, v in data.items()} if isinstance(data, dict) else {}
        )
    except (OSError, ValueError):
        return {}


def set_language(lang: str):
    global _current_lang, _strings, _fallback
    _fallback = _load_locale("en")
    _current_lang = lang if lang in SUPPORTED_LANGUAGES else "en"
    _strings = _load_locale(_current_lang) if _current_lang != "en" else dict(_fallback)


def get_language() -> str:
    return _current_lang


def t(key: str, **kwargs) -> str:
    if not _fallback:
        set_language(_current_lang)
    template = _strings.get(key) or _fallback.get(key) or key
    return template.format(**kwargs) if kwargs else template
