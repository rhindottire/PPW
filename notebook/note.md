# Note

Perintah dan ringkasan setiap tugas. Catatan materi kuliahnya tersedia per
tugas di bawah ini.

## Note 1 — Repository & Webpage

1. Membuat repositori web mining di GitHub dengan nama `ppw`,
   `github.com/<username>/ppw`.
2. Membuat halaman statis (`intro.md`) berisi:
   - profil pribadi: nama, NPM, email
   - pengantar web mining
3. Melakukan *crawling* dataset berita (100 *sport*, 100 *finance*) dari
   detik.com dengan mematuhi etika crawling (jeda $\ge 1$ detik, `trafilatura`,
   bebas duplikasi baris dan URL).

Catatan materi kuliah 1: [Note 1](note/note-1.md)

## Note 2 — Text Preprocessing

1. Lakukan eksplorasi data terlebih dahulu, cari anomali (sebaran panjang teks
   per label, karakter non-ASCII, sisipan bahasa asing) sebelum membuang kolom
   atau fitur.
2. Buang angka dan tanda baca; angka tidak dihitung sebagai *term*. Artefak
   pembersihan (URL, lambang mata uang, token komposit, angka Romawi) ditangani
   dengan tabel keputusan berbasis bukti dari output.
3. Deteksi bahasa asing per kalimat dan per kata. Kata asing dipertahankan bila
   terjemahan berisiko mengubah konteks, dan keputusan pertahankan/tolak
   ditulis dalam tabel keputusan.
4. Bakukan kata tidak baku menjadi kata baku (slang preprocessing). Lindungi
   nama diri agar tidak ikut dinormalisasi.
5. Buang stopword bahasa Indonesia menggunakan daftar Sastrawi.
6. Stemming kata ke bentuk dasar menggunakan Sastrawi.
7. Ekstrak seluruh kata unik dokumen menggunakan library `sklearn`.
8. Representasikan setiap dokumen berita dalam vektor **TF-IDF** sebagai
   dataset siap model, dengan tabel bobot yang memperlihatkan term lawan
   dokumen.
9. Kurangi dimensi TF-IDF dengan **PCA**; hitung explained variance kumulatif
   dan target dimensi di bawah 500.
10. Lakukan **POS tagging** untuk melabeli kategori kata. Posisinya sebelum
    stopword removal agar kata fungsi tetap menjadi konteks, dan hasil anotasi
    tidak mengubah representasi final (TF-IDF).

Catatan materi kuliah 2: [Note 2](note/note-2.md)

## Note 3 — Data Classification

1. Import data.
2. Kurangi dimensi dengan PCA.
3. Klasifikasi menggunakan Naive Bayes / KNN.
4. Evaluasi model dengan test and score.

Catatan materi kuliah 3: [Note 3](note/note-3.md)

## Note 4 — Word Embedding

1. Bentuk kumpulan kata dari kumpulan kalimat minimal 3.
2. Representasikan 3 kalimat itu menjadi vektor dengan skip-gram.
3. Bangun vektor skip-gram memakai jaringan syaraf tiruan (Gensim).
4. Klasifikasi berita dari vektor skip-gram dengan Naive Bayes.
5. Tanpa reduksi dimensi.
6. 3 kalimat atau 3 berita.
7. Dengan dan without stopword.
8. Dengan dan without tanda baca.
9. Dengan dan without slang.
10. Dengan dan without stemming.

Catatan materi kuliah 4: [Note 4](note/note-4.md)

## Note 5 — Model Deployment

1. Bandingkan lengan **skip-gram** dengan **TF-IDF**. *Curse of dimensionality*
   membuat model semakin sulit belajar semakin bertambah fiturnya, jadi
   dibuktikan dulu apakah skip-gram mengungguli tf-idf.
2. Gunakan *grid search hyperparameter tuning* untuk memperoleh hasil terbaik.
3. Simpan model skip-gram dan naive bayes dalam bentuk artefak (`pkl`) untuk
   dipakai aplikasi klasifikasi berita.
4. Buat aplikasi klasifikasi berita: pengguna menempelkan **link website**, isi
   halaman diambil dengan **trafilatura** tanpa perlu mengetahui struktur HTML,
   lalu diproses oleh pipeline yang sama dengan data latih.
5. Model menentukan apakah berita yang dimasukkan tergolong **sport** atau
   **finance**.
6. Deploy aplikasi di **Hugging Face Space** atau platform lain (Streamlit,
   dan lainnya).

Catatan materi kuliah 5: [Note 5](note/note-5.md)

## Note 6 — Web Structure Mining

1. Bangun representasi graf web menggunakan model tidak berarah (*undirected*)
   dan model berarah (*directed*) menggunakan library `networkx`.
2. Bentuk matriks ketetanggaan (*adjacency matrix*), uji pembuktian simetri
   matriks ($A = A^T$ pada graf tidak berarah vs $A \neq A^T$ pada graf
   berarah), serta petakan jumlahan baris (*out-degree*) dan kolom (*in-degree*).
3. Hitung metrik derajat lokal dan sebaran distribusi derajat $P(k)$ untuk
   menganalisis konsentrasi simpul hub dan otoritas.
4. Hitung metrik makro jaringan: koefisien klaster rata-rata (*clustering
   coefficient*), kepadatan graf (*graph density*), lintasan terpendek
   rata-rata, serta diameter jaringan.
5. Karakterisasi struktur graf untuk mengonfirmasi sifat dunia kecil
   (*small-world*) dan hierarki *hub-authority* yang menjadi dasar perankingan
   web.

Catatan materi kuliah 6: [Note 6](note/note-6.md)

## Note 7 — PageRank Algorithm

1. Bangun representasi graf berarah (*directed graph*) dari jaringan website resmi Universitas Trunojoyo Madura (`*.trunojoyo.ac.id`) menggunakan perayapan etis.
2. Visualisasikan topologi graf berarah dengan penataan simpul dan orientasi panah yang jelas.
3. Bentuk matriks ketetanggaan (*adjacency matrix*) dan matriks probabilitas transisi stokastik kolom ($M$) beserta penanganan simpul buntu (*dead ends*).
4. Hitung skor PageRank secara iteratif melalui metode *power iteration* manual dengan faktor redaman (*damping factor* $\alpha = 0{,}85$).
5. Hitung skor PageRank menggunakan fungsi bawaan `networkx.pagerank` untuk memvalidasi ketelitian numerik dan konvergensi.
6. Analisis perbandingan peringkat otoritas antar-simpul berdasarkan distribusi tautan masuk (*in-degree*) dan tautan keluar (*out-degree*).
7. Bangun aplikasi web interaktif berbasis Streamlit dan visualisasi graf Pyvis yang siap di-deploy pada server warga laboratorium maupun server kampus.

Catatan materi kuliah 7: [Note 7](note/note-7.md)

## Note 8 — Citation Analysis

1. Kumpulkan korpus makalah ilmiah melalui *crawling* basis data literatur sesuai kueri riset yang ditentukan.
2. Ekstrak daftar referensi (*references* / bibliografi) dari masing-masing jurnal yang telah terkumpul.
3. Bangun representasi graf berarah hubungan antar-paper (*paper-to-paper citation graph*) dari hasil ekstraksi referensi tersebut.
4. Lakukan analisis kositasi (*co-citation analysis*) untuk mengidentifikasi pasangan jurnal yang sama-sama dirujuk oleh jurnal lain serta memetakan keterkaitan topiknya.
5. Lakukan analisis *bibliographic coupling* ($B = A A^T$), evaluasi *modularity*, penamaan tema klaster, uji sensitivitas ambang $(k, w)$, serta penyajian hasil melalui aplikasi web terkontainerisasi Docker.

Catatan materi kuliah 8: [Note 8](note/note-8.md)
