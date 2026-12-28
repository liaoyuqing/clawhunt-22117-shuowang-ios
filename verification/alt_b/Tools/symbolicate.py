#!/usr/bin/env python3
"""Symbolicate a synthetic .ips crash report from dSYM bundles selected by UUID.

A dSYM only matches when the binary image UUID recorded in the report equals
the UUID stored in the dSYM bundle. Frames without a matching dSYM stay
<unknown> with an explicit reason; symbols are never borrowed from a
same-named dSYM of another build.
"""
import argparse
import json
import os
import sys


def norm(value):
    return (value or "").replace("-", "").strip().upper()


def load_dsyms(root):
    index = {}
    for dirpath, dirs, files in os.walk(root):
        dirs.sort()
        if "symbols.json" not in files:
            continue
        with open(os.path.join(dirpath, "symbols.json"), "r", encoding="utf-8") as handle:
            data = json.load(handle)
        key = norm(data.get("uuid"))
        if key:
            index[key] = data
    return index


def symbolicate(ips, dsyms):
    images = ips.get("usedImages") or []
    frames_out = []
    resolved = unknown = 0
    for ti, thread in enumerate(ips.get("threads") or []):
        for fi, frame in enumerate(thread.get("frames") or []):
            idx = frame.get("imageIndex", 0)
            image = images[idx] if isinstance(idx, int) and 0 <= idx < len(images) else {}
            uuid = norm(image.get("uuid"))
            offset = int(frame.get("imageOffset", 0))
            key = hex(offset)
            dsym = dsyms.get(uuid)
            if dsym is None:
                symbol, reason, unknown = "<unknown>", "missing_dsym_for_uuid", unknown + 1
            else:
                table = {str(k).lower(): v for k, v in (dsym.get("symbols") or {}).items()}
                value = table.get(key)
                if value is None:
                    symbol, reason, unknown = "<unknown>", "no_symbol_for_offset", unknown + 1
                else:
                    symbol, reason, resolved = value, None, resolved + 1
            frames_out.append({
                "thread": ti,
                "index": fi,
                "binary": image.get("name", "?"),
                "uuid": image.get("uuid", ""),
                "imageOffset": key,
                "address": hex(int(image.get("base", 0)) + offset),
                "symbol": symbol,
                "reason": reason,
            })
    return {"frames": frames_out, "summary": {"frames": len(frames_out), "resolved": resolved, "unknown": unknown}}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ips", required=True)
    parser.add_argument("--dsym-dir", required=True)
    parser.add_argument("--out", default=None)
    args = parser.parse_args(argv)
    with open(args.ips, "r", encoding="utf-8") as handle:
        ips = json.load(handle)
    result = symbolicate(ips, load_dsyms(args.dsym_dir))
    result["report"] = os.path.basename(args.ips)
    text = json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    if args.out:
        with open(args.out, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(text)
    sys.stdout.write(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
