"""Pin the baseline independently of the Git index and local caches."""
import hashlib
from pathlib import Path

root = Path(__file__).resolve().parents[1]
expected = {p: h for h, p in (s.split(" ", 1) for s in
            (root / "study/upstream.tree").read_text().splitlines())}
found = {}
for p in (root / "robobuilder").rglob("*"):
    if not p.is_file() or "__pycache__" in p.parts:
        continue
    data = p.read_bytes()
    found[p.relative_to(root).as_posix()] = hashlib.sha1(
        f"blob {len(data)}\0".encode() + data).hexdigest()
if found != expected:
    raise SystemExit(f"Baseline drift: {sorted(set(found.items()) ^ set(expected.items()))[:5]}")
print(f"Verified {len(found)} baseline blobs")
