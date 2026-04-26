"""
Russian number-word parser.
Converts phrases like "тридцать пять минут" into (35, "минут").
"""

import re

_UNITS = {
    'ноль': 0, 'нуль': 0,
    'один': 1, 'одна': 1, 'одно': 1, 'одну': 1,
    'два': 2, 'две': 2,
    'три': 3,
    'четыре': 4,
    'пять': 5,
    'шесть': 6,
    'семь': 7,
    'восемь': 8, 'восемь': 8,
    'девять': 9,
}

_TEENS = {
    'десять': 10,
    'одиннадцать': 11, 'одинадцать': 11,
    'двенадцать': 12,
    'тринадцать': 13,
    'четырнадцать': 14,
    'пятнадцать': 15, 'пятнадцать': 15,
    'шестнадцать': 16,
    'семнадцать': 17,
    'восемнадцать': 18,
    'девятнадцать': 19,
}

_TENS = {
    'двадцать': 20,
    'тридцать': 30,
    'сорок': 40,
    'пятьдесят': 50,
    'шестьдесят': 60,
    'семьдесят': 70,
    'восемьдесят': 80,
    'девяносто': 90,
}

_HUNDREDS = {
    'сто': 100,
    'двести': 200,
    'триста': 300,
    'четыреста': 400,
    'пятьсот': 500,
    'шестьсот': 600,
    'семьсот': 700,
    'восемьсот': 800,
    'девятьсот': 900,
}

_SCALES = {
    'тысяч': 1000, 'тысяча': 1000, 'тысячи': 1000,
    'миллион': 1_000_000, 'миллиона': 1_000_000, 'миллионов': 1_000_000,
}

_ALL_WORDS = {}
_ALL_WORDS.update(_UNITS)
_ALL_WORDS.update(_TEENS)
_ALL_WORDS.update(_TENS)
_ALL_WORDS.update(_HUNDREDS)
_ALL_WORDS.update(_SCALES)

_TIME_UNITS = {
    'секунд': 1, 'секунда': 1, 'секунды': 1, 'сек': 1,
    'минут': 60, 'минута': 60, 'минуту': 60, 'минуты': 60, 'мин': 60,
    'час': 3600, 'часа': 3600, 'часов': 3600,
}

_HALF = {
    'полчаса': 30 * 60,
    'полчасика': 30 * 60,
    'полтора': 90 * 60,
}


def _tokens_to_number(tokens: list[str]) -> int | None:
    total = 0
    current = 0
    found = False

    for tok in tokens:
        if tok in _HUNDREDS:
            current += _HUNDREDS[tok]
            found = True
        elif tok in _TENS:
            current += _TENS[tok]
            found = True
        elif tok in _TEENS:
            current += _TEENS[tok]
            found = True
        elif tok in _UNITS:
            val = _UNITS[tok]
            if val == 1 and any(t in _SCALES for t in tokens[tokens.index(tok) + 1:tokens.index(tok) + 2]):
                current += 1
            else:
                current += val
            found = True
        elif tok in _SCALES:
            base = current if current else 1
            total += base * _SCALES[tok]
            current = 0
            found = True
        else:
            break

    total += current
    return total if found else None


def parse_time_phrase(text: str) -> int | None:
    """
    Parse a Russian time phrase and return total seconds.
    Handles: "десять минут", "тридцать пять секунд", "два часа",
             "полтора часа", "полчаса", "10 минут" (digits too).
    Returns None if no time expression found.
    """
    text = text.lower().strip()

    for phrase, secs in _HALF.items():
        if phrase in text:
            return secs

    words = re.findall(r'[а-яё]+', text)

    number = None
    time_mult = None

    i = 0
    while i < len(words):
        if words[i] in _TIME_UNITS:
            time_mult = _TIME_UNITS[words[i]]
            i += 1
            continue

        num_tokens = []
        while i < len(words) and words[i] in _ALL_WORDS and words[i] not in _TIME_UNITS:
            num_tokens.append(words[i])
            i += 1

        if num_tokens:
            number = _tokens_to_number(num_tokens)
            continue

        i += 1

    if number is None:
        m = re.search(r'(\d+)', text)
        if m:
            number = int(m.group(1))

    if time_mult is None:
        for w in words:
            if w in _TIME_UNITS:
                time_mult = _TIME_UNITS[w]
                break

    if number is not None and time_mult is not None:
        return number * time_mult

    if number is not None and time_mult is None:
        return number * 60

    return None


def extract_number(text: str) -> int | None:
    """
    Extract just the number from Russian text.
    "тридцать пять" -> 35, "десять" -> 10, "5" -> 5.
    Returns None if no number found.
    """
    words = re.findall(r'[а-яё]+', text.lower())
    num_tokens = []
    for w in words:
        if w in _ALL_WORDS and w not in _TIME_UNITS:
            num_tokens.append(w)
    if num_tokens:
        return _tokens_to_number(num_tokens)
    m = re.search(r'(\d+)', text)
    if m:
        return int(m.group(1))
    return None
