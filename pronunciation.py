"""Pronunciation analysis only: no Chinese mapping or display rules."""
from dataclasses import dataclass
from pathlib import Path
import re

from rule_data import load_pronunciation_overrides

OPTIONS = {"descriptive": True, "group_vowels": False, "to_syl": True}
HANGUL = re.compile(r"[가-힣]")
RUNS = re.compile(r"[가-힣]+")
MODES = ("sentence", "word")
PRESETS = ("general", "lyrics")
PRONUNCIATION_OVERRIDES = load_pronunciation_overrides()

# Narrow, verified corrections for g2pK 0.9.4 outputs of 끝 (not all ㅌ codas).
# Preserve existing trace names for the already approved 에/엔 cases.
KKEUT_LINKS = {
    "에": ("세", "테", "끝_에_연음"),
    "엔": ("센", "텐", "끝_에_연음"),
    "을": ("슬", "틀", "끝_ㅌ_연음"),
    "은": ("슨", "튼", "끝_ㅌ_연음"),
    "으": ("스", "트", "끝_ㅌ_연음"),
    "이": ("시", "치", "끝_ㅌ_구개음화"),
    "인": ("신", "친", "끝_ㅌ_구개음화"),
    "임": ("심", "침", "끝_ㅌ_구개음화"),
    # 입 can be nasalized before 니; only the observed raw pattern is handled below.
}



# Article 16 names are full lexical names, not arbitrary ㅡ + coda.
ARTICLE16_NAMES = frozenset(("디귿", "지읒", "치읓", "키읔", "티읕", "피읖", "히읗"))
# Final-jamo index -> (incorrect onset from g2pK rule 16, restored onset).
ARTICLE16_FALSE_LINKS = {7: (9, 3), 22: (9, 12), 23: (9, 14),
                         24: (0, 15), 25: (9, 16), 26: (7, 17)}
# ㅎ deletion has separate conditions; do not guess an untested false link.
def _parts(ch):
    n = ord(ch) - 0xAC00
    return n // 588, (n % 588) // 28, n % 28


def _pos_spans(source, g2p):
    """Conservative exact alignment of MeCab token surfaces."""
    try:
        tokens = list(g2p.mecab.pos(source))
    except Exception:
        return []
    spans, cursor = [], 0
    for surface, tag in tokens:
        at = source.find(surface, cursor)
        if not surface or at < 0 or source[cursor:at].strip():
            return []
        cursor = at + len(surface)
        spans.append((at, cursor, tag))
    return spans if not source[cursor:].strip() else []


def _article16_candidates(source, raw):
    for i in range(len(source)-1):
        a, b, x, y = source[i], source[i+1], raw[i], raw[i+1]
        if not all(HANGUL.fullmatch(ch) for ch in (a,b,x,y)):
            continue
        onset, vowel, final = _parts(a)
        rule = ARTICLE16_FALSE_LINKS.get(final)
        if vowel != 18 or rule is None or _parts(b)[0] != 11:
            continue
        if source[max(0,i-1):i+1] in ARTICLE16_NAMES:
            continue
        # No space, no coda lost beyond this pair, and precise wrong onset.
        if _parts(x) != (onset,vowel,0) or _parts(y)[0] != rule[0]:
            continue
        yield i, rule[1]


def apply_article16_scope(source, raw, corrected, corrections, start, g2p):
    """Repair misapplied letter-name rule using source coda and morphology.

    Genuine letter names, unknown lexical boundaries, cross-word liaison,
    and prior lexical repairs are left alone. Preserve raw vowel/final coda
    and apply palatalization only when original ending begins with ㅣ/ㅕ.
    """
    candidates = list(_article16_candidates(source,raw))
    if not candidates:
        return
    spans = _pos_spans(source,g2p)
    starts = {a:tag.split("+")[0] for a,b,tag in spans}
    genitives = genitive_ui_offsets(source,g2p) if "의" in source else set()
    for i, onset in candidates:
        if corrected[i:i+2] != list(raw[i:i+2]):
            continue
        suffix = source[i+1:]
        tag = starts.get(i+1,"")
        grammatical = tag.startswith(("J","E")) or tag == "VCP" or i+1 in genitives
        # MeCab may return an entire verb or verb+ending as one token.
        # An internal 아/어 (including past-tense 았/었) is a connecting
        # ending, not a free nominal constituent. Require verbal POS.
        if not grammatical and suffix[0] in "아어았었":
            grammatical = any(a <= i < i+1 < b and
                t.split("+")[0] in ("VV","VA","VX") for a,b,t in spans)
        if not grammatical:
            continue
        # Rule 17: palatalization is conditioned on the original vowel,
        # not the reduced ㅣ that g2pK sometimes returns for possessive 의.
        next_vowel = _parts(source[i+1])[1]
        if next_vowel in (6,20):
            onset = {3:12,16:14}.get(onset,onset)
        _, vowel, final = _parts(raw[i+1])
        label = "제16항_일반어_연음"
        # Preserve public historical trace identifiers and the accepted
        # genitive variant selected for 끝의.
        if source[i] == "끝":
            if source[i+1] == "의" and i+1 in genitives:
                vowel = 5
                label = "끝_의_연음"
            elif source[i+1] in ("에","엔"):
                label = "끝_에_연음"
            elif onset == 14:
                label = "끝_ㅌ_구개음화"
            else:
                label = "끝_ㅌ_연음"
        elif source[i] == "늪" and source[i+1] in ("에","을"):
            label = "제13항_늪"
        replacement = chr(0xAC00+onset*588+vowel*28+final)
        if replacement != raw[i+1]:
            corrected[i+1] = replacement
            corrections[start+i+1] = label


# Article 15: covers unambiguous neutralization candidates.
# Values: (ordinary liaison's residual coda, onset, representative onset).
# Unchanged representative codas need no repair. This table excludes ㅎ and
# context-sensitive ㄼ/ㄶ/ㅀ.
ARTICLE15_LINKS = {
    2:(0,1,0), 3:(1,10,0), 5:(4,12,2), 7:(0,3,3),
    9:(8,0,0), 10:(8,6,6), 12:(8,10,5), 13:(8,16,5),
    14:(8,17,7), 18:(17,10,7), 19:(0,9,3), 20:(0,10,3),
    22:(0,12,3), 23:(0,14,3), 24:(0,15,0), 25:(0,16,3),
    26:(0,17,7),
}
ARTICLE15_VOWELS = frozenset((0,4,8,13,16))  # ㅏ ㅓ ㅗ ㅜ ㅟ
ARTICLE15_NOMINAL = frozenset(("NNG","NNP","NP","NR"))
ARTICLE15_RIGHT = ARTICLE15_NOMINAL | frozenset(("VV","VA","MAG"))


def _article15_boundaries(source,g2p):
    """Exact-source MeCab boundaries, including lossless Compound expressions.

    Never treat Inflect/Preanalysis or a grammatical suffix as a new lexical
    word. Unknown or malformed alignment disables this evidence altogether.
    """
    try:
        nodes = list(g2p.mecab.parse(source))
    except Exception:
        return {}
    spans, cursor = [], 0
    for node in nodes:
        surface, feature = node.surface, node.feature
        at = source.find(surface,cursor)
        if not surface or at < 0 or source[cursor:at].strip():
            return {}
        cursor = at+len(surface)
        tag = feature.pos
        chunks=[]
        if feature.type=="Compound" and feature.expression:
            items=[item.split("/") for item in feature.expression.split("+")]
            if (all(len(item)==3 and item[0] and item[1] for item in items)
                    and "".join(item[0] for item in items)==surface):
                offset=at
                for part,part_tag,_ in items:
                    chunks.append((offset,offset+len(part),part,part_tag,"compound"))
                    offset+=len(part)
        spans.extend(chunks or [(at,cursor,surface,tag,"token")])
    if source[cursor:].strip():
        return {}
    result={}
    for left,right in zip(spans,spans[1:]):
        a,b,lword,lpos,lkind=left
        c,d,rword,rpos,rkind=right
        if b!=c or lpos not in ARTICLE15_NOMINAL or rpos not in ARTICLE15_RIGHT:
            continue
        result[c]=(lword,rword,"compound" if lkind==rkind=="compound" else "token")
    return result


def apply_article15_scope(source,raw,corrected,corrections,start,g2p):
    """Guarded Article 15 repair; preserve G2P processing after the boundary."""
    candidates=[]
    for i in range(len(source)-1):
        if not all(HANGUL.fullmatch(ch) for ch in (source[i],source[i+1],raw[i],raw[i+1])):
            continue
        o,v,c=_parts(source[i])
        no,nv,_=_parts(source[i+1])
        rule=ARTICLE15_LINKS.get(c)
        if no!=11 or rule is None:
            continue
        # Article 15 explicitly covers these vowels. The official 값있는
        # example is handled only for lexical 있, not all ㅣ-initial roots.
        if nv not in ARTICLE15_VOWELS and source[i+1]!="있":
            continue
        # Article 16 letter names must never be treated as ordinary compounds.
        if source[max(0,i-1):i+1] in ARTICLE16_NAMES:
            continue
        residual,wrong_onset,rep=rule
        ro,rv,rc=_parts(raw[i])
        rno,rnv,rnc=_parts(raw[i+1])
        if (ro,rv)!=(o,v) or rnv!=nv:
            continue
        ordinary=(rc==residual and rno==wrong_onset)
        # g2pK's overbroad letter-name regex can precede Article 15 as well.
        false16=ARTICLE16_FALSE_LINKS.get(c)
        mis16=(v==18 and rc==0 and false16 is not None and rno==false16[0])
        if (ordinary or mis16) and (rc!=0 or rno!=rep):
            candidates.append((i,rep))
    if not candidates:
        return
    boundaries=_article15_boundaries(source,g2p)
    for i,rep in candidates:
        evidence=boundaries.get(i+1)
        if evidence is None:
            continue
        left,right,kind=evidence
        # '맛있다/멋있다' have explicitly accepted ordinary-liaison variants.
        # Only ㅣ-initial exception supported here is 값+있 (official example).
        if source[i+1]=="있" and not (source[i]=="값" and right.startswith("있")):
            continue
        # Do not override nominalized forms or suffix-like dictionary analyses.
        if right in ("음","움","이","아","어","으","에","의","을","은"):
            continue
        if corrected[i:i+2]!=list(raw[i:i+2]):
            continue
        o,v,_=_parts(raw[i])
        _,nv,nc=_parts(raw[i+1])
        new=(chr(0xAC00+o*588+v*28),chr(0xAC00+rep*588+nv*28+nc))
        for j,ch in enumerate(new):
            if corrected[i+j]!=ch:
                corrected[i+j]=ch
                corrections[start+i+j]="제15항_대표음_연음"


def apply_verified_repairs(source, corrected, corrections, start):
    """Correct observed errors only; leave already-correct pronunciations intact.

    Lexical repairs require an original word prefix and a matching erroneous
    pronunciation prefix. Preserve the final coda of the affected region,
    which may already reflect suffix liaison or nasalization.
    """
    for run in RUNS.finditer(source):
        for rule in PRONUNCIATION_OVERRIDES:
            if not run[0].startswith(rule["source_prefix"]):
                continue
            if rule["source_prefix"] == "끝없" and run[0].startswith("끝없이"):
                continue  # Preserve the existing narrow Article 15 trace.
            pos = run.start()
            bad, good = rule["bad_prefix"], rule["good_prefix"]
            segment = "".join(corrected[pos:pos + len(bad)])
            if not all(HANGUL.fullmatch(ch) for ch in segment):
                continue
            coda = (ord(segment[-1]) - 0xAC00) % 28
            if segment[:-1] + chr(ord(segment[-1]) - coda) != bad:
                continue
            replacement = good[:-1] + chr(ord(good[-1]) + coda)
            for i, ch in enumerate(replacement):
                if corrected[pos+i] != ch:
                    corrected[pos+i] = ch
                    corrections[start+pos+i] = rule["rule"]
            break

    # Rule 14: 밟 retains ㄹ when ㄼ splits before a vowel-initial ending.
    # Only restore the observed lost ㄹ when raw already moved ㅂ; never
    # generalize to consonant-initial endings or other ㄼ stems.
    for pos in range(len(source)-1):
        if source[pos] != "밟" or corrected[pos] != "바":
            continue
        next_original, next_sound = source[pos+1], corrected[pos+1]
        if not HANGUL.fullmatch(next_original) or not HANGUL.fullmatch(next_sound):
            continue
        if (ord(next_original)-0xAC00)//588 == 11 and (ord(next_sound)-0xAC00)//588 == 7:
            corrected[pos] = "발"
            corrections[start+pos] = "제14항_밟_ㄹ복원"


def resolve_mode(mode=None, preset=None, input_path=None):
    """Explicit mode > explicit preset > LRC detection > sentence default."""
    if mode is not None and mode not in MODES:
        raise ValueError(f"Unknown pronunciation mode: {mode}")
    if preset is not None and preset not in PRESETS:
        raise ValueError(f"Unknown preset: {preset}")
    if mode is not None:
        return mode
    if preset is None:
        preset = "lyrics" if input_path is not None and Path(input_path).suffix.lower() == ".lrc" else "general"
    return "word" if preset == "lyrics" else "sentence"


@dataclass
class Pronunciation:
    raw: dict
    corrected: dict
    corrections: dict
    issues: list


def analyze(segment, g2p, mode="sentence"):
    """Return aligned syllables keyed by segment-relative offsets.

    A failed unit contributes no aligned syllables; other units still work.
    In sentence mode the unit is the entire Korean segment; in word mode
    each whitespace-separated Hangul run is an independent unit.
    """
    mode = resolve_mode(mode)
    result = Pronunciation({}, {}, {}, [])
    units = [(0, segment)] if mode == "sentence" else [
        (match.start(), match[0]) for match in RUNS.finditer(segment)
    ]
    for start, source in units:
        try:
            raw = g2p(source, **OPTIONS)
        except Exception as exc:
            result.issues.append({"offset": start, "reason": "g2p_error", "detail": str(exc)})
            continue
        if not isinstance(raw, str) or len(raw) != len(source) or not all(
            a == b or (HANGUL.fullmatch(a) and HANGUL.fullmatch(b))
            for a, b in zip(source, raw)
        ):
            issue = {"offset": start, "reason": "alignment_mismatch"}
            if isinstance(raw, str):
                issue["g2p_raw_segment"] = raw
            result.issues.append(issue)
            continue
        corrected = list(raw)
        apply_article15_scope(source, raw, corrected, result.corrections, start, g2p)
        apply_verified_repairs(source, corrected, result.corrections, start)
        apply_article16_scope(source, raw, corrected, result.corrections, start, g2p)
        # Preserve the previously verified 끝 cases when POS is unavailable
        # or ambiguous, including the independent Article 15 끝없이 case.
        for pos, original in enumerate(source):
            if (original != "끝" or pos + 1 >= len(source) or raw[pos] != "끄"
                    or corrected[pos+1] != raw[pos+1]):
                continue
            suffix = source[pos + 1:]
            replacement = KKEUT_LINKS.get(suffix[0])
            # Compound 끝없이 is a separate lexical case (rule 15), not
            # ordinary particle liaison. Avoid guessing other compounds.
            if suffix.startswith("없이") and raw[pos:pos + 3] == "끄섭씨":
                replacement = ("섭", "덥", "끝_없이_연음")
            elif suffix.startswith("입니다") and raw[pos:pos + 4] == "끄심니다":
                replacement = ("심", "침", "끝_ㅌ_구개음화")
            elif suffix[0] == "의" and raw[pos + 1] in ("시", "세"):
                # Use the accepted genitive pronunciation [끄테].
                replacement = (raw[pos + 1], "테", "끝_의_연음")
            # 으 is only verified here as the particle 으로 (including 으로부터 etc.).
            elif suffix[0] == "으" and not suffix.startswith("으로"):
                replacement = None
            if replacement is not None and raw[pos + 1] == replacement[0]:
                corrected[pos + 1] = replacement[1]
                result.corrections[start + pos + 1] = replacement[2]
        for pos, char in enumerate(source):
            if HANGUL.fullmatch(char):
                result.raw[start + pos] = raw[pos]
                result.corrected[start + pos] = corrected[pos]
    return result


# Only unambiguous pronoun forms are used when a segment lacks reliable POS.
GENITIVE_PRONOUNS = frozenset(("나의", "너의", "우리의", "저의", "그의", "그녀의", "당신의"))
NOMINAL_TAGS = frozenset(("NNG", "NNP", "NNB", "NP", "NR", "MAG"))


def genitive_ui_offsets(segment, g2p):
    """Classify original 의 offsets using full-segment POS, not G2P word units.

    Use exact source alignment. A separated final 의 after a nominal token
    is a conservative fallback for the observed standalone NNG mistag.
    Unknown lexical occurrences are left to G2P.
    """
    runs = list(RUNS.finditer(segment))
    medial = {i for run in runs for i in range(run.start() + 1, run.end())
              if segment[i] == "의"}
    if not medial:
        return set()
    genitive = {run.end() - 1 for run in runs if run[0] in GENITIVE_PRONOUNS}
    # Known ambiguous collocation: MeCab can missegment 주의 사항 as 주+의.
    lexical = {m.start() + 1 for m in re.finditer(r"(?<![가-힣])주의[ \t]+사항(?![가-힣])", segment)}
    try:
        tokens = list(g2p.mecab.pos(segment))
    except Exception:
        return genitive - lexical
    spans, cursor = [], 0
    for surface, tag in tokens:
        if not surface:
            return genitive - lexical
        start = segment.find(surface, cursor)
        if start < 0 or segment[cursor:start].strip():
            return genitive - lexical
        cursor = start + len(surface)
        spans.append((start, cursor, surface, tag))
    if segment[cursor:].strip():
        return genitive - lexical
    ends = {run.end() - 1 for run in runs}
    for i, (start, end, surface, tag) in enumerate(spans):
        if start not in medial or surface != "의":
            continue
        if tag == "JKG":
            genitive.add(start)
        elif tag == "NNG" and start in ends and i:
            prev_start, prev_end, _, prev_tag = spans[i - 1]
            if prev_end == start and prev_tag.split("+")[-1] in NOMINAL_TAGS:
                genitive.add(start)
    return genitive - lexical
