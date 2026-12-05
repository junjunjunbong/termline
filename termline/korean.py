"""Agree an attached Korean particle with the last syllable of an edited term."""

import re
import unicodedata

# Each pair is ordered by the form after a final consonant, then after a vowel.
PAIRS = (("으로", "로"), ("을", "를"), ("이", "가"), ("은", "는"), ("과", "와"))

HANGUL = r"[가-힣\u1100-\u11ff\u3131-\u318e\ua960-\ua97c\ud7b0-\ud7fb]"
# Match the complete suffix. A particle at the start of a longer noun does
# not make that noun a standalone occurrence.
PARTICLES = (r"들?(?:입니다|이다|이|가|은|는|을|를|의|도|"
             r"(?:에게서|한테서|에서|에게|한테|께서|으로|로|보다|처럼|이나|이랑|하고|과|와|에)"
             r"(?:부터|까지|만)?(?:의|은|는|도)?|(?:부터|까지|만)(?:으로|의|은|는|이|을|도)?)?")
RIGHT_BOUNDARY = rf"(?={PARTICLES}(?!{HANGUL}))"
STANDALONE_END = re.compile(RIGHT_BOUNDARY)


def base_language(code):
    return (code or "").lower().partition("-")[0]


def joined_to_word(text, start, end):
    return bool((start and re.match(HANGUL, text[start]) and re.match(HANGUL, text[start - 1]))
                or (re.match(HANGUL, text[end - 1]) and not STANDALONE_END.match(text, end)))


def particle_forms(lang, tail):
    if base_language(lang) != "ko" or not STANDALONE_END.match(tail):
        return None
    for consonant, vowel in PAIRS:
        for particle in (consonant, vowel):
            if tail.startswith(particle):
                rest = tail[len(particle):]
                # Adjust simple case particles and case plus a topic or focus
                # marker. Leave other compound endings as originally written.
                rest = re.sub(r"^(?:는|은|도|만)", "", rest)
                if not rest or rest[0].isspace() or unicodedata.category(rest[0]).startswith("P"):
                    return {"original": particle, "consonant": consonant, "vowel": vowel,
                            "rieul": vowel if consonant == "으로" else consonant}
    return None


def agree(surface, replacement, forms):
    if not forms or not replacement:
        return surface, replacement
    syllable = ord(unicodedata.normalize("NFC", replacement)[-1]) - 0xAC00
    if not 0 <= syllable < 11172:
        return surface, replacement
    final = syllable % 28
    particle = forms["vowel" if final == 0 else "rieul" if final == 8 else "consonant"]
    if particle == forms["original"]:
        return surface, replacement
    return surface + forms["original"], replacement + particle
