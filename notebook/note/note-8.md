# Citation Network Analysis

Analisis jaringan sitasi (*citation network analysis*) memodelkan hubungan keilmuan
antar-publikasi ilmiah dalam bentuk graf untuk menelusuri pengaruh akademik, alur
perkembangan gagasan, serta kedekatan topik di dalam suatu korpus literatur.

## Reference Extraction Pipeline

Tahap awal analisis jejaring literatur adalah mengekstrak daftar pustaka
(*references*) dari setiap artikel yang telah dikumpulkan. Ekstraksi dapat
dilakukan melalui dua jalur yang saling melengkapi:

- **Ekstraksi Berbasis Dokumen PDF** — Memisahkan bagian daftar pustaka
  (*References* atau *Bibliography*) dari teks PDF menggunakan pustaka pengurai
  PDF, lalu memecahnya menjadi entri rujukan (penulis, tahun, judul, jurnal, dan
  DOI) dengan aturan pola teks atau *parser* bibliografi.
- **Ekstraksi Berbasis Metadata API** — Mengambil daftar pengenal rujukan
  terstruktur (seperti `referenced_works` atau daftar DOI rujukan) langsung dari
  basis data ilmiah seperti OpenAlex, CrossRef, atau Semantic Scholar ketika
  berkas PDF penuh tidak tersedia akibat *paywall*.

## Paper Citation Graph

Kumpulan hasil ekstraksi referensi direpresentasikan sebagai graf berarah
(*directed graph*) $G = (V, E)$:

- **Simpul ($V$)** merepresentasikan makalah ilmiah (baik makalah inti di dalam
  korpus maupun makalah rujukan eksternal yang muncul di daftar pustaka).
- **Busur Berarah ($E$)** $(u, v) \in E$ menyatakan bahwa makalah $u$ merujuk
  (*cites*) makalah $v$.
- **Matriks Ketetanggaan ($A$)** berukuran $|V| \times |V|$ dengan $A_{uv} = 1$
  jika makalah $u$ mengutip makalah $v$, dan $0$ jika tidak. Pada matriks ini,
  jumlahan baris merepresentasikan jumlah referensi yang dikutip suatu makalah
  (*out-degree*), sedangkan jumlahan kolom merepresentasikan jumlah sitasi yang
  diterimanya (*in-degree*).

## Co-Citation Analysis

Analisis kositasi (*co-citation analysis*), yang diperkenalkan oleh Henry Small
(1973), mengukur kedekatan dua makalah berdasarkan seberapa sering keduanya
**sama-sama dirujuk oleh makalah lain**. Dua makalah $i$ dan $j$ memiliki relasi
kositasi apabila terdapat minimal satu makalah $k$ yang mengutip $i$ sekaligus
mengutip $j$ ($A_{ki} = 1$ dan $A_{kj} = 1$).

Secara aljabar matriks, bobot kositasi seluruh pasangan makalah dihitung melalui
perkalian matriks ketetanggaan:

$$C = A^T A, \qquad C_{ij} = \sum_{k \in V} A_{ki} A_{kj}$$

Nilai $C_{ij}$ membentuk graf tak berarah berbobot (*weighted undirected graph*)
dengan sifat utama:

- **Sifat Dinamis (*Prospective*)** — Bobot kositasi dapat terus bertambah
  seiring munculnya publikasi baru yang menyandingkan dua makalah tersebut.
- **Identifikasi Pilar Keilmuan** — Pasangan jurnal/makalah dengan nilai
  $C_{ij}$ tinggi menunjukkan bahwa kedua karya tersebut dipandang komunitas
  peneliti sebagai fondasi teori atau metode yang saling berpasangan.

## Bibliographic Coupling Contrast

*Co-citation* sering dibandingkan dengan *bibliographic coupling* ($B = A A^T$).
Jika *co-citation* melihat ke belakang dari sudut pandang makalah perujuk baru
(dua makalah dirujuk bersama oleh makalah ketiga), maka *bibliographic coupling*
mengukur dua makalah yang **sama-sama mengutip** daftar referensi yang identik
sehingga nilainya bersifat statis sejak kedua makalah diterbitkan.

## Network Metrics Interpretation

Pada graf sitasi maupun graf kositasi, karakterisasi jaringan dilakukan untuk
membaca struktur intelektual topik riset:

- **Sentralitas Derajat & Bobot Kositasi** — Menunjukkan makalah fondasional
  (*seminal papers*) yang paling sering dirujuk berpasangan.
- **Sentralitas Keperantaraan (*Betweenness*)** — Mengidentifikasi makalah
  jembatan yang menghubungkan dua sub-bidang atau pendekatan metodologi yang
  berbeda.
- **Deteksi Komunitas (*Louvain*)** — Mengelompokkan makalah yang memiliki
  kepadatan kositasi atau kopling tinggi ke dalam komunitas tema riset memakai
  algoritma optimasi *modularity* **Louvain** (*Blondel dkk., 2008*).

## Modularity & Threshold Sensitivity

Sesuai pedoman analisis bibliometrik berbasis graf untuk SLR, evaluasi struktur
jaringan dilengkapi oleh metrik kuantitatif tambahan:

- **Modularity ($Q$)** — Mengukur kekuatan pemisahan komunitas dengan membandingkan
  proporsi sisi intra-klaster terhadap probabilitas acak.
- **Klasifikasi Peran Karya** — Memilah karya *topical domain* (kontribusi substantif
  pada ranah target) dari karya *methodological general* (arsitektur umum seperti
  Transformer, BLEU, Adam, atau model ASR umum) agar interpretasi klaster akurat.
- **Penamaan Tema Klaster** — Memberi label tematik yang ringkas pada setiap klaster
  berdasarkan judul-judul paling sentral di dalamnya.
- **Uji Sensitivitas Ambang ($k, w, s$)** — Mengevaluasi stabilitas jumlah simpul,
  kepadatan, jumlah komunitas, *modularity*, dan pasangan inti teratas pada berbagai
  kombinasi ambang minimal sitasi ($k$), kositasi ($w$), dan kopling ($s$).
- **Statistik Deskriptif Korpus** — Mengamati tren tahun publikasi makalah korpus serta
  sebaran periode tahun referensi untuk membaca pergeseran ke riset mutakhir.
