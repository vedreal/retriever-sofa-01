#!/usr/bin/env python3
"""Local gate harness: stdlib only. Runs main.py twice, checks the PNG."""
import hashlib
import os
import struct
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))


def run_once(path):
    subprocess.run([sys.executable, "-P", "-s",
                    os.path.join(HERE, "main.py"), path],
                   check=True, capture_output=True, text=True, timeout=60)
    with open(path, "rb") as f:
        return f.read()


def main():
    with tempfile.TemporaryDirectory() as td:
        a = run_once(os.path.join(td, "a.png"))
        b = run_once(os.path.join(td, "b.png"))
    assert a[:8] == b"\x89PNG\r\n\x1a\n", "not a PNG"
    w, h = struct.unpack(">II", a[16:24])
    assert (w, h) == (1024, 1024), f"size {w}x{h}"
    assert len(a) <= 1024 * 1024, f"{len(a)} bytes over 1 MiB gate"
    assert a == b, "not deterministic"
    print(f"PASS 1024x1024 {len(a)} bytes sha256={hashlib.sha256(a).hexdigest()}")


if __name__ == "__main__":
    main()
