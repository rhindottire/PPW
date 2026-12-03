# =============================================================================
# scripts/kueri_tugas.py — Kueri baru dari Kata Kunci baru.txt
# Memetakan 5 blok boolean ke Scopus, WoS, dan sub-kueri aman ScienceDirect (<=250 char)
# =============================================================================

TAHUN_MULAI = 2016
TAHUN_AKHIR = 2026

# --- Scopus: 5 Blok Boolean lengkap ---
SCOPUS = (
    "TITLE-ABS-KEY(("
    '("Sentinel-2" OR "multispectral imagery" OR "optical satellite data" OR "agricultural fields") '
    'AND ("cloud removal" OR "cloud reconstruction" OR "gap-filling" OR "deep learning" OR "CNN" OR "GAN" OR "Transformer") '
    'AND ("traditional methods" OR "cloud masking" OR "without cloud removal" OR "statistical methods") '
    'AND ("classification accuracy" OR "Overall Accuracy" OR "OA" OR "F1-Score" OR "Kappa coefficient" OR "performance improvement") '
    'AND ("agricultural land cover classification" OR "crop type mapping" OR "precision agriculture" OR "remote sensing")'
    ")) AND (DOCTYPE(ar) OR DOCTYPE(cp)) AND LANGUAGE(english)"
)

# --- Web of Science (TS = Topic) ---
WOS = (
    'TS=("Sentinel-2" OR "multispectral imagery" OR "optical satellite data" OR "agricultural fields") '
    'AND TS=("cloud removal" OR "cloud reconstruction" OR "gap-filling" OR "deep learning" OR "CNN" OR "GAN" OR "Transformer") '
    'AND TS=("traditional methods" OR "cloud masking" OR "without cloud removal" OR "statistical methods") '
    'AND TS=("classification accuracy" OR "Overall Accuracy" OR "OA" OR "F1-Score" OR "Kappa coefficient" OR "performance improvement") '
    'AND TS=("agricultural land cover classification" OR "crop type mapping" OR "precision agriculture" OR "remote sensing")'
)

# --- ScienceDirect: Sub-kueri terfokus (masing-masing < 250 karakter) ---
SCIENCEDIRECT = [
    {
        "title": '"Sentinel-2" OR "multispectral imagery" OR "optical satellite"',
        "qs": (
            '("cloud removal" OR "gap-filling" OR "deep learning" OR "CNN" OR "GAN" OR "Transformer") '
            'AND ("accuracy" OR "F1-Score" OR "Kappa") '
            'AND ("land cover" OR "crop type mapping" OR "precision agriculture")'
        ),
    },
    {
        "title": '"agricultural land cover" OR "crop mapping" OR "precision agriculture"',
        "qs": (
            '("cloud masking" OR "cloud reconstruction" OR "statistical methods") '
            'AND ("Sentinel-2" OR "remote sensing") '
            'AND ("Overall Accuracy" OR "performance improvement")'
        ),
    },
    {
        "title": '"cloud removal" OR "cloud masking" OR "cloud reconstruction"',
        "qs": (
            '("agricultural fields" OR "crop type") '
            'AND ("deep learning" OR "machine learning" OR "CNN" OR "Transformer") '
            'AND ("classification accuracy" OR "F1-Score")'
        ),
    },
]
