"""Read-only Native Observer compatibility check. Never runs the binary."""
import argparse
import hashlib
import json
from pathlib import Path
import re

# Matched against archived manifest.compat and episode_start. Task043 additionally
# has a matching run/build native-v1 begin and a zero-loss end receipt.
VERIFIED = "cfa3f2ff4b4d28ab1c92db158b658612d25255e4933ceda0b6816b09b0269da2"
LEGACY = "e6773303cfdd8470d1db54086566e4cb75e383cd767cf0f3aa6ef5e834685ed9"
MARKERS = (b"PVZ_OBSERVER_FILE", b"PVZ_OBSERVER_RUN", b"native-v1")


def inspect_binary(path, requested):
    data = path.read_bytes()
    digest = hashlib.sha256(data).hexdigest()
    build = re.search(rb"\b\d+\.\d+\.\d+-\d+-g[0-9a-f]+\b", data)
    markers = all(m in data for m in MARKERS)
    status = "unverified"
    if digest == VERIFIED and markers:
        status = "verified_task043"
    elif digest == LEGACY:
        status = "unsupported_task045"
    return dict(path=str(path.resolve()), sha256=digest, build=build[0].decode() if build else None,
                markers=markers, observer=status, requested=requested,
                compatible=not requested or status=="verified_task043")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("binary", type=Path)
    parser.add_argument("--observer", action="store_true")
    args = parser.parse_args()
    report = inspect_binary(args.binary, args.observer)
    print(json.dumps(report, indent=2))
    raise SystemExit(0 if report["compatible"] else 2)
