"""PRD M2 criterion 3, catalogue side: every string exists in German and English."""

import pytest

from app.i18n import DEFAULT_LANG, LANGUAGES, STRINGS, t


@pytest.mark.parametrize("key", sorted(STRINGS))
def test_every_string_has_all_languages(key: str) -> None:
    assert set(STRINGS[key]) == set(LANGUAGES)


def test_german_is_default_and_fallback() -> None:
    assert DEFAULT_LANG == "de"
    assert t("tables_found", "xx", n=3) == t("tables_found", "de", n=3)
