# PPW — Web Search & Mining

A practical course project on **Information Retrieval / Web Search & Mining**.
This repository contains a web crawler for [detik.com](https://www.detik.com),
the resulting Indonesian news dataset (200 articles), and a Jupyter Book that
documents the full web mining pipeline (crawling, preparation, modeling, and
deployment) following the CRISP-DM methodology.

All web scraping is done with **`trafilatura`** following polite-crawling
practices.

## Table of Contents

- [Overview](#overview)
- [Dataset](#dataset)
- [Project Structure](#project-structure)
- [Prerequisites](#prerequisites)
- [Setup](#setup)
- [Usage](#usage)
- [Re-crawling (optional)](#re-crawling-optional)
- [Crawling Ethics](#crawling-ethics)
- [Code Conventions](#code-conventions)
- [License](#license)

## Overview

The goal of this course project is to practice the complete web search and
mining pipeline:

1. **Crawling** — collect news article URLs from the official detik.com sitemap
   and extract clean article text.
2. **Data cleaning** — build a structured tabular dataset with a defined schema.
3. **Preprocessing and indexing** — TF-IDF features and sport/finance
   classification are covered in the course notebooks; clustering and text
   mining remain upcoming (libraries already pinned in `requirements.txt`).

The Jupyter Book is built from `notebook/` and published to GitHub Pages:
<https://rhindottire.github.io/PPW/>.

## Dataset

`data/Web-Mining/crawling_detik.csv` / `data/Web-Mining/crawling_detik.json`
contain **200 Indonesian news articles** crawled from detik.com: 100 `sport`
(ids 1–100) and 100 `finance` (ids 101–200). Each row has the schema `id`,
`isi_berita` (article text extracted with `trafilatura`), `label`
(`sport` / `finance`), and `url`.

## Project Structure

```
.
├── AGENTS.md              # Project instructions for AI agents / collaborators
├── notebook/              # Jupyter Book source (published to GitHub Pages)
│   ├── note/ book/        # PPW coursework notes and deliverables
│   ├── CRISP-DM/          # CRISP-DM stage notebooks
│   ├── IE/ ML/            # Information Extraction / Machine Learning coursework
├── data/Web-Mining/       # Crawl results (csv + json) & TF-IDF artifacts
├── data/IE/               # Own IE deliverable data — local only, never committed
├── resource/              # Shared non-PPW course material
│   ├── Web-Mining/        # Course lecture/assignment slides (.ppt/.pptx + .md)
│   └── IE/                # Lecturer-provided IE/NER sub-project + notes
├── img/                   # Book logo shared by published pages
├── scripts/               # Standalone crawling script + Orange pipeline
├── .github/workflows/     # CI that builds and deploys the book
├── deploy/                # Interactive FastAPI web workbenches (Note 7 & Note 8)
├── Dockerfile             # Container build for Note 8 Bibliometric Workbench
├── docker-compose.yml     # Runs bibliometric-app on host port 9015 -> container 8000
├── requirements.txt       # Slim container runtime dependencies (FastAPI, NetworkX, pypdf)
├── requirements-full.txt  # Complete Python environment for notebooks & Jupyter Book
└── LICENSE
```

The book publishes five chapters: coursework notes (`note/`), coursework
deliverables (`book/`), the CRISP-DM stage notebooks, the Information Extraction
chapter (`IE/`), and the Machine Learning chapter (`ML/`).

`data/IE/` holds the data behind the IE deliverable. It stays out of version
control on purpose: court decisions name the parties involved, so the row-level
CSV and the raw page snapshots never leave the machine. The IE notebook replays
those local snapshots, which means a fresh clone can read the published outputs
but cannot re-run the scraping stage.

## Prerequisites

- Python **3.14.7**
- A virtual environment (see below)
- Jupyter kernel **`enWebmining`** (course requirement)

## Setup

```bash
# 1. Create and activate the virtual environment
python3 -m venv .venv
source .venv/bin/activate

# 2. Install full notebook/ML dependencies (root requirements.txt is slim for Docker)
pip install -r requirements-full.txt

# 2b. (Task 4 only) install gensim — no cp314 wheel on PyPI
python scripts/install_gensim.py

# 2c. Enable the git pre-commit static checks (ruff + pyright)
git config core.hooksPath .githooks

# 3. Register the Jupyter kernel (course requirement)
python -m ipykernel install --user --name=enwebmining --display-name="enWebmining"

# 4. Launch JupyterLab
jupyter lab
```

> **Note:** The notebooks must run with the `enWebmining` kernel. If it does
> not appear in the kernel list, re-run step 3.

Orange Data Mining is **not** part of the main environment: Orange 3.40 has no
wheel for Python 3.14. The Task 3 canvas re-run lives in its own environment
(`.venv-orange`, Python 3.12) and runs headless:

```bash
.venv-orange/bin/python scripts/orange-task3/run_pipeline.py
```

## Usage

1. Open the notebooks under `notebook/` (e.g. `notebook/CRISP-DM/EDA.ipynb` or
   `notebook/book/book-1.ipynb`) and select the kernel **`enWebmining`**.
2. The stored crawl results are loaded from `data/Web-Mining/`; the notebooks
   validate the required columns, label balance, and data quality without
   re-crawling.

To run the **Note 8 Bibliometric Workbench** (S2ST & Low-Resource MT citation,
co-citation, bibliographic coupling, and live PDF reference extractor) via
Docker:

```bash
docker compose up -d --build
# Open http://localhost:9015 (API docs: /health, /api/overview, /api/network)
```

## Re-crawling (optional)

Only run this if you explicitly want to re-collect the data (stable internet
required, ~200 requests over several minutes):

```bash
source .venv/bin/activate
python scripts/run_crawl.py
```

Data is already available in `data/Web-Mining/crawling_detik.csv` — do **not**
re-crawl unless asked.

To build the Jupyter Book locally:

```bash
source .venv/bin/activate
jupyter-book build notebook/
```

## Crawling Ethics

- detik.com allows crawling (`User-agent: * Allow: /`).
- Use the official **sitemap** (`sitemap.xml` / `sitemap_news.xml`) to discover
  URLs instead of scraping the site index.
- Always send a **polite User-Agent** and keep a **delay of at least 1 second**
  between requests.
- Content is used solely for educational purposes / this course assignment.

## Code Conventions

- **Python pipelines** for all crawling, NLP, citation analysis, and backend APIs
  (the deployment web UIs under `deploy/` use plain vanilla HTML/CSS/JS).
- Use `trafilatura` for main web content extraction (not `requests` + `bs4`
  alone).
- DataFrame output format: columns `id`, `isi_berita`, `label`, `url`.
- Always use `with_metadata=True` or `include_comments=False` when calling
  `trafilatura.extract`.
- Never delete existing crawl data without permission.
- Jupyter kernel must be `enWebmining` (not the default `python3`).
- Include crawling ethics section in every notebook.

## License

[MIT](LICENSE) © 2026 rhindottire
