# OpenSource Pulse AI

> **AI-Powered Open Source Repository Intelligence Platform**

![Phase](https://img.shields.io/badge/Phase-0%20Foundation-blue)
![Python](https://img.shields.io/badge/Python-3.x-green)
![Streamlit](https://img.shields.io/badge/Dashboard-Streamlit-red)
![SQLite](https://img.shields.io/badge/Database-SQLite3-lightgrey)
![License](https://img.shields.io/badge/License-MIT-yellow)

---

## 📖 What is OpenSource Pulse AI?

**OpenSource Pulse AI** is an end-to-end Data Science and MLOps portfolio project that helps developers and organisations evaluate the long-term health and sustainability of open-source GitHub repositories.

Companies depend on thousands of open-source libraries. Choosing an inactive or abandoned repository leads to security risks, maintenance issues, and engineering costs.

This platform makes repository evaluation **data-driven, transparent, and explainable** — powered by a 2.9-million-repository dataset.

---

## ⚡ Quick Start

```bash
# 1. Clone the repository
git clone https://github.com/yourusername/OpenPulse.git
cd OpenPulse

# 2. Create and activate a virtual environment
python -m venv venv
venv\Scripts\activate          # Windows
# source venv/bin/activate     # macOS / Linux

# 3. Install dependencies
pip install -r requirements.txt

# 4. Add the raw dataset
# Place repository_data.csv in Data/Raw/

# 5. Build the database (run once — takes ~3 minutes)
python run_pipeline.py

# 6. Launch the dashboard
streamlit run app.py
```

Open `http://localhost:8501` in your browser.

---

## 🚀 Phase 0 — Foundation (Current)

This phase focuses entirely on building a solid data engineering foundation — no Machine Learning yet.

### What Phase 0 includes:

| Feature | Detail |
|---------|--------|
| ✅ CSV Loading | Full, sample, and chunked modes. Memory-safe for 2.9M rows. |
| ✅ Data Validation | Column checks, empty dataset detection |
| ✅ Data Cleaning | Missing values, duplicates, type correction, text normalisation |
| ✅ SQLite Database | Chunked insertion, 4 B-Tree indexes, 12 query functions |
| ✅ Rebuild Guard | Pipeline detects existing data — never silently duplicates |
| ✅ Post-Insert Verify | Row count verified against cleaned DataFrame after insertion |
| ✅ Streamlit Dashboard | 7-page interactive dashboard |
| ✅ Per-Module Logging | Separate log files per module + shared errors.log |
| ✅ Custom Exceptions | Rooted hierarchy for all project errors |
| ✅ Schema Constants | No magic strings — all column names are typed constants |
| ✅ Config-Driven | All paths, limits, and settings live in config/config.yaml |

---

## 📋 Dashboard Pages

| Page | Description |
|------|-------------|
| 🏠 Home | Project overview, tech stack, roadmap |
| 📋 Dataset Overview | Load and preview dataset sample |
| 📈 Analytics | 7 SQL-powered charts (languages, licences, trends) |
| 🔍 Repository Search | Search and filter 2.9M repositories |
| 🗄️ Database Explorer | Statistics, top-10 by stars/forks/language |
| ⚙️ Logs Viewer | View live log files from all modules |
| ℹ️ About | Tech stack, module breakdown, roadmap |

---

## 🛠️ Technology Stack

| Category | Technology |
|----------|-----------|
| Language | Python 3.x |
| Data Analysis | Pandas, NumPy |
| Visualisation | Matplotlib, Seaborn |
| Database | SQLite3 (MySQL-ready architecture) |
| Dashboard | Streamlit |
| Config | PyYAML |
| Logging | Python `logging` — 4 dedicated log files |
| Version Control | Git + GitHub |

---

## 📁 Project Structure

```
OpenPulse/
├── Data/
│   ├── Raw/                          # repository_data.csv (not committed — 271 MB)
│   ├── Processed/                    # cleaned CSV and SQLite DB (not committed)
│   └── External/
├── assets/
│   └── logo.png
├── config/
│   └── config.yaml                   # All paths, settings, and limits
├── docs/
│   └── screenshots/                  # Dashboard screenshots
├── logs/                             # Generated at runtime (not committed)
├── src/
│   ├── data/
│   │   ├── loader.py                 # CSV loading: full / sample / chunked
│   │   ├── validator.py              # Pre-cleaning validation
│   │   └── cleaner.py               # Cleaning pipeline (7 steps)
│   ├── database/
│   │   └── database.py              # SQLite layer — 12 query functions + indexes
│   ├── schemas/
│   │   └── repository_schema.py     # Column name constants — no magic strings
│   ├── dashboard/
│   │   ├── pages.py                 # 7 page render functions
│   │   └── dashboard_utils.py       # Plotting helpers + threaded CSV loader
│   └── utils/
│       ├── logger.py                # Per-module logger factory
│       └── exceptions.py            # Custom exception hierarchy
├── app.py                           # Streamlit entrypoint
├── run_pipeline.py                  # CLI: build the full database
├── requirements.txt                 # Pinned Python dependencies
└── README.md
```

---

## ⚙️ Configuration

All settings live in `config/config.yaml` — no hardcoded values in source code.

```yaml
database:
  rebuild_if_exists: false   # true = drop and rebuild if data exists
  search_limit: 100          # max rows returned by name search
  filter_limit: 200          # max rows returned by attribute filter

data:
  sample_size: 10000         # rows loaded for Dataset Overview preview
  chunk_size: 50000          # rows per SQLite insertion batch

logging:
  console_level: "INFO"      # console verbosity (DEBUG for development)
```

---

## ▶️ How to Run the Pipeline

```bash
python run_pipeline.py
```

The pipeline:
1. Loads the 2.9M-row CSV
2. Validates columns and detects empty data
3. Cleans data (fills missing, removes duplicates, normalises text, aligns schema)
4. Checks if the database already has data (exits safely if `rebuild_if_exists: false`)
5. Inserts all rows into SQLite in chunks of 50,000
6. Creates 4 B-Tree indexes for fast queries
7. Verifies the final row count matches the cleaned DataFrame

**Expected output:**
```
=================================================================
   OpenSource Pulse AI — Phase 0 Data Pipeline
=================================================================
...
=================================================================
   Pipeline Complete!
   Total rows in database : 2,917,951
   Row count verified     : ✅ PASS
   Active indexes         : 4
   Total time             : ~180 seconds
   Database saved to      : Data/Processed/openpulse.db
=================================================================
```

---

## 📸 Dashboard Screenshots

| Page | Screenshot |
|------|-----------| 
| 🏠 Home | ![Home](docs/screenshots/home.png) |
| 📋 Dataset Overview | ![Dataset Overview](docs/screenshots/dataset_overview.png) |
| 📈 Analytics | ![Analytics](docs/screenshots/analytics.png) |
| 🔍 Repository Search | ![Search](docs/screenshots/search.png) |
| 🗄️ Database Explorer | ![Database Explorer](docs/screenshots/database_explorer.png) |
| ⚙️ Logs Viewer | ![Logs Viewer](docs/screenshots/logs_viewer.png) |
| ℹ️ About | ![About](docs/screenshots/about.png) |

---

## 📊 Dataset

| Property | Value |
|----------|-------|
| File | `repository_data.csv` |
| Rows | ~2,917,951 repositories |
| Columns | 10 |
| Size | ~271 MB |

**Columns:** `name`, `stars_count`, `forks_count`, `watchers`, `pull_requests`, `primary_language`, `languages_used`, `commit_count`, `created_at`, `licence`

> **Note:** The raw dataset is not committed to this repository (271 MB exceeds GitHub's file size limit).
> Obtain `repository_data.csv` and place it in `Data/Raw/` before running the pipeline.

---

## 🗺️ Project Roadmap

| Phase | Focus | Status |
|-------|-------|--------|
| **Phase 0** | Foundation: Data Pipeline + SQLite + Streamlit | ✅ Complete |
| Phase 1 | Feature Engineering + MySQL Migration | ⏳ Planned |
| Phase 2 | Machine Learning (LightGBM / XGBoost) | ⏳ Planned |
| Phase 3 | SHAP Explainability + FastAPI REST Service | ⏳ Planned |
| Phase 4 | MLflow Experiment Tracking + Docker + AWS | ⏳ Planned |
| Phase 5 | Survival Analysis + NLP + Research | ⏳ Planned |

---

## 🤝 Contributing

This project is currently in active development as a portfolio project.
Contributions, suggestions, and feedback are welcome via GitHub Issues.

---

## 📄 License

This project is licensed under the MIT License.

---

*OpenSource Pulse AI — Built with Python, Pandas, SQLite3, and Streamlit*
