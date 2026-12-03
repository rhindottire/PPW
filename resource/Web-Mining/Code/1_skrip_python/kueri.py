# =============================================================================
# kueri.py — Kueri pencarian SLR (dibaca otomatis oleh slr_fetch.py)
# Tulis kueri seperti biasa: tanda kutip ganda di dalam kueri TIDAK perlu di-escape.
# Setiap baris diapit tanda kutip tunggal '...', dan baris-baris itu otomatis tersambung.
# Jangan lupa spasi di akhir baris (sebelum tanda kutip penutup) agar kata tidak menempel.
# =============================================================================

TAHUN_MULAI = 2016
TAHUN_AKHIR = 2026

# --- Scopus (LIMIT-TO tidak berlaku di API; pakai DOCTYPE() dan LANGUAGE()) ---
SCOPUS = (
    'TITLE-ABS-KEY(("land use" OR "land cover" OR "LULC" OR "crop classification" '
    'OR "crop mapping" OR "plantation mapping") '
    'AND ("cloud cover" OR "cloud contamination" OR "cloud-prone" OR "cloud removal" '
    'OR "SAR" OR "Sentinel-1") '
    'AND ("machine learning" OR "deep learning" OR "random forest" OR "support vector" '
    'OR "CNN" OR "U-Net" OR "LSTM" OR "transformer") '
    'AND ("agricultur*" OR "plantation" OR "oil palm" OR "rubber" OR "paddy" OR "rice")) '
    'AND (DOCTYPE(ar) OR DOCTYPE(cp)) AND LANGUAGE(english)'
)

# --- Web of Science (TS = Topic) ---
WOS = (
    'TS=("land use" OR "land cover" OR LULC OR "crop classification" OR "crop mapping" '
    'OR "plantation mapping") '
    'AND TS=("cloud cover" OR "cloud contamination" OR "cloud-prone" OR "cloud removal" '
    'OR SAR OR "Sentinel-1") '
    'AND TS=("machine learning" OR "deep learning" OR "random forest" OR "support vector" '
    'OR CNN OR "U-Net" OR LSTM OR transformer*) '
    'AND TS=(agricultur* OR plantation* OR "oil palm" OR rubber OR paddy OR rice)'
)

# --- ScienceDirect: field "title" (judul) AND "qs" (isi lengkap), masing-masing maks 250 karakter.
#     Boleh lebih dari satu kueri: tambahkan {...} baru di dalam daftar.
SCIENCEDIRECT = [
    {
        "title": (
            '"land cover" OR "land use" OR crop OR crops OR rice OR paddy OR plantation '
            'OR "oil palm" OR rubber OR agricultural'
        ),
        "qs": (
            '("cloud cover" OR "cloud contamination" OR "Sentinel-1" OR SAR) AND '
            '("machine learning" OR "deep learning" OR "random forest" OR "neural network")'
        ),
    },
]
