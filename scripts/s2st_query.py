"""Dual-track boolean queries for Low-Resource S2ST & Machine Translation (2019-2026)."""

from __future__ import annotations

YEAR_START = 2019
YEAR_END = 2026

# Track 1: Low-resource Speech-to-Speech Translation & Machine Translation
TRACK1_BOOLEAN = (
    '("speech-to-speech translation" OR "speech to speech translation" OR "S2ST" '
    'OR "spoken language translation" OR "speech-to-text translation") '
    'AND ("machine translation" OR "neural machine translation" OR "NMT" '
    'OR "cascaded" OR "end-to-end" OR "direct" OR "textless" OR "speech-to-unit") '
    'AND ("low-resource" OR "under-resourced" OR "unwritten language" '
    'OR "regional language" OR "Indonesian" OR "Javanese" OR "Sundanese" '
    'OR "Madurese" OR "cross-lingual")'
)

# Track 2: Companion query ensuring Madurese NLP, MT, and Speech Tech works are captured
TRACK2_BOOLEAN = (
    '("Madurese" OR "Bahasa Madura") '
    'AND ("machine translation" OR "neural machine translation" OR "NMT" '
    'OR "mesin penerjemah" OR "speech recognition" OR "speech synthesis" '
    'OR "speech-to-speech" OR "speech-to-text" OR "text-to-speech" '
    'OR "text to speech" OR "automatic speech" OR "ASR" OR "TTS" '
    'OR "parallel corpus" OR "natural language processing")'
)

OPENALEX_TRACKS: dict[str, str] = {
    "track1_s2st_low_resource": TRACK1_BOOLEAN,
    "track2_madurese_mt_speech": TRACK2_BOOLEAN,
}

ARXIV_TRACKS: dict[str, str] = {
    "track1_s2st_low_resource": (
        '(all:"speech-to-speech translation" OR all:"speech to speech translation" '
        'OR all:"S2ST" OR all:"spoken language translation" '
        'OR all:"speech-to-text translation") '
        'AND (all:"machine translation" OR all:"neural machine translation" '
        'OR all:"cascaded" OR all:"end-to-end" OR all:"direct" '
        'OR all:"textless" OR all:"speech-to-unit") '
        'AND (all:"low-resource" OR all:"under-resourced" '
        'OR all:"unwritten language" OR all:"Indonesian" OR all:"Javanese" '
        'OR all:"Sundanese" OR all:"Madurese" OR all:"cross-lingual") '
        "AND (cat:cs.CL OR cat:cs.SD OR cat:eess.AS)"
    ),
    "track2_madurese_mt_speech": (
        '(all:"Madurese" OR all:"Bahasa Madura") '
        'AND (all:"machine translation" OR all:"neural machine translation" '
        'OR all:"speech recognition" OR all:"speech synthesis" '
        'OR all:"text-to-speech" OR all:"ASR" OR all:"parallel corpus")'
    ),
}

SCOPUS_TRACKS: dict[str, str] = {
    "track1_s2st_low_resource": (
        f"TITLE-ABS-KEY({TRACK1_BOOLEAN}) "
        "AND (DOCTYPE(ar) OR DOCTYPE(cp)) AND LANGUAGE(english)"
    ),
    "track2_madurese_mt_speech": (
        f"TITLE-ABS-KEY({TRACK2_BOOLEAN}) "
        "AND (DOCTYPE(ar) OR DOCTYPE(cp)) AND (LANGUAGE(english) OR LANGUAGE(indonesian))"
    ),
}


def build_query_manifest() -> dict[str, object]:
    """Return structured copy of all search queries for reproducible archiving."""
    return {
        "year_start": YEAR_START,
        "year_end": YEAR_END,
        "tracks": {
            "track1_s2st_low_resource": TRACK1_BOOLEAN,
            "track2_madurese_mt_speech": TRACK2_BOOLEAN,
        },
        "openalex": OPENALEX_TRACKS,
        "arxiv": ARXIV_TRACKS,
        "scopus": SCOPUS_TRACKS,
    }
