"""Agree an attached Korean particle with the last syllable of an edited term."""

import unicodedata

# Each pair is ordered by the form after a final consonant, then after a vowel.
PAIRS = (("으로", "로"), ("을", "를"), ("이", "가"), ("은", "는"), ("과", "와"))


def particle_forms(lang, tail):
    if lang != "ko":
        return None
    for consonant, vowel in PAIRS:
        for particle in (consonant, vowel):
            if tail.startswith(particle):
                following = tail[len(particle):len(particle) + 1]
                if not following or following.isspace() or unicodedata.category(following).startswith("P"):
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
