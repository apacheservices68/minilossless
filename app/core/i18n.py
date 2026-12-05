# Author: Banh Vinh (@apacheservices68)
"""Translations based on gettext. English text in the code is the source; catalogs live in assets/locales."""
import gettext
import os

from app.core.constants import BASE_DIR, N_  # noqa: F401  (N_ is re-exported)

LANGUAGES = {"en": "English", "vi": "Tiếng Việt"}
DEFAULT_LANGUAGE = "en"
DOMAIN = "app"
LOCALE_DIR = os.path.join(BASE_DIR, "assets", "locales")

_language = DEFAULT_LANGUAGE
_catalog = gettext.NullTranslations()


def set_language(code: str) -> None:
    """Select the language. Call before the widgets are created: they read their text once."""
    global _language, _catalog
    _language = code if code in LANGUAGES else DEFAULT_LANGUAGE
    # 12052026 English has no catalog and a missing catalog falls back to the source text
    _catalog = gettext.translation(DOMAIN, LOCALE_DIR, languages=[_language], fallback=True)


def current_language() -> str:
    return _language


def _(message: str) -> str:
    return _catalog.gettext(message)
