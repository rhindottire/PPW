================================================================================
TUGAS PRAKTIKUM PENAMBANGAN WEB (PPW)
MODUL: WEB STRUCTURE MINING — CRAWLING REFERENSI UNTUK NETWORK ANALYSIS
================================================================================

Nama Mahasiswa : Achmad Ridho Faiz
NIM            : 230411100197
Mata Kuliah    : Penambangan Web (PPW) / Web Search & Mining
Program Studi  : Teknik Informatika, Universitas Trunojoyo Madura (UTM)
Tanggal Crawl  : 26 November 2026

--------------------------------------------------------------------------------
1. RINGKASAN HASIL CRAWLING & PENGUNDUHAN
--------------------------------------------------------------------------------
- Sumber Database      : Scopus (Elsevier Search API)
- Rentang Tahun        : 2016 – 2026
- Kata Kunci           : 5 Blok Boolean AND (Sentinel-2, Cloud Removal, Traditional
                         Methods, Classification Accuracy, Agricultural LULC)
- Total Paper Terjaring: 34 Artikel Ilmiah Unik
- PDF Berhasil Diunduh : 2 Artikel (Full Text Open Access):
    1. 003: "Using time series vector features for annual cultivated land mapping: 
             A trial in northern Henan, China" (PLOS ONE, 22 halaman)
    2. 027: "Deep Learning-Driven Wildfire Detection in Türkiye Using Sentinel-2 
             Imagery and Convolutional Neural Networks" (ISPRS Copernicus, 8 halaman)
- Paper Gagal Unduh    : 32 Artikel (Terkunci Paywall Komersial / Proteksi Anti-Bot Penerbit)

--------------------------------------------------------------------------------
2. STRUKTUR FOLDER PENGUMPULAN
--------------------------------------------------------------------------------
01_Hasil_Crawling_Metadata/
  ├── hasil_gabungan.csv  -> Tabel metadata lengkap (Judul, Penulis, DOI, Abstrak)
  ├── hasil_rayyan.ris    -> Format sitasi standar untuk Rayyan AI / Mendeley / Zotero
  ├── log_pencarian.csv   -> Statistik jumlah paper per tahun untuk diagram alir PRISMA
  └── kueri_dipakai.json  -> Salinan kueri boolean yang dieksekusi

02_PDF_Berhasil_Diunduh/
  ├── 003_Using_time_series_vector_features_for_annual_cultivated_land_mapping_...pdf
  └── 027_Deep_Learning-Driven_Wildfire_Detection_in_Türkiye_Using_Sentinel-2_...pdf

03_Daftar_Paper_Tidak_Dapat_Diunduh/
  └── pdf_gagal_unduh.csv -> Tabel 32 referensi lengkap dengan DOI, jurnal, tahun,
                             dan alasan kegagalan unduh (Paywall/Dibatasi).
================================================================================
