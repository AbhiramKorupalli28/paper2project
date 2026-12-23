"""Download and inspect M2L-Lab/Novelty-Reviewer-Dataset & allenai/novelty-judge-bench."""
from __future__ import annotations

import json
import httpx
import pandas as pd
from pathlib import Path

BASE = Path(__file__).resolve().parents[1] / "datasets" / "novelty_raw"
BASE.mkdir(parents=True, exist_ok=True)

# 1. Inspect M2L-Lab/Novelty-Reviewer-Dataset stats + README
stats_url = "https://huggingface.co/datasets/M2L-Lab/Novelty-Reviewer-Dataset/resolve/main/stats.json"
r = httpx.get(stats_url, follow_redirects=True, timeout=20)
print("=== M2L stats.json (status", r.status_code, ") ===")
print(r.text[:1500])

readme_url = "https://huggingface.co/datasets/M2L-Lab/Novelty-Reviewer-Dataset/resolve/main/README.md"
rr = httpx.get(readme_url, follow_redirects=True, timeout=20)
print("\n=== M2L README.md (head) ===")
print(rr.text[:2200])

# 2. Download M2L test shard + allenai pointwise parquet to inspect schemas
m2l_test = BASE / "m2l_test_0.parquet"
if not m2l_test.exists():
    print("\nDownloading M2L test-00000-of-00002.parquet...")
    with httpx.stream(
        "GET",
        "https://huggingface.co/datasets/M2L-Lab/Novelty-Reviewer-Dataset/resolve/main/data/test-00000-of-00002.parquet",
        follow_redirects=True,
        timeout=60,
    ) as resp:
        resp.raise_for_status()
        with open(m2l_test, "wb") as f:
            for chunk in resp.iter_bytes():
                f.write(chunk)

df_m2l = pd.read_parquet(m2l_test)
print("\n=== M2L test shard 0 ===")
print("Shape:", df_m2l.shape)
print("Columns:", list(df_m2l.columns))
for col in df_m2l.columns:
    val = str(df_m2l[col].iloc[0])[:160].replace("\n", " ")
    print(f"  {col}: ({df_m2l[col].dtype}, nulls={df_m2l[col].isna().sum()}) sample={val}")

# 3. Also inspect allenai/novelty-judge-bench human-only_pointwise.parquet
ai_pt = BASE / "allenai_human_pointwise.parquet"
if not ai_pt.exists():
    print("\nDownloading allenai human-only_pointwise.parquet...")
    r_ai = httpx.get(
        "https://huggingface.co/datasets/allenai/novelty-judge-bench/resolve/main/data/human-only_pointwise.parquet",
        follow_redirects=True,
        timeout=30,
    )
    r_ai.raise_for_status()
    ai_pt.write_bytes(r_ai.content)

df_ai = pd.read_parquet(ai_pt)
print("\n=== allenai human-only_pointwise ===")
print("Shape:", df_ai.shape)
print("Columns:", list(df_ai.columns))
for col in df_ai.columns:
    val = str(df_ai[col].iloc[0])[:160].replace("\n", " ")
    print(f"  {col}: ({df_ai[col].dtype}, nulls={df_ai[col].isna().sum()}) sample={val}")
