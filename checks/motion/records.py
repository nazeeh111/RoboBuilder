"""Transport only generated numerical records. Raw video and logs never enter the bundle."""

from __future__ import annotations

import base64
import hashlib
import zlib

from forge.io import encode


def emit(tag, data):
    raw = encode(data)
    compressed = base64.b64encode(zlib.compress(raw, 9)).decode()
    for i in range(0, len(compressed), 3600):
        print("MOTION_ROW", tag, i // 3600, compressed[i : i + 3600], flush=True)
    print("MOTION_SHA", tag, len(raw), hashlib.sha256(raw).hexdigest(), flush=True)
