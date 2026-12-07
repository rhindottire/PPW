# Book

Hasil langsung dari setiap tugas. Proses pengerjaan masing-masing tugas
tersedia di bawah ini.

## Book 1 — News Dataset

- **200 artikel** dari detik.com: 100 sport, 100 finance.
- Kolom: `id`, `isi_berita`, `label`, `url`.
- Tidak ada nilai kosong, tidak ada baris maupun URL ganda, dan `id` terisi
  lengkap 1–200 sehingga dataset siap dipakai.

Proses pengerjaan: [Book 1](book/book-1.ipynb)

## Book 2 — Text Preprocessing

- **200 dokumen** (100 sport, 100 finance) sehat: tanpa nilai kosong, tanpa
  baris atau URL ganda, `id` lengkap 1–200.
- **6 artikel** memuat karakter non-ASCII (aksen pada nama, emoji dalam
  kutipan tweet) dinormalisasi sebelum pembersihan.
- Token naif **72.138 / 7.544 unik**: 425 token satu huruf dan 2.878 token dua
  huruf; setelah proteksi dan pemotongan cukup huruf menjadi **71.234 / 7.500**
  dengan token satu huruf hilang seluruhnya.
- Artefak format disisihkan utuh sebelum simbol/angka dibuang: **5 URL**,
  **285 mata uang** (`Rp`, `US$`), **4.073 komposit berangka** (`3x3`, `U-18`,
  `76ers`, `GA-604`), dan **126 angka Romawi**.
- Deteksi bahasa per kalimat (id 3.868 dari 5.227 kalimat = **74,0%**,
  ms 10,9%, en 8,5%); `langid` per kata terbukti tidak andal sehingga tidak
  dipakai dan prosa Inggris asli dipertahankan.
- **3.091 nama diri unik** (14.332 kemunculan) dilindungi dari normalisasi
  lewat bukti kapitalisasi di tengah kalimat.
- Kata tidak baku sejati yang dibakukan: **17 kata / 72 kemunculan**; 21 token
  lain ditahan karena nama atau singkatan (misal `mbg`, `sma`, `dunk`, `fans`).
- Sebelum stopword dibuang, **70.645 token** dilabeli kategori gramatikal lewat
  model RoBERTa bahasa Indonesia (`w11wo/indonesian-roberta-base-posp-tagger`);
  kategori terbanyak nomina umum **NNO 24.638**, nama diri **NNP 11.490**,
  preposisi **PPO 6.981**, verba transitif **VBT 3.763**, dan adjektiva
  **ADJ 3.522**.
- Stopword Sastrawi dibuang: **16.886 kemunculan (109 jenis)**; korpus menjadi
  **53.759 token / 7.290 unik**.
- Stemming Sastrawi mengecilkan kosakata menjadi **5.200 kata unik**;
  **531 kandidat** nama diri dengan kapital dominan dilindungi sehingga
  `Perbasi`, `Bali`, dan `Maluku` tidak runtuh.
- Kata unik per label: **sport 3.318**, **finance 3.141**, dipakai kedua label
  1.259.
- Dataset siap model berupa **TF-IDF 200 × 5.200** (29.089 entri bukan nol)
  disimpan di `data/Web-Mining/` dalam tiga berkas: `tfidf_sparse.npz`,
  `tfidf_features.txt`, `tfidf_docs.csv`.
- **PCA** dua komponen mempertahankan **7,35%** varians; ambang kumulatif
  50/80/90/95% tercapai pada 45/109/140/160 komponen (semuanya di bawah 500),
  sehingga dipilih **140 komponen (90%)** setara reduksi **97,3%**.
- Angka komponen di tugas ini **tidak sebanding** dengan Book 3. Di sini PCA
  dihitung pada seluruh 200 dokumen dengan kosakata 5.200 term, sedangkan Book 3
  memakai TruncatedSVD pada 160 dokumen latih dengan 3.588 term. Algoritma,
  jumlah dokumen, dan kosakata ketiganya berbeda, sehingga 140 dan 118
  komponen sama-sama sah untuk konteksnya. Tugas ini tidak membagi data karena
  tujuannya menyiapkan vektor, bukan menilai model; pemisahan data baru relevan
  di Book 3.
- Refleksi penutup mencatat enam kelemahan pustaka (`langid`, Sastrawi,
  `sklearn`, `transformers`, PCA) beserta penyempurnaan yang diterapkan pada
  tiap tahap pengolahan.

Proses pengerjaan: [Book 2](book/book-2.ipynb)

## Book 3 — Data Classification

- **200 berita** (100 sport, 100 finance) bersih dan berkelas seimbang; teks
  finance lebih beragam panjangnya (median 2.501, maks 14.106 karakter)
  dibanding sport (median 2.409, maks 5.809).
- Data dibagi berstrata lebih dulu menjadi **160 latih dan 40 uji**, sebelum
  TF-IDF maupun SVD dijalankan, supaya dokumen uji tidak ikut memengaruhi model.
- TF-IDF pada data latih menghasilkan **3.588 term** (`min_df=2`); dimensi
  diturunkan dengan TruncatedSVD, dan ambang varians kumulatif
  20/50/80/90/95% tercapai pada **10/40/93/118/135 komponen**.
- Dipilih **118 komponen (90%)**, setara pengurangan dimensi **96,7%**, lalu
  vektorisasi dan SVD dibungkus `Pipeline` agar di-fit ulang di tiap lipatan.
- **Naive Bayes Gaussian unggul tipis**: akurasi **0,994 ± 0,019**, precision
  0,989 ± 0,033, recall 1,000 ± 0,000, dan f1 0,994 ± 0,018 pada 10-fold
  cross-validation.
- **kNN terbaik pada k=2** (akurasi CV-5 1,000) dengan akurasi **0,988 ± 0,025**,
  precision 0,978 ± 0,044, recall 1,000 ± 0,000, dan f1 0,988 ± 0,024.
- Pada 40 dokumen uji, akurasi **0,950** dengan dua kesalahan satu arah: dua
  berita finance diprediksi sport (precision finance 1,000, sport 0,909).
- `StandardScaler` terbukti merusak kNN tanpa menyentuh Naive Bayes: kNN turun
  dari 0,988 ke **0,838 ± 0,080**, sedangkan Naive Bayes tetap 0,994. Standar
  deviasi komponen SVD berbeda 17,9 kali, sehingga menyamaratakan semuanya
  memberi bobot yang sama kepada komponen noise.
- Kesimpulan: kedua model mencapai recall sempurna, dan selisihnya hanya pada
  dokumen yang tumpang tindih. Versi sebelumnya melaporkan 1,000 karena vektorisasi
  dijalankan sebelum pembagian data; perbaikannya tidak mengubah pemenang, tetapi
  membuat angkanya dapat dipertanggungjawabkan.

Proses pengerjaan: [Book 3](book/book-3.ipynb)

## Book 4 — Word Embedding

- **200 berita** (100 sport, 100 finance) diklasifikasikan dari vektor
  skip-gram **Word2Vec** dengan **Gaussian Naive Bayes**, tanpa reduksi dimensi.
- Representasi dokumen memakai **mean pooling** vektor kata; model skip-gram
  100 dimensi dibangun pada data latih saja (160 dokumen, kosakata **1.783**).
- Daftar slang tidak ditebak: dari 18 kandidat hasil hitung frekuensi, **12
  diterjemahkan** dan **6 ditahan**. `gas` bermakna ganda dan `lo` ternyata
  bagian nama orang, keduanya dibiarkan apa adanya.
- **16 kombinasi sakelar** stopword, tanda baca, slang, dan stemming diuji ulang
  masing-masing dengan modelnya sendiri: akurasi uji bergerak **0,850–1,000**,
  dan konfigurasi bawaan memberi **0,975** pada 40 dokumen uji.
- Arah tiap preprocessing berbeda: membuang stopword menaikkan akurasi
  (**0,991** berbanding 0,953), demikian pula stemming (**0,988** berbanding
  0,956) dan membakukan slang (**0,981** berbanding 0,962). Tanda baca justru
  sebaliknya, membuangnya menurunkan akurasi (**0,959** berbanding 0,984),
  sehingga tanda baca dibiarkan.
- Urutan per kombinasi tidak lurus: **7 kombinasi** mencapai **1,000**, tanpa
  semua langkah berada di **0,950**, sedangkan yang terendah justru kombinasi
  yang hanya membuang tanda baca (**0,850**). Selisih ini tipis karena data uji
  hanya 40 berita.
- **Skip-gram** lebih cocok daripada CBOW di korpus ini: skip-gram bertahan di
  **0,975–1,000**, sedangkan CBOW turun ke **0,700** pada `window=2` dan baru
  naik ke **0,950** saat `window=5`. Skip-gram sekitar dua kali lebih lambat
  (0,85–1,39 detik berbanding 0,46–0,50 detik), tetapi selisih itu tidak berarti
  pada 160 dokumen latih.
- **Peta vektor** dua dimensi memakai PCA hanya untuk keperluan gambar, bukan
  untuk model: kata kunci olahraga dan pasar modal dipetakan bersama, dan tiap
  dokumen digambar sebagai satu titik berwarna sesuai labelnya.
- Stemming memangkas rata-rata kata unik dari sekitar **2.120** menjadi
  **1.810**.
- Pembagian data dilakukan **sebelum pelatihan Word2Vec** tiap konfigurasi agar
  tidak ada kebocoran informasi dari data uji.

Proses pengerjaan: [Book 4](book/book-4.ipynb)

## Book 5 — Model Deployment

- **Komparasi representasi** pada data berstrata 160 latih dan 40 uji membuktikan
  mitigasi *curse of dimensionality*: Sparse TF-IDF (3.588 dimensi, MultinomialNB)
  mencapai akurasi 1,000, PCA TF-IDF (118 dimensi, GaussianNB) mencapai 0,950,
  sedangkan Skip-Gram Word2Vec (100 dimensi padat, GaussianNB) mencapai akurasi
  **0,975** (39 dari 40 dokumen benar).
- **Grid search hyperparameter tuning** 5-fold CV mengonfirmasi parameter variansi
  optimal GaussianNB pada `var_smoothing = 1e-11` dengan skor CV **0,994** dan
  akurasi uji **0,975**.
- Empat artefak pemenang dikemas ke folder distribusi `deploy/models/`:
  `word2vec.model` (1.656.252 byte), `protected.json` (12.981 byte),
  `gnb.joblib` (2.415 byte), dan `labels.json` (20 byte).
- Aplikasi memutar transformasi yang identik dengan data latih lewat
  `deploy/serve.py`: normalisasi ascii, artefak format, aturan angka, pemecahan
  kalimat, lalu lowercasing dan normalisasi slang dengan proteksi nama diri;
  token di luar kosakata skip-gram dilewati dan vektor sisanya dirata-rata
  sebelum masuk estimator naive bayes.
- Dua contoh cepat: kalimat finance diklasifikasikan finance dengan skor
  **1,000** (11 token, 9 dikenal kosakata), dan kalimat sport diklasifikasikan
  sport dengan skor **1,000** (13 token, 10 dikenal).
- **Parity check** pada 40 dokumen uji yang sama dengan evaluasi model: akurasi
  lewat pipeline aplikasi persis **39/40 = 0,975**, membuktikan kemasan servis
  bebas bias dan tidak menggeser prediksi.
- Aplikasi dipasang sebagai **Hugging Face Space** `Rhindottire/News-Classifier`
  memakai Gradio pada perangkat **ZeroGPU** (Python 3.12) dan tercatat
  **RUNNING**: dapat diakses di `rhindottire-news-classifier.hf.space`.
- Cara pakai: tempel **link berita** (isi halaman diambil dengan trafilatura,
  jeda satu detik, user agent jujur, berhenti di 403/429) atau **teks berita**
  langsung; jawabannya kategori **sport/finance**, skor kedua kelas, dan
  ringkasan kalimat, token, serta cakupan kosakata.

Proses pengerjaan: [Book 5](book/book-5.ipynb)

## Book 6 — Graph Mining

- **Pemodelan graf 5 simpul** (`A`, `B`, `C`, `D`, `E`) dibangun menggunakan `networkx`
  untuk menganalisis struktur topologi jaringan web secara simetris (*undirected*, 6 sisi)
  maupun asimetris berarah (*directed*, 8 busur terkoneksi kuat).
- **Matriks Ketetanggaan (*Adjacency Matrix*)**: Membuktikan sifat simetri matriks pada
  graf tidak berarah ($A_{ij} = A_{ji}$) berbanding asimetri pada graf berarah ($A_{ij} \neq A_{ji}$),
  di mana jumlahan baris memetakan *out-degree* dan jumlahan kolom memetakan *in-degree*.
- **Analisis Derajat & Distribusi**:
  - *Undirected*: Simpul `A`, `B`, dan `C` berderajat tertinggi (3), `D` (2), dan `E` (1);
    rata-rata derajat $\langle k \rangle = \mathbf{2,4000}$; distribusi derajat berpusat
    pada $k=3$ (**60%** atau 3 simpul), sedangkan $k=1$ dan $k=2$ masing-masing 20%.
  - *Directed*: Simpul `A` menjadi pusat *out-degree* tertinggi (**3**), `C` menjadi pusat
    *in-degree* tertinggi (**3**); rata-rata derajat masuk dan keluar $\langle k_{\text{in}} \rangle = \langle k_{\text{out}} \rangle = \mathbf{1,6000}$;
    distribusi $P(k_{\text{in}}=1) = 60\%$ dan $P(k_{\text{out}}=1) = 40\%$.
- **Koefisien Kluster**: Simpul `D` mencapai kepadatan antartetangga maksimal (**1,0000**)
  pada kedua varian graf karena pasangannya ($A$ dan $C$) saling terhubung membentuk
  siklus segitiga tertutup sempurna; koefisien kluster rata-rata global bernilai **0,5333**
  (tidak berarah) dan **0,5356** (berarah).
- **Kepadatan Graf (*Graph Density*)**: Graf tidak berarah mencakup **0,6000** (6 dari 10 sisi
  maksimal), sedangkan graf berarah mencakup **0,4000** (8 dari 20 busur maksimal).
- **Diameter & Jarak Lintasan Terpendek**:
  - *Undirected*: Diameter bernilai **3 langkah** ($D$ ke $E$), dengan rata-rata lintasan terpendek **1,5000 langkah**.
  - *Directed*: Diameter bernilai **4 langkah** ($B$ ke $D$ via $E \to A$), dengan rata-rata lintasan terpendek **1,8500 langkah** pada jaringan *strongly connected*.
- **Karakterisasi Graf**: Sintesis metrik mengonfirmasi sifat efek dunia kecil (*small-world*, diameter pendek dengan klusterisasi tinggi), struktur *core-periphery* pada model tidak berarah, serta hierarki *hub-authority* pada model berarah yang menjadi landasan algoritma PageRank dan HITS.
- Tabel komparasi metrik memperlihatkan resolusi struktural asimetri yang menjadi fondasi
  algoritma web structure mining.

Proses pengerjaan: [Book 6](book/book-6.ipynb)

## Book 7 — PageRank Algorithm

- **Topologi graf web Universitas Trunojoyo Madura (UTM)** dibangun dari perayapan etis
  antarsubdomain resmi (`*.trunojoyo.ac.id`) menggunakan arsitektur *Recursive Breadth-First Search (BFS) Multi-Hop*,
  menghasilkan **91 simpul subdomain** dan **247 busur keterhubungan berarah** dengan kepadatan graf (*density*)
  **0,0302**.
- **Matriks Ketetanggaan (*Adjacency Matrix*)**: Matriks asimetris berukuran $91 \times 91$
  memetakan 247 tautan keluar-masuk lintas-unit kampus; portal utama `trunojoyo.ac.id` mencatat
  *out-degree* tertinggi (25 tautan keluar) dan *in-degree* 16.
- **Matriks Transisi Stokastik Kolom ($M$)**: Penanganan simpul buntu (*dead ends*) mendistribusikan
  peluang seragam $1/N = 0{,}010989$ ke seluruh simpul, menjamin jumlahan setiap kolom tepat **1,0000**
  tanpa kebocoran probabilitas (*zero leakage*).
- **Metode Power Iteration**: Komputasi iteratif numerik dengan faktor redaman $d = 0{,}85$
  mencapai konvergensi stasioner stabil pada **iterasi ke-14** dengan toleransi $\epsilon = 10^{-7}$.
- **Skor PageRank Akhir (Top 5 Otoritas UTM)**:
  - **`trunojoyo.ac.id`**: **0,073986** (Peringkat 1 — portal induk dan jangkar rujukan universitas)
  - **`journal.trunojoyo.ac.id`**: **0,042489** (Peringkat 2 — sentral publikasi ilmiah terakreditasi)
  - **`ppid.trunojoyo.ac.id`**: **0,035888** (Peringkat 3 — portal layanan informasi publik universitas)
  - **`siakad.trunojoyo.ac.id`**: **0,033407** (Peringkat 4 — sistem informasi akademik rujukan seluruh prodi/fakultas)
  - **`library.trunojoyo.ac.id`**: **0,029542** (Peringkat 5 — repositori dan perpustakaan digital kampus)
  - Total akumulasi probabilitas seluruh simpul tepat **1,000000**.
- **Validasi NetworkX**: Skor komputasi mandiri *power iteration* terbukti identik dengan fungsi bawaan
  `networkx.pagerank` dengan selisih mutlak maksimum hanya **$3{,}17 \times 10^{-7}$**.
- **Diferensiasi Prestise vs In-Degree**: Terbukti bahwa ranking otoritas tidak semata-mata ditentukan oleh
  kuantitas tautan masuk kuantitatif; `journal.trunojoyo.ac.id` memiliki bobot prestise lebih tinggi dibanding
  simpul berderajat masuk sepadan karena menerima tautan dari fakultas-fakultas berbobot tinggi.
- **Sensitivitas Faktor Redaman**: Uji variasi $d \in \{0{,}50, 0{,}70, 0{,}85, 0{,}95\}$ membuktikan bahwa
  semakin tinggi nilai $d$, konsentrasi bobot ke portal utama semakin kuat (`trunojoyo.ac.id` meningkat dari
  0,04981 menjadi 0,08542), sedangkan nilai $d$ rendah meratakan probabilitas ke arah distribusi acak seragam.
- **Aplikasi & Deployment Publik**: Aplikasi riset ilmiah **UTM PageRank Research Workbench** (`deploy/server.py`
  dan antarmuka D3.js SPA) dideploy secara permanen 24/7 di cloud Hugging Face Spaces pada tautan
  **[Hugging Face Space: Rhindottire/UTM-PageRank](https://huggingface.co/spaces/Rhindottire/UTM-PageRank)** (tautan langsung:
  **`https://rhindottire-utm-pagerank.static.hf.space/index.html`**), serta cadangan tunnel Cloudflare
  `https://marks-beef-ministers-seekers.trycloudflare.com`. Antarmuka 100% identik persis dengan antarmuka lokal `http://127.0.0.1:8000/`,
  menyajikan visualisasi topologi graf 2D terarah D3 dengan fitur isolasi sorotan perujuk masuk (*inbound-only referrer highlighting*),
  sinkronisasi hover real-time pada daftar perujuk, stepper interaktif *power iteration*, inspeksi matriks transisi
  kolom-stokastik $M$, simulator modifikasi tautan masuk (*what-if simulation*), serta konsol perayap langsung (*live probe*)
  lintas-domain untuk pengujian situs luar (seperti `https://www.sman1ketapang.sch.id/`).

Proses pengerjaan: [Book 7](book/book-7.ipynb)

## Book 8 — Citation Analysis

- **Korpus 2-jalur S2ST & MT (2019–2026)**: Perayapan etis melalui **OpenAlex**
  (163 kandidat jalur S2ST *low-resource* diambil 60 teratas; 29 makalah jalur Bahasa
  Madura NLP/MT/Speech) dan **arXiv** (55 pracetak) menghasilkan **111 makalah unik**
  (82 jalur S2ST *low-resource*, 29 jalur Bahasa Madura; 33 duplikat digabung).
- **Pengunduhan PDF *Open Access***: Sebanyak **72 dari 111 berkas PDF** (64,9%)
  berhasil diunduh dan tervalidasi melalui arXiv, OpenAlex OA, ACL Anthology, dan
  Unpaywall, sedangkan 39 makalah tercatat gagal/*paywall* di `pdf_failed.csv`.
- **Ekstraksi Referensi Hybrid**: Pengurai PDF (`pypdf`) mengekstrak **2.540 entri
  daftar pustaka mentah** dari 72 PDF dan merekonsiliasikannya dengan data
  `referenced_works` OpenAlex (1.644 karya target) serta korpus internal menjadi
  **3.406 busur sitasi unik** (`2.177 pdf+openalex`, `898 openalex`, `331 pdf`).
- **Graf Sitasi Berarah**: Terbentuk **2.028 simpul** dan **3.406 busur**
  (kepadatan **0,000829**, termasuk **144 sitasi internal korpus**), dengan rujukan
  paling populer *Translatotron* (2019: **37** sitasi), *BLEU* (2001: **34**),
  *Translatotron 2* (2022: **30**), dan *Attention Is All You Need* (2017: **30**).
- **Analisis Kositasi ($C = A^T A$)**: Matriks kositasi $107 \times 400$ memetakan
  **373 simpul** dan **5.619 pasangan kositasi** (bobot $\ge 2$). Pasangan terkuat
  adalah **Translatotron (2019) ↔ Translatotron 2 (2022)** (**25** rujukan bersama,
  *Salton cosine* **0,7504**), disusul **Translatotron (2019) ↔ HuBERT (2021)**
  (**22**) dan **Translatotron (2019) ↔ Direct S2ST with Discrete Units (2022)** (**21**).
- **Kositasi Kanal Publikasi**: Pertemuan terbanyak terjadi antara **Interspeech ↔ arXiv**
  (bobot **650**), **Interspeech ↔ NeurIPS** (**414**), dan **ACL ↔ arXiv** (**410**).
- **Tren Deskriptif, Sumber & Kategori Karya**: Distribusi tahun korpus menunjukkan
  lonjakan riset pada **2025 (31 makalah)** dan **2026 (32 makalah)**, sementara
  **2.428** dari 3.379 referensi bertahun terbit pada periode **2019–2026**. Kanal
  terbanyak adalah **arXiv** (**41**), **Interspeech** (**4**), dan **ACL Meeting**
  (**3**); penulis paling produktif adalah **Changhan Wang** (**8**), **Juan Pino**
  (**7**), dan **Fika Hastarita Rachman** (**5**, jalur Bahasa Madura). Pemilahan peran
  karya mencatat **1.869** simpul topikal S2ST/MT dan **94** karya metodologis/evaluasi
  umum (*Attention Is All You Need*, *BLEU*, *Conformer*, *HiFi-GAN*).
- **Klaster Louvain & Posisi Skripsi Madura ↔ Indonesia**: Deteksi komunitas
  **Louvain** menemukan **9 klaster** (*modularity* $Q = \mathbf{0{,}2747}$) dengan
  5 klaster inti bertema: Klaster 1 (*Direct & Discrete-Unit S2ST*, 133 simpul),
  Klaster 2 (*Transformer & Evaluation Metrics*, 100 simpul), Klaster 3 (*Speech
  Benchmarks & Large-Scale ASR*, 72 simpul), Klaster 4 (*Self-Supervised &
  Multilingual Pre-Training*, 44 simpul), dan Klaster 5 (*Indonesian & Madurese
  Low-Resource MT*, 14 simpul), di mana *LSTM-Based Machine Translation for
  Madurese-Indonesian* (2023) menjadi jembatan penting (*betweenness centrality*
  **0,0450**, peringkat ke-7, bobot kositasi **28**), sementara keterhubungan langsung
  ke klaster *Direct/Textless S2ST* masih terbuka sebagai ruang kebaruan skripsi.
- **Kopling Bibliografis ($B = A A^T$)**: Dengan ambang minimal $s \ge 3$ rujukan
  bersama, terbentuk **82 simpul korpus** dan **1.049 pasangan kopling**
  (*modularity* Louvain $Q = \mathbf{0{,}1846}$), dipimpin *Back Translation for
  Speech-to-text Translation Without Transcripts (2023) ↔ DUB: Discrete Unit
  Back-translation for Speech Translation (2023)* (**30** referensi bersama,
  *Salton cosine* **0,3976**), dengan tema *Direct & Discrete-Unit S2ST* (36
  makalah), *Whisper, S2TT & Back-Translation* (23 makalah), *Multimodal LLM &
  Speech-Text Transfer* (16 makalah), serta *Indonesian & Madurese Low-Resource MT*
  (5 makalah).
- **Uji Sensitivitas Ambang $(k, w)$, Keterbatasan & Layanan Web Docker**: Evaluasi
  dari $(2, 2)$ (**373 simpul**, **5.619 sisi**, 9 komunitas, $Q = \mathbf{0{,}2747}$)
  hingga $(5, 5)$ (**82 simpul**, **581 sisi**, 3 komunitas, $Q = \mathbf{0{,}2280}$)
  menjaga pasangan inti tetap invarian pada bobot **25**. Analisis juga mencatat
  batas cakupan OpenAlex/arXiv, **39** PDF berbayar (*paywall*), serta bias usia
  sitasi; seluruh graf disajikan lewat aplikasi web FastAPI + Docker di port **9015**.

Proses pengerjaan: [Book 8](book/book-8.ipynb)

