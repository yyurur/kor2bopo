"""Load user-editable syllable and phrase overrides, keeping matching logic in Python."""
from dataclasses import dataclass
from pathlib import Path
import re

from rule_data import DATA, read_object, require, reading

HANGUL = re.compile(r"[가-힣]")
HANZI = re.compile(r"[\u4e00-\u9fff]")
TAILS = {"", "k", "t", "p", "L", "m", "n", "ng"}


def load_overrides(path=DATA / "overrides.json"):
    data = read_object(path)
    require(set(data) == {"syllables"}, "overrides: missing or unknown sections")
    for section in data:
        require(isinstance(data[section], dict), f"overrides.{section}: expected object")
        for key, entry in data[section].items():
            require(bool(HANGUL.fullmatch(key)), f"overrides.{key}: expected one Hangul syllable")
            require(isinstance(entry, dict), f"overrides.{key}: expected object")
            allowed = {"reading", "tail", "character", "inherit_coda"}
            require(set(entry) <= allowed and "reading" in entry, f"overrides.{key}: invalid fields")
            reading(entry["reading"], f"overrides.{key}.reading")
            require(isinstance(entry.get("tail", ""), str) and entry.get("tail", "") in TAILS, f"overrides.{key}: invalid tail")
            if "character" in entry:
                require(isinstance(entry["character"], str) and bool(HANZI.fullmatch(entry["character"])), f"overrides.{key}: expected one Hanzi")
            if "inherit_coda" in entry:
                require(isinstance(entry["inherit_coda"], bool), f"overrides.{key}: inherit_coda must be boolean")
                if entry["inherit_coda"]:
                    require((ord(key) - 0xAC00) % 28 == 0 and not entry.get("tail")
                            and ("character" in entry or entry["reading"] in ("ㄅ", "ㄆ")),
                            f"overrides.{key}: inheritance requires an open syllable and character or direct ㄅ/ㄆ reading")
    return data


OVERRIDES = load_overrides()
PREFERRED_SYLLABLES = {key: (entry["reading"], entry.get("tail", "")) for key, entry in OVERRIDES["syllables"].items()}
PREFERRED_SYLLABLE_CHARACTERS = {key: entry["character"] for key, entry in OVERRIDES["syllables"].items() if "character" in entry}


# The seven post-G2P representative codas, using explicit Latin tails.
DIRECT_CODA_TAILS = {1: "k", 4: "n", 7: "t", 8: "L", 16: "m", 17: "p", 21: "ng"}
INHERITED_DIRECT_READINGS = {
    chr(ord(base) + coda): (entry["reading"], tail)
    for base, entry in OVERRIDES["syllables"].items()
    if entry.get("inherit_coda") and "character" not in entry
    for coda, tail in DIRECT_CODA_TAILS.items()
    if chr(ord(base) + coda) not in PREFERRED_SYLLABLES
}


def inherited_character(sound, selected):
    """Inherit a special phonetic mapping's character only on its own reading."""
    if not sound or not selected:
        return None
    base = chr(ord(sound) - (ord(sound) - 0xAC00) % 28)
    entry = OVERRIDES["syllables"].get(base, {})
    if entry.get("inherit_coda") and "character" in entry and selected[0] == entry["reading"]:
        return entry["character"]
    return None


@dataclass(frozen=True)
class Vocabulary:
    phrases: dict
    no_preference: frozenset


def load_vocabulary(*paths):
    """Load general vocabulary, then explicitly requested JSON overlays in order."""
    phrases, no_preference = {}, set()
    for path in (DATA / "vocabulary/default.json", *paths):
        for key, value in read_object(path).items():
            require(bool(re.fullmatch(r"[가-힣]+(?:[ \t]+[가-힣]+)*", key)), f"{path}: invalid phrase {key!r}")
            if isinstance(value, str):
                output, preferred = value, True
            else:
                require(isinstance(value, dict) and set(value) <= {"output", "preferred_character"} and "output" in value, f"{path}: invalid entry {key!r}")
                output, preferred = value["output"], value.get("preferred_character", True)
            require(isinstance(output, str) and bool(output.strip()) and "\n" not in output and "\r" not in output, f"{path}: invalid output for {key!r}")
            require(isinstance(preferred, bool), f"{path}: preferred_character must be boolean")
            if any(ch.isspace() for ch in key):
                require(len(key) == len(output) and all(a.isspace() == b.isspace() for a, b in zip(key, output)), f"{path}: multiword phrase must preserve whitespace positions")
            phrases[key] = output
            if preferred:
                no_preference.discard(key)
            else:
                no_preference.add(key)
    return Vocabulary(phrases, frozenset(no_preference))


DEFAULT_VOCABULARY = load_vocabulary()


def split_fixed_phrase(value, syllables):
    """Split a fixed-phrase value across its syllables, as evenly as possible.

    One character per syllable when lengths match; a longer value is spread
    across them (e.g. "尖叫聲～" over 함성 becomes "尖叫" + "聲～").
    """
    base, extra = divmod(len(value), syllables)
    chunks, index = [], 0
    for position in range(syllables):
        size = base + (1 if position < extra else 0)
        chunks.append(value[index:index + size])
        index += size
    return chunks

