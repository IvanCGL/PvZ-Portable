import argparse
import json
from . import Knowledge, STATUS


def main():
    parser = argparse.ArgumentParser(description="Query the offline pool knowledge base")
    for key in ("subject", "id", "category", "mode"):
        parser.add_argument("--" + key)
    parser.add_argument("--status", choices=STATUS)
    parser.add_argument("--json", action="store_true")
    args = vars(parser.parse_args())
    structured = args.pop("json")
    kb = Knowledge()
    results = kb.query(**args)
    if structured:
        print(json.dumps(dict(version=kb.manifest["version"], entries=results), ensure_ascii=False))
        return
    for e in results:
        detail = (e["when"] + " → " + e["effect"] if "effect" in e
                  else json.dumps(e["values"], ensure_ascii=False))
        print(e["id"], e["status"], detail, e.get("limit", ""))


if __name__ == "__main__":
    main()
