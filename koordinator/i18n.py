"""Translate application labels only. Workspace content stays in its original language."""
from contextvars import ContextVar

from starlette.requests import Request

from koordinator.ru import MESSAGES

LANGUAGES = {"en": "English", "ru": "Русский"}
language = ContextVar("language", default="en")


def tr(text: str) -> str:
    return MESSAGES.get(text, text) if language.get() == "ru" else text


def localized(app):
    async def dispatch(scope, receive, send):
        if scope["type"] != "http":
            return await app(scope, receive, send)
        selected = Request(scope).cookies.get("koordinator_lang")
        token = language.set(selected if selected in LANGUAGES else "en")
        try:
            await app(scope, receive, send)
        finally:
            language.reset(token)

    return dispatch


def language_picker():
    options = "".join(
        f'<option value="{code}" lang="{code}"{" selected" if code == language.get() else ""}>{name}</option>'
        for code, name in LANGUAGES.items()
    )
    return f'<select class="language-picker" aria-label="{tr("Language")}" data-language>{options}</select>'
