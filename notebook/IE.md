# Information Extraction

## Task 1 — Court Scraping

**Objective.** Collect metadata for at least 200 general criminal court decisions from a selected District Court (Pengadilan Negeri) in East Java.

**What to do.**
1. Select one District Court in East Java from the assigned list (PN Ngawi).
2. Collect decision listing URLs from the "Pidana Umum" directory using `getURLlist.ipynb`.
3. Extract decision detail metadata into structured format using `getMETAINFO.ipynb` for at least 200 unique decisions.
4. Export the metadata dataset (`IE-PN-Ngawi-230411100197.csv`) and document the execution in PDF format (`IE-Scraping-230411100197.pdf`).

**Process:** [Task 1](IE/01-Scraping-230411100197.ipynb)

## Task 2 — Entity Extraction

**Objective.** Apply rule-based Information Extraction to decision documents from Task 1.

**What to do.**
1. Study the rule-based IE code in the [class drive](https://drive.google.com/drive/folders/1g8vkKr7k1YlPsT25-vTaSGM9W4eYieEz?usp=drive_link).
2. Run and verify the provided code works end-to-end.
3. Convert decision PDFs from Task 1 to TXT format.
4. Run rule-based extraction to extract the target entities from each decision.
5. Do this for at least **5** decisions.

**Process:** [Task 2](IE/02-RuleBased-IE-230411100197.ipynb)

## Task 3 — Machine Learning

**Objective.** Apply Machine Learning-based Information Extraction to decision documents.

**What to do.**
1. Study ML code from ML1 and ML2 in the [class drive](https://drive.google.com/drive/folders/16GKudbRKcmUgMpRpaKVKUk1sSGyT9P1n?usp=drive_link) (ML1 uses word/POS/Prev/Next features, ML2 adds word shape features).
2. Run both ML1 and ML2 to verify they produce output.
3. Create a dataset in the required format using decisions from your chosen PN (from Task 1).
4. Modify either ML1 or ML2 to run on your own dataset. You may add features/modifications if needed.
5. Run ML-based extraction to get the target entities.

**Process:** [Task 3](IE/03-MachineLearning-IE-230411100197.ipynb)

## Task 4 — Dataset Annotation

**Objective.** Build an annotated dataset for sequence labeling (IOB) from court decisions.

**What to do.**
1. Take **200** general criminal decisions from the PN chosen in Task 1.
2. Annotate **12 entities** for each decision following the **IOB** schema (`VERN`, `DEFN`, `CRIA`, `ARTV`, `PENA`, `PUNI`, `TIMV`, `JUDP`, `JUDG`, `REGI`, `PROS`, `ADVO`).
3. Have the dataset checked by **at least 2** members of the assigned group.
4. Prepare the annotated dataset file (`PN-NGW-230411100197.csv`) with standard columns `doc,sentence,word,prev,next,tag` and group audit note (`PN-NGW-230411100197.txt`).

**Process:** [Task 4](IE/04-Dataset-230411100197.ipynb)

## Task 5 — Deep Learning

**Objective.** Apply Deep Learning-based Information Extraction to court decision documents.

**What to do.**
1. Study Deep Learning IE code provided in the class drive (DL1 uses standard embeddings; DL2 uses CBOW Word2Vec representations).
2. Run baseline trials for both DL1 and DL2 to verify end-to-end execution and export verification PDFs (`IE-coba-DL1-230411100197.pdf` and `IE-coba-DL2-230411100197.pdf`).
3. Prepare the sequence dataset format using annotated decisions from Task 4 (`PN-NGW-230411100197.csv`).
4. Implement a comparative Bi-LSTM pipeline evaluating both trainable dense embeddings and pretrained Continuous Bag-of-Words (CBOW) representations on the PN Ngawi corpus.
5. Mitigate extreme tag class imbalance (96.8% `O` tokens) using masked cross-entropy loss with calibrated class weighting.
6. Extract target legal entities from court decision texts and export the documented pipeline to PDF (`IE-modif-DL-230411100197.pdf`).

**Process:** [Task 5](IE/05-DeepLearning-IE-230411100197.ipynb)


## Task 6 — Transformer

**Objective.** Apply Transformer-based Information Extraction to court decision documents.

**What to do.**
1. Study Transformer IE code provided in the class drive across 4 distinct architectures (BERT-Cahya, IndoBERT, RoBERTa-Cahya, and XLM-RoBERTa).
2. Execute baseline verification trials on the provided corpus and export the consolidated trial report (`IE-coba-BERT-230411100197.pdf`).
3. Construct a clean sequence dataset formatted for Transformer architectures using criminal court decisions from PN Ngawi (`PN-NGW-BERT-SUBSET-1200.csv`).
4. Resolve the legacy label `'nan'` defect, restoring the classification space to the canonical 25 IOB classes (12 legal entities + `O`).
5. Conduct an optimization ablation study empirically evaluating vanilla SGD ($LR = 5 \times 10^{-3}$) against AdamW ($LR = 2 \times 10^{-5}$) with decoupled weight decay.
6. Benchmark the 4 Transformer architectures with subword label alignment (`-100` masking) and dual evaluation (Token Accuracy and True Entity Macro F1-Score).
7. Implement structured legal entity extraction (`extract_court_entities`) demonstrating real-world inference and export the documented pipeline to PDF (`IE-modif-BERT-230411100197.pdf`).

**Process:** [Task 6](IE/06-Transformer-IE-230411100197.ipynb)


## UAS — Relational Extraction

**Objective.** Reproduce and modify the ACL-IJCNLP 2021 PRGC relational triple extraction framework on local GPU hardware.

**What to do.**
1. Survey competitive NLP literature across NER, RE, EE, and CR, selecting ACL-IJCNLP 2021 PRGC (`hy-struggle/PRGC`) and compiling an 11-model SOTA comparison table.
2. Duplicate the official PRGC pipeline on the **WebNLG\*** benchmark (5,019 train / 703 test sentences, 171 relations) on local NVIDIA GeForce GTX 1650 (8 epochs, achieving Precision 87.29%, Recall 90.32%, F1 88.78%), and export `UAS-Code-230411100197.pdf`.
3. Modify the framework across parameters/architecture (`emb_fusion=sum` yielding 85.36% F1), comparative dataset (`WebNLG` full-span 216 relations yielding 78.30% F1), real checkpoint ablation (`w/o PRJ` 9.01%, `w/o GCM` 77.04%), and real threshold sensitivity sweep ($\theta_{rel}=0.3$ peaking at 89.20% F1).
4. Add granular overlapping-triple diagnostics (`Normal`, `EPO`, `SEO`, `SOO` and $N=1\text{--}5+$) plus end-to-end free-text inference (`predict_triples`), exporting `UAS-Modif-230411100197.pdf`.
5. Produce the academic summary report (`UAS-Summary-230411100197.docx` and `.pdf`) covering points a–n with verified IEEE citations.

**Process:** [Task UAS Code](IE/07-UAS-Code-PRGC-230411100197.ipynb) | [Task UAS Modif](IE/07-UAS-Modif-PRGC-230411100197.ipynb)

