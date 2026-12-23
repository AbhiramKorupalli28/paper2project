"""End-to-end verification of all 5 stages, FastAPI routes, SQLite persistence, and PDF export."""
from __future__ import annotations

import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_DIR))

from fastapi.testclient import TestClient
from main import app

client = TestClient(app)

print("1. Testing GET /api/health...")
r = client.get("/api/health")
assert r.status_code == 200, r.text
h = r.json()
print("   Corpus:", h["corpus"]["total_papers"], "papers")
print("   Vector index:", h["vector_index"])
print("   Novelty model:", h["novelty_model"])
print("   LLM status:", h["llm"]["provider"])

print("\n2. Testing GET /api/corpus/stats...")
r2 = client.get("/api/corpus/stats")
assert r2.status_code == 200
assert r2.json()["corpus"]["total_papers"] == 10000
print("   OK: 10,000 papers confirmed with quality report =", r2.json()["quality_report"] is not None)

print("\n3. Testing GET /api/experiments/summary...")
r3 = client.get("/api/experiments/summary")
assert r3.status_code == 200
exp = r3.json()
assert "retrieval_evaluation" in exp and "novelty_model_evaluation" in exp
print("   OK: Both retrieval & novelty evaluation JSONs loaded.")

print("\n4. Testing POST /api/pipeline/analyze (FULL 5-STAGE PIPELINE)...")
payload = {
    "title": "Hybrid Graph-Transformer Framework for Early Sepsis Risk Prediction",
    "idea_text": (
        "Hospital ICUs struggle with delayed sepsis detection due to noisy, irregularly sampled "
        "vital signs and lab measurements. This research aims to build an interpretable early "
        "sepsis prediction system that combines temporal transformers with patient similarity "
        "graph neural networks. The model will process EHR time series and clinical notes to "
        "output calibrated risk scores six hours before clinical onset, delivered through a "
        "real-time clinician alert dashboard with SHAP explanations."
    ),
    "alpha": 0.65,
    "initial_top_k": 30,
    "final_top_k": 10,
    "anchor_count": 3,
    "enable_live_apis": False,  # Test local 10K corpus + ChromaDB deterministically
}
r4 = client.post("/api/pipeline/analyze", json=payload)
assert r4.status_code == 200, f"Status {r4.status_code}: {r4.text}"
res = r4.json()
aid = res["analysis_id"]
print(f"   analysis_id: {aid}")
print(f"   Stage 1 mode: {res['decomposition']['generation_mode']} | domain: {res['decomposition']['domain_estimate']}")
print(f"   Stage 2B searched: {res['retrieval']['corpus_size_searched']} | top_papers: {len(res['retrieval']['top_papers'])}")
print(f"   Stage 3 anchors: {len(res['anchor_exploration']['anchor_papers'])} | discovered: {len(res['anchor_exploration']['discovered_papers'])} | cocit_pairs: {res['anchor_exploration']['cocitation_pairs_count']}")
pred = res["novelty_analysis"]["prediction"]
print(f"   Stage 4B prediction: {pred['predicted_label']} (score={pred['novelty_score']}/100, model={pred['model_name']})")
print(f"   Stage 4A citation_density: {res['novelty_analysis']['features']['citation_density']}")
print(f"   Stage 5 roadmap stages: {len(res['roadmap']['development_stages'])} | outcomes: {len(res['roadmap']['expected_outcomes'])}")
print("   Top 3 retrieved papers:")
for i, p in enumerate(res["anchor_exploration"]["final_ranked_papers"][:3], 1):
    print(f"     #{i} [{p['year']}] {p['title'][:75]} | sem={p['semantic_score']:.3f} cit={p['citation_score']:.3f} final={p['final_score']:.3f} ({p['origin']})")

print("\n5. Testing GET /api/analyses/{id} and PDF export...")
r5 = client.get(f"/api/analyses/{aid}")
assert r5.status_code == 200
r6 = client.get(f"/api/analyses/{aid}/report.pdf")
assert r6.status_code == 200
assert r6.headers["content-type"] == "application/pdf"
assert r6.content.startswith(b"%PDF")
print(f"   OK: Generated valid PDF report ({len(r6.content):,} bytes)!")
print("\nALL END-TO-END CHECKS PASSED!")
