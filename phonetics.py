"""Canonical post-G2P phonetic candidates. No dictionary or rendering."""
import re

HANGUL = re.compile(r"[가-힣]")

from rule_data import ONSET_ORDER, VOWEL_ORDER, load_mappings

MAPPINGS = load_mappings()
# Canonical Hangul decomposition order must not depend on JSON key ordering.
ONSETS = {key: " ".join(MAPPINGS["onsets"][key]) for key in ONSET_ORDER}
VOWELS = {key: " ".join(MAPPINGS["vowels"][key]) for key in VOWEL_ORDER}
# Internal coda markers are a protocol used by the renderer, not tunable data.
FINALS = dict(zip("ㄱㄴㄷㄹㅁㅂㅇ", "k ㄣ t L m p ㄥ".split(), strict=True))
JONG = " ㄱㄲㄳㄴㄵㄶㄷㄹㄺㄻㄼㄽㄾㄿㅀㅁㅂㅄㅅㅆㅇㅈㅊㅋㅌㅍㅎ"
NASALS = MAPPINGS["nasal_composition"]
PREFERRED_ONSETS = {tuple(key): (value["initial"], value["medial"])
                    for key, value in MAPPINGS["preferred_onset_vowels"].items()}


def primary_candidates(syllable, initial_jak=False, word_initial=False):
    if len(syllable) != 1 or not HANGUL.fullmatch(syllable):
        raise ValueError("Expected one composed Hangul syllable")
    onset, rest = divmod(ord(syllable) - 0xAC00, 21 * 28)
    vowel, end = divmod(rest, 28)
    onset_key = list(ONSETS)[onset]
    vowel_key = list(VOWELS)[vowel]
    initials = ONSETS[onset_key].split() or [""]
    vowels = VOWELS[vowel_key].split()
    # Extend the approved 너 reading to the same onset/vowel with codas.
    # Existing complete nasal readings keep priority.
    vowels.extend(MAPPINGS["extra_vowels"].get(onset_key + vowel_key, []))
    if vowel_key == "ㅢ":
        # ㅢ: word-initial (no onset) keeps ㄜㄧ; in-word uses ㄟ/ㄝ;
        # after a consonant it is just ㄧ.
        if onset_key != "ㅇ":
            vowels = MAPPINGS["ui_vowels"]["after_consonant"]
        elif word_initial:
            vowels = MAPPINGS["ui_vowels"]["word_initial"]
        else:
            vowels = MAPPINGS["ui_vowels"]["word_medial"]
    if word_initial:
        initials = MAPPINGS["word_initial_onsets"].get(onset_key, initials)
    if vowels[0].startswith("ㄧ"):
        initials = MAPPINGS["i_glide_onsets"].get(onset_key, initials)
    if initial_jak:
        initials = ["ㄑ", *initials]
    ending = JONG[end]
    if ending != " " and ending not in FINALS:
        return []
    tail = FINALS.get(ending, "")
    # For ㅟㄴ, romanize 윈 directly and use ㄩㄣ after a consonant.
    if vowel_key == "ㅟ" and ending == "ㄴ":
        if onset_key == "ㅇ":
            return [("win", "")]
        results = [(initial + rhyme, "") for rhyme in MAPPINGS["nasal_rhymes"]["ㅟㄴ"] for initial in initials]
        return list(dict.fromkeys(results))
    preferred = PREFERRED_ONSETS.get((onset_key, vowel_key))
    # Match ㅈ/ㅉ/ㅊ with both -ㅓㅇ and -ㅗㅇ using the same palatal rhyme.
    special = MAPPINGS["palatal_nasal_readings"].get(onset_key + vowel_key + ending)
    if special:
        return [(reading, "") for reading in special]
    # For complete nasal rhymes, try the preferred rhyme
    # across onset alternatives before trying the next rhyme.
    nasal_rhymes = MAPPINGS["nasal_rhymes"].get(vowel_key + ending)
    if ending == "ㅇ" and nasal_rhymes:
        if preferred:
            order = (preferred[0 if word_initial else 1],
                     preferred[1 if word_initial else 0])
            nasal_initials = [reading[0] for reading in order]
        else:
            nasal_initials = [initial for initial in initials
                              if vowel_key in ("ㅕ", "ㅛ") or initial not in ("ㄐ", "ㄑ", "ㄒ")]
        results = [(initial + rhyme, "") for rhyme in nasal_rhymes
                   for initial in nasal_initials]
        return list(dict.fromkeys(results))
    if preferred:
        if nasal_rhymes and tail == "ㄣ":
            # -ㅓㄴ / -ㅗㄴ rhyme as ㄨㄥ (e.g. 던 -> ㄉㄨㄥ, 천 -> ㄑㄨㄥ).
            # Keep the preferred onset's initial (word-initial first).
            order = [preferred[0 if word_initial else 1], preferred[1 if word_initial else 0]]
            return [(reading[0] + rhyme, "") for rhyme in nasal_rhymes for reading in dict.fromkeys(order)]
        readings = [preferred[0 if word_initial else 1], preferred[1 if word_initial else 0]]
        results = []
        for reading in dict.fromkeys(readings):
            if tail in NASALS:
                first, rhyme = reading[0], reading[1:]
                if rhyme in NASALS[tail]:
                    rhyme = NASALS[tail][rhyme]
                    results.append((first + rhyme, ""))
                elif tail == "ㄣ" and rhyme:
                    # No nasal character for this rhyme: keep the base
                    # reading and mark the ㄴ as a Latin tail (e.g. 천 -> 求n).
                    results.append((reading, "n"))
                else:
                    rhyme = rhyme + tail
                    results.append((first + rhyme, ""))
            else:
                results.append((reading, tail))
        return results
    results = []
    if nasal_rhymes and tail == "ㄣ":
        # -ㅓㄴ / -ㅗㄴ rhyme as ㄨㄥ (e.g. 던 -> ㄉㄨㄥ, 돈 -> ㄉㄨㄥ).
        return [(initial + rhyme, "") for rhyme in nasal_rhymes for initial in initials]
    for initial in initials:
        for rhyme in vowels:
            if initial in ("ㄐ", "ㄑ", "ㄒ") and not rhyme.startswith(("ㄧ", "ㄩ")):
                if initial_jak and initial == "ㄑ":
                    rhyme = "ㄧ" + rhyme
                else:
                    continue
            if initial in ("ㄙ", "ㄗ", "ㄘ") and vowel_key == "ㅡ":
                rhyme = ""
            if tail in NASALS:
                # Preserve an extended Zhuyin rhyme when Mandarin has no compact form.
                if rhyme in NASALS[tail]:
                    rhyme = NASALS[tail][rhyme]
                    reading = initial + rhyme
                    results.append((reading, ""))
                elif tail == "ㄣ" and rhyme:
                    # No nasal character for this rhyme: keep the base
                    # reading and mark the ㄴ as a Latin tail (e.g. 천 -> 求n).
                    results.append((initial + rhyme, "n"))
                else:
                    rhyme = rhyme + tail
                    reading = initial + rhyme
                    results.append((reading, ""))
            else:
                results.append((initial + rhyme, tail))
    return list(dict.fromkeys(results))


def candidates(syllable, initial_jak=False, word_initial=False):
    """Preserve existing candidates; append nasal coda fallbacks only."""
    primary = primary_candidates(syllable, initial_jak, word_initial)
    if syllable == "윈":
        return primary
    end = (ord(syllable) - 0xAC00) % 28
    ending = JONG[end]
    if ending not in ("ㄴ", "ㅇ"):
        return primary
    # Use the same onset/vowel mapping for the actual open syllable.
    # Do not inherit manually fixed characters from another syllable.
    base = chr(ord(syllable) - end)
    residual = {"ㄴ": "n", "ㅇ": "ng"}[ending]
    fallback = [(reading, residual) for reading, tail in
                primary_candidates(base, initial_jak, word_initial)
                if reading and not tail]
    return list(dict.fromkeys(primary + fallback))
