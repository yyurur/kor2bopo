"""Shared character lookup, ranking and Hanja selection.

The caller supplies the dictionary data directory.
No pronunciation or project-specific overrides are applied here.
"""
import csv
from math import log2
from pathlib import Path
import re

HANGUL_WORD = re.compile(r"[가-힣]+")

def load_readings(directory):
    """Rank single-character readings by corpus counts and reading preference."""
    directory = Path(directory)
    frequencies = {}
    for line in (directory / "phrase.occ").read_text(encoding="utf-8").splitlines():
        fields = line.split()
        if len(fields) == 2 and len(fields[0]) == 1 and fields[1].isdigit():
            frequencies[fields[0]] = int(fields[1])

    preferences = {}
    for level, factor in ((1, 1.0), (2, 0.5), (3, 0.25)):
        for line in (directory / f"heterophony{level}.list").read_text(encoding="utf-8").splitlines():
            fields = line.split()
            if len(fields) >= 2 and not line.startswith("#"):
                preferences.setdefault(fields[0], {})[fields[1]] = factor

    ranked = {}
    tones = str.maketrans("", "", "ˊˇˋ˙")
    for order, line in enumerate((directory / "BPMFBase.txt").read_text(encoding="utf-8").splitlines()):
        fields = line.split()
        if len(fields) < 2:
            continue
        character, reading = fields[:2]
        if len(character) != 1 or not ("\u4e00" <= character <= "\u9fff"):
            continue
        # Use the raw corpus count for eligibility, before adjusting polyphonic scores.
        if frequencies.get(character, 0) <= 5:
            continue
        factor = preferences.get(character, {}).get(reading, 0.01) if character in preferences else 1.0
        score = frequencies.get(character, 0) * factor
        key = reading.translate(tones)
        ranked.setdefault(key, []).append((character, reading, score, order))

    pronunciations = {}
    for key, entries in ranked.items():
        for character, _, _, _ in entries:
            pronunciations.setdefault(character, set()).add(key)

    tone_bonus = {"": 2.0, "ˊ": 1.0, "ˋ": 0.5, "ˇ": 0.0, "˙": -0.5}
    for entries in ranked.values():
        for index, (character, reading, frequency, order) in enumerate(entries):
            tone = next((mark for mark in "ˊˋˇ˙" if mark in reading), "")
            score = (
                log2(1 + min(frequency, 5000))
                + tone_bonus[tone]
                - 0.5 * (len(pronunciations[character]) - 1)
            )
            entries[index] = (character, reading, score, order)
        entries.sort(key=lambda entry: (-entry[2], entry[3]))
    return ranked


def load_hanja_words(directory):
    words = {}
    path = Path(directory) / "hanja-words.csv"
    with path.open(encoding="utf-8-sig", newline="") as source:
        for row in csv.DictReader(source):
            word, hanja = row["word"], row["hanja"]
            if HANGUL_WORD.fullmatch(word) and len(word) == len(hanja) and all(
                "\u4e00" <= character <= "\u9fff" for character in hanja
            ):
                words.setdefault(word, set()).add(hanja)
    return words


def render(options, common):
    reading, tail = next((option for option in options if option[0] in common), options[0])
    return common.get(reading, reading) + tail


def align_hanja(original, g2p, hanja_words, issues, segment_offset):
    """Map unambiguous Hanja words to source offsets, preserving error metadata."""
    hanja_by_offset = {}
    cursor = 0
    try:
        tokens = g2p.mecab.pos(original)
    except Exception as exc:
        issues.append({"offset": segment_offset, "reason": "hanja_analysis_error", "detail": str(exc)})
        tokens = []
    for surface, _ in tokens:
        position = original.find(surface, cursor)
        if position < 0 or original[cursor:position].strip():
            break
        cursor = position + len(surface)
        spellings = hanja_words.get(surface, set())
        if len(spellings) == 1:
            hanja = next(iter(spellings))
            for offset, character in enumerate(hanja):
                hanja_by_offset[position + offset] = (surface, character)
    return hanja_by_offset


def select_character(choices, common, raw, hanja_at_offset, readings):
    """Select the first available reading, then apply the legacy Hanja bonus."""
    label = render(choices, common) if choices else raw
    selected = next((choice for choice in choices if common.get(choice[0], choice[0]) + choice[1] == label), None)
    hanja_match = None
    if hanja_at_offset is not None and selected:
        word, character = hanja_at_offset
        reading, tail = selected
        entries = readings.get(reading, [])
        matches = [entry for entry in entries if entry[0] == character]
        if matches and matches[0][2] + 4.0 >= entries[0][2]:
            label = character + tail
            hanja_match = {"word": word, "character": character, "bonus": 4.0}
    return label, selected, hanja_match


def character_candidates(selected, readings, *, enabled=True):
    """Return the same top-ten ranked character metadata as legacy converters."""
    return [
        {"character": character, "reading": reading, "score": score}
        for character, reading, score, _ in readings.get(selected[0], [])[:10]
    ] if selected and enabled else []
