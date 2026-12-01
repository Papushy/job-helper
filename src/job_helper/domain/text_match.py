"""Comparación de texto con normalización y coincidencia por palabra completa."""

from __future__ import annotations

import unicodedata


def normalize(text: str) -> str:
    decomposed = unicodedata.normalize("NFD", text)
    without_marks = "".join(
        char for char in decomposed if unicodedata.category(char) != "Mn"
    )
    return without_marks.casefold()


def _is_word_char(char: str) -> bool:
    category = unicodedata.category(char)
    return category.startswith("L") or category.startswith("N")


def contains_term(text: str, term: str) -> bool:
    normalized_text = normalize(text)
    normalized_term = normalize(term)
    if not normalized_term:
        return False

    start = 0
    while True:
        position = normalized_text.find(normalized_term, start)
        if position < 0:
            return False
        before_ok = position == 0 or not _is_word_char(normalized_text[position - 1])
        after_index = position + len(normalized_term)
        after_ok = after_index >= len(normalized_text) or not _is_word_char(
            normalized_text[after_index]
        )
        if before_ok and after_ok:
            return True
        start = position + 1
