# Paper2Project: AI-Based Idea Novelty Predictor & Implementation Planner

An end-to-end, five-stage research application built from scratch that accepts an unstructured research idea, decomposes it into five structured components, retrieves real scholarly literature using hybrid semantic + bibliographic scoring, explores 1-hop anchor citation relationships, predicts relative research novelty using supervised machine learning (Random Forest / XGBoost), and generates a structured implementation roadmap with PDF report export.

> **Research Integrity Statement:** Paper2Project estimates *relative* research novelty against the retrieved scholarly literature and a supervised ML benchmark. It does not prove absolute scientific novelty, and it never fabricates papers, citations, labels, or experimental metrics.

---

## Five-Stage System Architecture

1. **Stage 1 — Research Idea Decomposition (LLM)**  
   Breaks an unstructured research idea into: Problem Statement (`P`), Objectives (`O`), Methodology (`M`), Technical Concepts (`T`), and Implementation Features (`F`).
2. **Stage 2A — Semantic Representation (Sentence-BERT)**  
   Generates normalized embeddings (`V_P`, `V_O`, `V_M`, `V_T`, `V_F`, `V_g`) using `sentence-transformers/all-MiniLM-L6-v2`, indexed in ChromaDB and a fast NumPy cosine matrix.
3. **Stage 2B — Hybrid Literature Retrieval**  
   Searches the local 10,000-paper OpenAlex corpus (with optional live OpenAlex / Semantic Scholar / arXiv API enrichment) and ranks candidates via:
   \[
   S_{\text{hybrid}} = \alpha \cdot S_{\text{sem}} + (1 - \alpha) \cdot S_{\text{cit}}
   \]
   where \(S_{\text{cit}} = 0.70 \cdot \text{norm}(\log(1 + \text{citations})) + 0.30 \cdot \text{recency\_score}\).
4. **Stage 3 — Anchor-Paper Exploration**  
   Identifies top anchor papers, executes 1-hop backward reference expansion and forward citation expansion (via OpenAlex), computes authentic co-citation / bibliographic-coupling overlap from shared `referenced_works`, and re-ranks candidates.
5. **Stage 4A & 4B — Feature Extraction & Supervised ML Novelty Predictor**  
   Extracts max and mean semantic similarities for `P, O, M, T, F` + overall similarity + citation density + publication-year statistics (identical pipeline for training & inference), then predicts novelty using a trained **Random Forest** or **XGBoost** classifier.
6. **Stage 5 — Implementation Roadmap Generator**  
   Synthesizes Research Gap Analysis, Suggested Research Approach, Technology Stack, System Components, Development Stages, and Expected Outcomes.

---

## Project Structure

```
paper2project/
├── backend/
│   ├── app/
│   │   ├── api/routes.py
│   │   ├── core/{config.py, database.py, logging_config.py}
│   │   ├── schemas/pipeline.py
│   │   ├── services/{llm_service, decomposer, embeddings, scholarly_clients,
│   │   │            retriever, anchor_explorer, feature_extractor,
│   │   │            novelty_predictor, roadmap_generator, report_service,
│   │   │            pipeline_service}.py
│   │   └── utils/text_utils.py
│   ├── scripts/
│   │   ├── collect_corpus.py          # OpenAlex corpus builder (10,000 target)
│   │   ├── build_embeddings.py        # Sentence-BERT + ChromaDB indexer
│   │   ├── prepare_novelty_dataset.py # Real novelty dataset downloader/auditor
│   │   ├── train_novelty_models.py    # Random Forest & XGBoost training/eval
│   │   └── evaluate_retrieval.py      # 15-query retrieval & ablation study
│   ├── datasets/
│   ├── embeddings/
│   ├── trained_models/
│   ├── experiments/
│   ├── main.py
│   └── requirements.txt
├── frontend/
│   └── src/
│       ├── components/
│       ├── context/
│       ├── pages/{HomePage, IdeaInputPage, DecompositionPage, RetrievalPage,
│       │          NoveltyPage, RoadmapPage, FinalReportPage}.jsx
│       └── services/api.js
├── research/
│   ├── dataset_documentation/
│   ├── evaluation/
│   └── experimental_results/
├── .env.example
└── .gitignore
```

---

## Local Setup (VS Code)

### 1. Environment Variables
Copy `.env.example` to `.env` and optionally configure an LLM provider:
- `GEMINI_API_KEY` (Google Gemini via `google-genai`)
- `OPENAI_API_KEY` (OpenAI API)
- Or run local **Ollama** (`OLLAMA_BASE_URL=http://localhost:11434`)

If no LLM key is configured, Stages 1 & 5 automatically fall back to a clearly labeled **deterministic extractive NLP / evidence-grounded template mode** so the full 5-stage pipeline remains functional and honest.

### 2. Backend Setup
```bash
cd paper2project/backend
pip install -r requirements.txt
uvicorn main:app --reload --port 8000
```
API docs: `http://127.0.0.1:8000/docs`

### 3. Reproducible Data & Experiment Scripts
```bash
# Collect scholarly corpus (target 2,500 per domain = 10,000 unique papers)
python scripts/collect_corpus.py --per-domain 2500

# Build Sentence-BERT embeddings + ChromaDB index
python scripts/build_embeddings.py --batch-size 128

# Prepare novelty benchmark & train/evaluate Random Forest vs XGBoost
python scripts/train_novelty_models.py

# Run 15-query retrieval evaluation & ablation study (Methods 1, 2, 3)
python scripts/evaluate_retrieval.py
```

### 4. Frontend Setup
```bash
cd paper2project/frontend
npm install
npm run dev
```
Open `http://localhost:5173` in your browser.
