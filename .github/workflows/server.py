#!/usr/bin/env python3

import argparse
import json

parser = argparse.ArgumentParser()
parser.add_argument("--source", nargs="+", required=True)
parser.add_argument("--target", nargs="+", required=True)

args = parser.parse_args()

result = []
seen = set()

for t in args.target:
    prefix = "/".join(t.split("/")[:2])

    for s in args.source:
        parts = s.split("/")

        if len(parts) < 3 or "/".join(parts[:2]) != prefix:
            continue

        if t.endswith("/all") or s == t:
            if s not in seen:
                seen.add(s)
                result.append({
                    "path": prefix,
                    "role": "/".join(parts[2:])
                })

print("targets={0}".format(json.dumps(result)))