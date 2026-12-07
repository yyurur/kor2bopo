"""Read and validate editable JSON rule data once at module initialization."""
import json
from pathlib import Path
import re

DATA = Path(__file__).resolve().parent / "data"
ONSET_ORDER = "ㄱㄲㄴㄷㄸㄹㅁㅂㅃㅅㅆㅇㅈㅉㅊㅋㅌㅍㅎ"
VOWEL_ORDER = "ㅏㅐㅑㅒㅓㅔㅕㅖㅗㅘㅙㅚㅛㅜㅝㅞㅟㅠㅡㅢㅣ"
BPMF = re.compile(r"[ㄅ-ㄩ]+")


def read_object(path):
    def unique_pairs(pairs):
        value = {}
        for key, item in pairs:
            if key in value:
                raise ValueError(f"{path}: duplicate key {key!r}")
            value[key] = item
        return value
    try:
        value = json.loads(Path(path).read_text(encoding="utf-8-sig"), object_pairs_hook=unique_pairs)
    except (OSError, ValueError) as exc:
        raise ValueError(f"Cannot load {path}: {exc}") from exc
    if not isinstance(value, dict):
        raise ValueError(f"{path}: expected JSON object")
    return value


def require(condition, message):
    if not condition:
        raise ValueError(message)


def reading(value, where, *, allow_empty=False):
    require(isinstance(value, str) and (bool(BPMF.fullmatch(value)) or allow_empty and value == ""),
            f"{where}: expected Zhuyin reading")


def choices(values, where, *, allow_empty=False):
    require(isinstance(values, list) and bool(values), f"{where}: expected nonempty array")
    for value in values:
        reading(value, where, allow_empty=allow_empty)
    require(len(set(values)) == len(values), f"{where}: duplicate candidates")


def load_mappings(path=DATA / "mappings.json"):
    data = read_object(path)
    sections = {"onsets", "vowels", "word_initial_onsets", "i_glide_onsets", "ui_vowels",
                "extra_vowels", "preferred_onset_vowels", "nasal_composition", "nasal_rhymes",
                "palatal_nasal_readings"}
    require(set(data) == sections, "mappings: missing or unknown sections")
    for key in sections:
        require(isinstance(data[key], dict), f"mappings.{key}: expected object")
    for section, order in (("onsets", ONSET_ORDER), ("vowels", VOWEL_ORDER)):
        require(set(data[section]) == set(order), f"{section}: incomplete Hangul inventory")
        for key in order:
            choices(data[section][key], f"{section}.{key}", allow_empty=section == "onsets" and key == "ㅇ")
    for section in ("word_initial_onsets", "i_glide_onsets"):
        for key, values in data[section].items():
            require(key in ONSET_ORDER and len(key) == 1, f"{section}.{key}: invalid onset")
            choices(values, f"{section}.{key}", allow_empty=key == "ㅇ")
    require(set(data["ui_vowels"]) == {"after_consonant", "word_initial", "word_medial"}, "ui_vowels: missing or unknown context")
    for key, values in data["ui_vowels"].items():
        choices(values, f"ui_vowels.{key}")
    for key, values in data["extra_vowels"].items():
        require(len(key) == 2 and key[0] in ONSET_ORDER and key[1] in VOWEL_ORDER, f"extra_vowels.{key}: invalid combination")
        choices(values, f"extra_vowels.{key}")
    for key, value in data["preferred_onset_vowels"].items():
        require(len(key) == 2 and key[0] in ONSET_ORDER and key[1] in VOWEL_ORDER, f"preferred_onset_vowels.{key}: invalid combination")
        require(isinstance(value, dict) and set(value) == {"initial", "medial"}, f"{key}: expected initial and medial readings")
        for position, item in value.items():
            reading(item, f"{key}.{position}")
    require(set(data["nasal_composition"]) == {"ㄣ", "ㄥ"}, "nasal_composition: expected ㄣ and ㄥ")
    for coda, entries in data["nasal_composition"].items():
        require(isinstance(entries, dict), f"nasal_composition.{coda}: expected object")
        for key, value in entries.items():
            reading(key, f"nasal_composition.{coda}")
            reading(value, f"nasal_composition.{coda}.{key}")
    for key, values in data["nasal_rhymes"].items():
        require(len(key) == 2 and key[0] in VOWEL_ORDER and key[1] in "ㄴㅇ", f"nasal_rhymes.{key}: invalid combination")
        choices(values, f"nasal_rhymes.{key}")
    require("ㅟㄴ" in data["nasal_rhymes"], "nasal_rhymes: ㅟㄴ is required for the explicit 윈 exception")
    for key, values in data["palatal_nasal_readings"].items():
        require(len(key) == 3 and key[0] in ONSET_ORDER and key[1] in VOWEL_ORDER and key[2] in "ㄴㅇ", f"palatal_nasal_readings.{key}: invalid combination")
        choices(values, f"palatal_nasal_readings.{key}")
    return data


def load_pronunciation_overrides(path=DATA / "pronunciation_overrides.json"):
    """Validate bounded, length-preserving lexical prefix repairs."""
    data = read_object(path)
    require(set(data) == {"version", "description", "prefix_rules"} and data["version"] == 1,
            "pronunciation_overrides: unsupported schema")
    require(isinstance(data["description"], str), "pronunciation_overrides: invalid description")
    rules = data["prefix_rules"]
    require(isinstance(rules, list), "pronunciation_overrides: expected list")
    seen = set()
    for rule in rules:
        require(isinstance(rule, dict) and set(rule) == {
            "source_prefix", "bad_prefix", "good_prefix", "rule", "source_url"},
            "pronunciation_overrides: invalid rule fields")
        source, bad, good = (rule[k] for k in ("source_prefix", "bad_prefix", "good_prefix"))
        require(all(isinstance(x, str) and re.fullmatch(r"[가-힣]+", x) for x in (source, bad, good)),
                "pronunciation_overrides: expected Hangul prefixes")
        require(1 < len(bad) == len(good) <= len(source) and bad != good,
                "pronunciation_overrides: repair must preserve length")
        require((ord(bad[-1])-0xAC00) % 28 == (ord(good[-1])-0xAC00) % 28 == 0,
                "pronunciation_overrides: last syllable must be open")
        require(source not in seen, "pronunciation_overrides: duplicate source prefix")
        seen.add(source)
        require(isinstance(rule["rule"], str) and bool(rule["rule"].strip()) and
                isinstance(rule["source_url"], str) and rule["source_url"].startswith("https://"),
                "pronunciation_overrides: missing trace or reference")
    return tuple(sorted(rules, key=lambda r: -len(r["source_prefix"])))


def load_roman_fallback(path=DATA / "roman_fallback.json"):
    """Display-only preferences keyed by one post-G2P Hangul syllable."""
    data = read_object(path)
    for sound, value in data.items():
        require(bool(re.fullmatch(r"[가-힣]", sound)),
                f"roman_fallback.{sound}: expected one Hangul syllable")
        require(isinstance(value, str) and bool(re.fullmatch(r"[a-z]+", value)),
                f"roman_fallback.{sound}: expected lowercase Latin letters")
    return data


def load_character_preferences(readings, path=DATA / "character_preferences.json"):
    """Validate same-reading Hanzi preferences against the actual eligible dictionary."""
    data = read_object(path)
    require(set(data) == {"replacements", "syllables"},
            "character_preferences: expected replacements and syllables")
    for section in data:
        require(isinstance(data[section], dict), f"character_preferences.{section}: expected object")

    def validate_char(char, rd, where):
        require(isinstance(char, str) and bool(re.fullmatch(r"[\u4e00-\u9fff]", char)),
                f"{where}: expected single Hanzi")
        require(any(item[0] == char for item in readings.get(rd, ())),
                f"{where}: {char} is not an eligible Hanzi for {rd}")

    for rd, replacements in data["replacements"].items():
        reading(rd, f"character_preferences.replacements.{rd}")
        require(isinstance(replacements, dict), f"character_preferences.{rd}: expected object")
        for source, target in replacements.items():
            validate_char(source, rd, f"character_preferences.{rd}.source")
            validate_char(target, rd, f"character_preferences.{rd}.{source}")
            require(source != target and target not in replacements,
                    f"character_preferences.{rd}.{source}: identity or chained replacement")
    for sound, entry in data["syllables"].items():
        require(bool(re.fullmatch(r"[가-힣]", sound)), f"character_preferences.{sound}: expected Hangul syllable")
        require(isinstance(entry, dict) and set(entry) == {"reading", "character"},
                f"character_preferences.{sound}: expected reading and character")
        rd = entry["reading"]
        reading(rd, f"character_preferences.{sound}.reading")
        validate_char(entry["character"], rd, f"character_preferences.{sound}")
    return data
