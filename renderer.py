"""Two display formats from one structured conversion result."""

from rule_data import load_roman_fallback

ROMAN_FALLBACK = load_roman_fallback()

# Zhuyin outputs to keep as-is in the roman format, not romanized.
DIRECT_ZHUYIN = {onset + tail for onset in ("ㄅ", "ㄆ")
                 for tail in ("", "k", "n", "t", "L", "m", "p", "ng")}


def render_roman(result, *, retain_stops=False):
    """Render Chinese and romanized syllables while preserving source text.

    Outputs in DIRECT_ZHUYIN keep the bare Zhuyin onset and optional
    coda (e.g. 쁘 -> ㄅ, 블 -> ㄅL), not romanized.
    """
    from koroman import romanize

    source = result["original"]
    pieces = []
    cursor = 0
    for entry in result["alignment"]:
        offset = entry["offset"]
        if offset < cursor or source[offset] != entry["original"]:
            raise ValueError("Invalid source alignment")
        pieces.append(source[cursor:offset])
        output = entry["output"]
        if entry.get("rule") == "fixed_phrase" or output in DIRECT_ZHUYIN:
            pass
        elif any("ㄅ" <= char <= "ㄩ" for char in output):
            if not entry["spoken"]:
                raise ValueError(f"Missing pronunciation at offset {offset}")
            # Apply user-readable spellings only to ordinary phonetic fallbacks.
            # Existing Hanzi, explicit phrase choices and direct Zhuyin retain precedence.
            preferred = ROMAN_FALLBACK.get(entry["spoken"])
            output = preferred if preferred is not None else romanize(
                entry["spoken"], use_pronunciation_rules=True,
                use_custom_dictionary=False)
        elif not retain_stops and len(output) == 2 and "\u4e00" <= output[0] <= "\u9fff" and output[1] in "ktp":
            output = output[0]
        pieces.append(output)
        cursor = offset + 1
    pieces.append(source[cursor:])
    return "".join(pieces)


FORMATS = ("zhuyin", "roman")


def render_result(result, format="roman", *, retain_stops=None):
    """Render the same analysis with either phonetic fallback notation."""
    if format not in FORMATS:
        raise ValueError(f"Unknown output format: {format}")
    if format == "roman":
        return render_roman(result, retain_stops=bool(retain_stops))
    if retain_stops is not False:
        return result["converted"]
    pieces = []
    cursor = 0
    for entry in result["alignment"]:
        offset = entry["offset"]
        pieces.append(result["original"][cursor:offset])
        output = entry["output"]
        if entry.get("rule") != "fixed_phrase" and len(output) == 2 and "\u4e00" <= output[0] <= "\u9fff" and output[1] in "ktp":
            output = output[0]
        pieces.append(output)
        cursor = offset + 1
    pieces.append(result["original"][cursor:])
    return "".join(pieces)


CODA_MARKERS = ("ng", "n", "m", "L", "k", "t", "p")

def display_segments(result, format):
    """Return literal text and [base, marker] pairs for optional codas."""
    source = result["original"]
    pieces = []
    cursor = 0
    for entry in result["alignment"]:
        offset = entry["offset"]
        if offset < cursor or source[offset] != entry["original"]:
            raise ValueError("Invalid source alignment")
        if offset > cursor:
            pieces.append(source[cursor:offset])
        item = dict(entry, offset=0)
        one = {"original": entry["original"], "converted": entry["output"], "alignment": [item]}
        rendered = render_result(one, format, retain_stops=True)
        marker = next((m for m in CODA_MARKERS if rendered.endswith(m)), None)
        if marker and entry.get("rule") != "fixed_phrase":
            base = rendered[:-len(marker)]
            if base and all("\u4e00" <= c <= "\u9fff" or "ㄅ" <= c <= "ㄩ" for c in base):
                rendered = [base, marker]
        pieces.append(rendered)
        cursor = offset + 1
    if cursor < len(source):
        pieces.append(source[cursor:])
    return pieces


def join_display_segments(pieces, visible_codas):
    visible = set(visible_codas)
    return "".join(
        piece if isinstance(piece, str) else piece[0] + (piece[1] if piece[1] in visible else "")
        for piece in pieces
    )


def render_with_codas(result, format="roman", visible_codas=None):
    """Filter separately appended markers, preserving source and roman syllables."""
    if visible_codas is None:
        return render_result(result, format)
    if format not in FORMATS or not isinstance(visible_codas, (list, tuple, set)):
        raise ValueError("Invalid coda selection")
    if not set(visible_codas).issubset(CODA_MARKERS):
        raise ValueError("Invalid coda selection")
    return join_display_segments(display_segments(result, format), visible_codas)
