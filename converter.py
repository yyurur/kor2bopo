"""Canonical conversion pipeline: one analysis, two output formats."""
import re
import unicodedata
from pathlib import Path

from pronunciation import HANGUL, RUNS, analyze, resolve_mode, genitive_ui_offsets
from phonetics import ONSETS, VOWELS, FINALS, JONG, NASALS, PREFERRED_ONSETS, candidates
from characters import (
    HANGUL_WORD, load_readings as _load_readings, load_hanja_words as _load_hanja_words,
    align_hanja, select_character, character_candidates, render,
)
from rule_data import load_character_preferences, require
from overrides import (
    PREFERRED_SYLLABLES, PREFERRED_SYLLABLE_CHARACTERS,
    DEFAULT_VOCABULARY, inherited_character, split_fixed_phrase,
    INHERITED_DIRECT_READINGS,
)

def load_readings():
    return _load_readings(Path(__file__).parent / "data")


def load_hanja_words():
    return _load_hanja_words(Path(__file__).parent / "data")


HANJA_WORDS = load_hanja_words()

READINGS = load_readings()
COMMON = {reading: entries[0][0] for reading, entries in READINGS.items()}
CHARACTER_PREFERENCES = load_character_preferences(READINGS)


def validate_character_preference_scope(preferences):
    """Reject scoped choices that cannot be selected or are shadowed by an override.

    Validate against the actual default dictionary and phonetic rules. Both
    word positions and the initial-jak branch are included conservatively.
    Explicit phonetic overrides may intentionally approximate a Mandarin
    reading, so do not impose the dictionary check on those legacy entries.
    """
    for sound, entry in preferences["syllables"].items():
        target = (entry["reading"], "")
        where = f"character_preferences.syllables.{sound}"
        require(sound not in PREFERRED_SYLLABLE_CHARACTERS
                and inherited_character(sound, target) is None,
                f"{where}: shadowed by overrides.json character")
        reachable = False
        for initial in (False, True):
            for jak in (False, True):
                options = candidates(sound, word_initial=initial, initial_jak=jak)
                if sound in INHERITED_DIRECT_READINGS and not any(rd in COMMON for rd, _ in options):
                    options = [INHERITED_DIRECT_READINGS[sound]]
                if sound in PREFERRED_SYLLABLES:
                    choice = PREFERRED_SYLLABLES[sound]
                    options = [choice] + [x for x in options if x != choice]
                _, selected, _ = select_character(options, COMMON, sound, None, READINGS)
                if selected == target:
                    reachable = True
        require(reachable, f"{where}: reading {target[0]} is not selectable in current mappings/overrides")


validate_character_preference_scope(CHARACTER_PREFERENCES)


def preferred_hanzi(sound, selected, label, preferences=None, *, allow_scoped=True):
    """Choose a scoped syllable preference, then replace its selected Hanzi.

    Does not change the chosen reading, candidates, or coda; never touches
    opaque text or phrase overrides. The latter are applied later.
    """
    if selected is None:
        return None
    if preferences is None:
        preferences = CHARACTER_PREFERENCES
    rd, tail = selected
    scoped = preferences["syllables"].get(sound) if allow_scoped else None
    if scoped and selected == (scoped["reading"], ""):
        ch = scoped["character"]
        return replacement_hanzi(selected, ch, preferences) or ch
    return replacement_hanzi(selected, label, preferences)


def replacement_hanzi(selected, label, preferences=None):
    """Replace only the actual selected character, preserving its reading and tail."""
    if selected is None:
        return None
    if preferences is None:
        preferences = CHARACTER_PREFERENCES
    rd, tail = selected
    if len(label) == 1 + len(tail) and label[1:] == tail:
        return preferences["replacements"].get(rd, {}).get(label[0])
    return None

# Bracketed cues and tags are opaque. Spaces within Korean phrases remain available to G2P.
SEGMENTS = re.compile(r"\[[^\]\r\n]*\]|\{[^}\r\n]*\}|<[^>\r\n]*>|[가-힣]+(?:[ \t]+[가-힣]+)*")
def mapping_sounds(original, run, corrected, genitive_offsets):
    """Use the allowed genitive 의 -> 에 reading without undoing liaison.

    Preserve G2P onset/coda and all preceding syllables. The change is
    restricted to POS-confirmed original 의 and the expected vowel variants
    ㅢ, ㅣ, ㅔ. Keep the raw/corrected pronunciation trace intact.
    """
    sounds = {pos: corrected.get(pos) for pos in range(run.start(), run.end())}
    for pos in range(run.start() + 1, run.end()):
        sound = sounds[pos]
        if sound is None or original[pos] != "의" or pos not in genitive_offsets:
            continue
        onset, rest = divmod(ord(sound) - 0xAC00, 588)
        vowel, end = divmod(rest, 28)
        if vowel in (5, 19, 20):  # ㅔ, ㅢ, ㅣ
            sounds[pos] = chr(0xAC00 + onset * 588 + 5 * 28 + end)
    return sounds


def convert(text, g2p, common=None, *, mode=None, preset=None, vocabulary=None):
    """Return original text, converted text, character offsets, and review flags."""
    mode = resolve_mode(mode, preset)
    vocabulary = DEFAULT_VOCABULARY if vocabulary is None else vocabulary
    fixed_phrases = vocabulary.phrases
    no_preference = vocabulary.no_preference
    common = COMMON if common is None else common
    alignment, issues = [], []
    indices = {m.start(): i for i, m in enumerate(HANGUL.finditer(text))}

    def replace(match):
        original = match[0]
        if not HANGUL.match(original):
            return original
        pronunciation = analyze(original, g2p, mode)
        issues.extend(dict(issue, offset=match.start() + issue["offset"])
                      for issue in pronunciation.issues)
        output = list(original)
        hanja_by_offset = {}
        if pronunciation.corrected and common is COMMON and hasattr(g2p, "mecab"):
            hanja_by_offset = align_hanja(
                original, g2p, HANJA_WORDS, issues, match.start(),
            )

        genitive_offsets = genitive_ui_offsets(original, g2p)
        for run in RUNS.finditer(original):
            sounds = mapping_sounds(original, run, pronunciation.corrected, genitive_offsets)
            for pos in range(run.start(), run.end()):
                raw = original[pos]
                sound = sounds[pos]
                choices = candidates(
                    sound,
                    initial_jak=pos == run.start() and raw == "작",
                    # Lexical ㅢ retained by G2P uses the full vowel, not the
                    # medial genitive approximation. Only this vowel reuses
                    # the initial candidate branch; actual word position is unchanged.
                    word_initial=(pos == run.start() or
                                  (pos not in genitive_offsets and sound is not None and
                                   (ord(sound) - 0xAC00) // 588 == 11 and
                                   ((ord(sound) - 0xAC00) % 588) // 28 == 19)),
                ) if sound else []
                if sound in INHERITED_DIRECT_READINGS and not any(
                        reading in common for reading, _ in choices):
                    # Preserve all existing Hanzi and Hanzi+tail selections.
                    # Use bare Zhuyin + coda only instead of a pure phonetic fallback.
                    choices = [INHERITED_DIRECT_READINGS[sound]]
                if sound in PREFERRED_SYLLABLES:
                    preferred = PREFERRED_SYLLABLES[sound]
                    choices = [preferred] + [
                        choice for choice in choices if choice != preferred
                    ]
                label, selected, hanja_match = select_character(
                    choices, common, raw, hanja_by_offset.get(pos), READINGS,
                )
                preferred_character = None
                if common is COMMON:
                    # Determine the existing explicit or ordinary Hanzi first.
                    # Apply same-reading replacements to that final choice,
                    # including a Hanzi tied to an exceptional phonetic mapping.
                    if sound in PREFERRED_SYLLABLE_CHARACTERS:
                        preferred_character = PREFERRED_SYLLABLE_CHARACTERS[sound]
                        selected = PREFERRED_SYLLABLES[sound]
                    else:
                        preferred_character = inherited_character(sound, selected)
                    if preferred_character is not None:
                        label = preferred_character + selected[1]
                    # Scoped preferences cannot override a phonetic mapping's
                    # explicit character. Apply same-reading replacements once.
                    preference = preferred_hanzi(
                        sound, selected, label,
                        allow_scoped=preferred_character is None,
                    )
                    if preference is not None:
                        preferred_character = preference
                        label = preference + selected[1]
                    if preferred_character is not None:
                        hanja_match = None
                if sound is not None and not choices:
                    issues.append({"offset": match.start() + pos, "reason": "unmapped_syllable"})
                output[pos] = label
                absolute = match.start() + pos
                alignment.append({
                    "index": indices[absolute], "offset": absolute, "original": raw,
                    "g2p_raw": pronunciation.raw.get(pos),
                    "pronunciation": pronunciation.corrected.get(pos),
                    "mapping_input": sound,
                    "spoken": sound, "output": label, "candidates": [x + y for x, y in choices],
                    "selected_reading": "".join(selected) if selected else None,
                    "hanja_match": hanja_match,
                    "preferred_character": preferred_character,
                    "pronunciation_correction": pronunciation.corrections.get(pos),
                    "character_candidates": character_candidates(
                        selected, READINGS, enabled=common is COMMON,
                    ),
                })
            if all(pos in pronunciation.corrected for pos in range(run.start(), run.end())):
                for phrase, labels in fixed_phrases.items():
                    for occurrence in re.finditer(re.escape(phrase), run[0]):
                        pos = run.start() + occurrence.start()
                        chunks = split_fixed_phrase(labels, len(phrase))
                        for offset, chunk in enumerate(chunks):
                            output[pos + offset] = chunk
                        alignment_index = len(alignment) - len(run[0]) + occurrence.start()
                        for item, chunk in zip(
                            alignment[alignment_index:alignment_index + len(phrase)], chunks
                        ):
                            item.update(output=chunk, rule="fixed_phrase", selected_reading=None,
                                        character_candidates=[], hanja_match=None,
                                        preferred_character=None if phrase in no_preference else chunk)
        if pronunciation.corrected:
            # Apply phrases spanning multiple words after converting each Hangul run.
            by_offset = {item["offset"]: item for item in alignment}
            for phrase, labels in fixed_phrases.items():
                if " " not in phrase and "\t" not in phrase:
                    continue
                if len(phrase) != len(labels):
                    continue
                for occurrence in re.finditer(re.escape(phrase), original):
                    start = occurrence.start()
                    if not all(pos in pronunciation.corrected for pos in range(start, start + len(phrase)) if HANGUL.fullmatch(original[pos])):
                        continue
                    for offset in range(len(phrase)):
                        pos = start + offset
                        if not HANGUL.fullmatch(original[pos]):
                            continue
                        chunk = labels[offset]
                        output[pos] = chunk
                        item = by_offset.get(match.start() + pos)
                        if item is not None:
                            item.update(output=chunk, rule="fixed_phrase", selected_reading=None,
                                        character_candidates=[], hanja_match=None,
                                        preferred_character=None if phrase in no_preference else chunk)
        return "".join(output)

    normalized = unicodedata.normalize("NFC", text)
    if normalized != text:
        issues.append({"offset": 0, "reason": "non_nfc_input"})
        return {"original": text, "converted": text, "alignment": [], "issues": issues}
    converted = SEGMENTS.sub(replace, text)
    return {"original": text, "converted": converted, "alignment": alignment, "issues": issues}


