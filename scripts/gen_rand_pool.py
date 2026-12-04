#!/usr/bin/env python3
"""
生成「伪服务端」随机池。

思路：GitHub Pages 只发静态文件，那就把随机的可能性预先铺成静态文件。
每个文件里放一条句子，文件名就是随机数。客户端 curl 时自己掷一个骰子
选文件名，服务端（CDN）只管发；观感与真接口一致。

池子布局：
  api/v1/rand/all/01.json .. 64.json         全集随机
  api/v1/rand/{a..l}/01.json .. 32.json      分类随机
  api/v1/rand/len/{L}/01.json .. 16.json     长度区间随机
  api/v1/rand/index.json                     池子元数据

用法：
  python3 scripts/gen_rand_pool.py                # 固定种子，结果可复现
  python3 scripts/gen_rand_pool.py --seed $(date +%s)   # 每次不同（Actions 用）
"""

import argparse
import json
import os
import random
import shutil
import zlib

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "api", "v1")
POOL = os.path.join(ROOT, "rand")

ALL_SLOTS = 64      # 全集池大小
CAT_SLOTS = 32      # 单分类池大小
LEN_SLOTS = 16      # 长度区间池大小

LEN_RANGES = [("0-16", 0, 16), ("17-32", 17, 32), ("33-255", 33, 255)]


def fnv1a32(text):
    """与 api/v1/yiyan.js 里的 hash() 完全一致，保证 id 不变。"""
    h = 2166136261
    for ch in text:
        h ^= ord(ch)
        h = (h * 16777619) & 0xFFFFFFFF
    return h


def to_item(row):
    text = row[0]
    return {
        "id": fnv1a32(text),
        "hitokoto": text,
        "type": row[3],
        "from": row[1] or "",
        "from_who": row[2] or None,
        "length": len(text),
    }


def fill(rows, slots, rng):
    """从 rows 里不重复地抽 slots 条；rows 不足时循环补。"""
    picked = []
    bag = []
    while len(picked) < slots:
        if not bag:
            bag = list(rows)
            rng.shuffle(bag)
        picked.append(bag.pop())
    return picked


def write_slot(path, item):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(item, f, ensure_ascii=False, separators=(",", ":"))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", default="yiyan")
    args = ap.parse_args()

    # 字符串种子转 int，用 crc32 而不是内置 hash（后者每个进程都不同）
    seed = int(args.seed) if args.seed.isdigit() else zlib.crc32(args.seed.encode())
    rng = random.Random(seed)

    allrows = json.load(open(os.path.join(ROOT, "all.json"), encoding="utf-8"))
    cats = json.load(open(os.path.join(ROOT, "index.json"), encoding="utf-8"))["categories"]

    if os.path.isdir(POOL):
        shutil.rmtree(POOL)

    meta = {
        "name": "yiyan-pseudo-server",
        "note": "静态随机池：每个文件是一条句子，文件名即随机槽位",
        "seed": str(args.seed),
        "pools": {},
    }

    # 1) 全集
    items = fill(allrows, ALL_SLOTS, rng)
    for i, row in enumerate(items, 1):
        write_slot(os.path.join(POOL, "all", f"{i:02d}.json"), to_item(row))
    meta["pools"]["all"] = {"slots": ALL_SLOTS, "pattern": "rand/all/{01..%02d}.json" % ALL_SLOTS}

    # 2) 分类
    for c in cats:
        key = c["key"]
        rows = json.load(open(os.path.join(ROOT, "sentences", f"{key}.json"), encoding="utf-8"))
        rows = [r + [key] for r in rows]
        picked = fill(rows, CAT_SLOTS, rng)
        for i, row in enumerate(picked, 1):
            write_slot(os.path.join(POOL, key, f"{i:02d}.json"), to_item(row))
        meta["pools"][key] = {
            "name": c["name"],
            "slots": CAT_SLOTS,
            "pattern": f"rand/{key}/{{01..%02d}}.json" % CAT_SLOTS,
        }

    # 3) 长度区间
    for label, lo, hi in LEN_RANGES:
        rows = [r for r in allrows if lo <= len(r[0]) <= hi]
        picked = fill(rows, LEN_SLOTS, rng)
        for i, row in enumerate(picked, 1):
            write_slot(os.path.join(POOL, "len", label, f"{i:02d}.json"), to_item(row))
        meta["pools"][f"len:{label}"] = {
            "range": [lo, hi],
            "matched": len(rows),
            "slots": LEN_SLOTS,
            "pattern": f"rand/len/{label}/{{01..%02d}}.json" % LEN_SLOTS,
        }

    with open(os.path.join(POOL, "index.json"), "w", encoding="utf-8") as f:
        json.dump(meta, f, ensure_ascii=False, indent=1)

    total = sum(1 for _ in (os.path.join(dp, fn) for dp, _, fns in os.walk(POOL) for fn in fns))
    size = sum(os.path.getsize(os.path.join(dp, fn)) for dp, _, fns in os.walk(POOL) for fn in fns)
    print(f"生成 {total} 个文件，共 {size / 1024:.1f} KB，seed={args.seed}")


if __name__ == "__main__":
    main()
