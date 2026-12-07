"""Korean to Traditional Chinese phonetic transcription."""
import argparse
from importlib import import_module
import json
from pathlib import Path
import sys

# Preserve the historical module-level Python API without loading dictionaries
# before command-line parsing. --help also works with a missing data directory.
_EXPORTS = {
    **{name: "converter" for name in (
        "convert", "candidates", "COMMON", "READINGS", "HANJA_WORDS", "ONSETS",
        "VOWELS", "FINALS", "JONG", "NASALS", "PREFERRED_ONSETS",
        "load_readings", "load_hanja_words", "render")},
    **{name: "pronunciation" for name in ("MODES", "PRESETS", "resolve_mode")},
    **{name: "renderer" for name in ("FORMATS", "render_result", "render_roman")},
    "load_vocabulary": "overrides",
}
__all__ = [*_EXPORTS, "main"]


def __getattr__(name):
    if name not in _EXPORTS:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    value = getattr(import_module(_EXPORTS[name]), name)
    globals()[name] = value
    return value


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("--format", choices=("zhuyin", "roman"), default="roman")
    parser.add_argument("--mode", choices=("sentence", "word"))
    parser.add_argument("--preset", choices=("general", "lyrics"))
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--vocabulary", action="append", type=Path, default=[],
                        help="Optional custom phrase JSON (repeatable)")
    stops = parser.add_mutually_exclusive_group()
    stops.add_argument("--retain-stops", dest="retain_stops", action="store_true")
    stops.add_argument("--omit-stops", dest="retain_stops", action="store_false")
    parser.set_defaults(retain_stops=None)
    args = parser.parse_args(argv)
    try:
        with args.input.open(encoding="utf-8-sig", newline="") as source:
            text = source.read()
    except UnicodeDecodeError:
        parser.exit(2, f"Input must be UTF-8 (with or without BOM): {args.input}\n")
    except OSError as exc:
        parser.exit(2, f"Cannot read input {args.input}: {exc}\n")
    try:
        from converter import convert
        from pronunciation import resolve_mode
        from renderer import render_result
        from overrides import load_vocabulary
    except (OSError, ValueError, KeyError, ImportError) as exc:
        parser.exit(2, f"Cannot load conversion rules or dictionaries: {exc}\n")
    try:
        vocabulary = load_vocabulary(*args.vocabulary)
    except ValueError as exc:
        parser.exit(2, f"Cannot load vocabulary: {exc}\n")
    try:
        from g2pk import G2p
        engine = G2p()
    except Exception as exc:
        parser.exit(2, f"g2pK initialization failed: {exc}\n")
    try:
        result = convert(text, engine,
                         mode=resolve_mode(args.mode, args.preset, args.input),
                         vocabulary=vocabulary)
        result["displayed"] = render_result(result, args.format, retain_stops=args.retain_stops)
    except (OSError, ValueError, ImportError) as exc:
        parser.exit(2, f"Conversion failed: {exc}\n")
    output = json.dumps(result, ensure_ascii=False, indent=2) + "\n" if args.json else result["displayed"]
    sys.stdout.buffer.write(output.encode("utf-8"))
    if result["issues"] and not args.json:
        print(f"{len(result['issues'])} segment or syllable(s) need review. Re-run with --json for details.", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
