"""Inspect candidate public scientific novelty datasets on Hugging Face Hub."""
from __future__ import annotations

import httpx

CANDIDATES = [
    "M2L-Lab/Novelty-Reviewer-Dataset",
    "allenai/novelty-judge-bench",
    "allenai/peer_read",
]

for repo in CANDIDATES:
    print(f"\n=== {repo} ===")
    r = httpx.get(f"https://huggingface.co/api/datasets/{repo}", params={"blobs": "true"}, timeout=20)
    if r.status_code != 200:
        print(f"  HTTP {r.status_code}")
        continue
    info = r.json()
    tags = [t for t in info.get("tags", []) if any(k in t for k in ("license", "size", "task"))]
    print(f"  tags: {tags}")
    siblings = info.get("siblings", [])
    for s in siblings[:15]:
        sz = (s.get("size") or 0) / (1024 * 1024)
        print(f"  - {s.get('rfilename')} ({sz:.2f} MB)")
    if len(siblings) > 15:
        print(f"  ... ({len(siblings)} total files)")
