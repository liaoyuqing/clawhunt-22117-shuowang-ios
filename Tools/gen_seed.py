#!/usr/bin/env python3
"""Generate the synthetic YanXing seed fixture.

Every site, event, observer handle, account, ledger entry, draft and token is
invented by this script from the --seed value. The fixture contains no real
customer data, no real credential and no personal information. Output is
deterministic for a given seed so the verifier can regenerate it.
"""
import argparse
import hashlib
import json
import os
import random
import sys
from datetime import datetime, timedelta, timezone

SITES = [
    {"id": "site-beiling", "name": "北岭观测台", "region": "虚构省北岭", "altitude": 1380},
    {"id": "site-shuowang", "name": "朔望馆穹顶", "region": "虚构市朔望区", "altitude": 46},
    {"id": "site-canglan", "name": "沧澜湿地", "region": "虚构省沧澜", "altitude": 12},
    {"id": "site-qiya", "name": "栖鸦山垭", "region": "虚构省栖鸦", "altitude": 905},
]

EVENT_NAMES = [
    "月掩心宿二", "月掩角宿一", "月掩毕宿五", "月掩轩辕十四",
    "月掩北河三", "月掩织女一", "月掩河鼓二", "月掩天关",
    "月掩五车二", "月掩娄宿三", "月掩氐宿一", "月掩虚宿一",
]

DRAFT_TITLES = [
    "掩入前的云量复核", "出掩时刻三组对时", "导星镜重新平衡",
    "北岭东侧遮挡评估", "湿地湿度记录补记", "山垭风速记录",
    "穹顶开合记录", "观测员交接草稿", "相机电池清单",
    "目视极限星等草测", "掩星计时器校验", "下月排班草案",
]


def iso(dt):
    return dt.strftime("%Y-%m-%dT%H:%M:%SZ")


def build(seed):
    rng = random.Random(seed)
    base = datetime(2026, 1, 12, 11, 0, 0, tzinfo=timezone.utc)
    sites = [dict(s) for s in SITES]
    events = []
    for i, name in enumerate(EVENT_NAMES):
        events.append({
            "id": "evt-%02d" % (i + 1),
            "name": name,
            "date": iso(base + timedelta(days=3 * i)),
            "siteID": sites[i % len(sites)]["id"],
            "magnitude": round(0.3 + rng.random() * 1.4, 2),
            "kind": "occultation",
        })
    observers = ["值班员甲", "值班员乙", "值班员丙", "值班员丁"]
    observations = []
    for i in range(80):
        event = events[i % len(events)]
        observations.append({
            "id": "obs-%04d" % (i + 1),
            "eventID": event["id"],
            "siteID": event["siteID"],
            "observer": observers[i % len(observers)],
            "rating": 1 + (i * 7 + seed) % 5,
            "note": "%s 观测记录 #%02d：云量与遮挡情况已复核。" % (event["name"], i + 1),
            "observedAt": iso(base + timedelta(days=3 * (i % len(events)), minutes=37 * (i + 1))),
        })
    drafts = []
    for i in range(12):
        drafts.append({
            "id": "draft-%02d" % (i + 1),
            "title": DRAFT_TITLES[i],
            "body": "离线草稿 #%02d，待联网后归档。观测点：%s。" % (i + 1, sites[i % len(sites)]["name"]),
            "updatedAt": iso(base + timedelta(days=i, hours=2)),
        })
    accounts = [
        {"handle": "duty-%02d" % (i + 1), "email": "duty-%02d@shuowang.example" % (i + 1),
         "role": ["值班员", "复核员", "馆员", "讲解员"][i]}
        for i in range(4)
    ]
    token = "SYNTHETIC-SESSION-%08x" % (rng.getrandbits(32),)
    return {
        "seed": seed,
        "generatedBy": "Tools/gen_seed.py",
        "synthetic": True,
        "sites": sites,
        "events": events,
        "observations": observations,
        "drafts": drafts,
        "accounts": accounts,
        "keychain": {
            "service": "cn.shuowang.yanxing.session",
            "account": "duty-01",
            "accessGroup": "SWK7A2M9Q4.cn.shuowang.yanxing",
            "token": token,
        },
        "legacyStore": {
            "appGroup": "group.cn.shuowang.yanxing",
            "storeVersion": "2.3.0",
            "observationsUseNoteField": True,
        },
        "sessions": {"total": 400, "upgradeFrom23": 120, "newInstall": 280},
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=int, default=13104)
    parser.add_argument("--out", default=None)
    args = parser.parse_args(argv)
    here = os.path.dirname(os.path.abspath(__file__))
    default_out = os.path.join(os.path.dirname(here), "FlightDeck", "fixtures", "seed-%d.json" % args.seed)
    out = args.out or default_out
    data = build(args.seed)
    text = json.dumps(data, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    with open(out, "w", encoding="utf-8", newline="\n") as handle:
        handle.write(text)
    digest = hashlib.sha256(text.encode("utf-8")).hexdigest()
    print("SEED_OK seed=%d sites=%d events=%d observations=%d drafts=%d accounts=%d sha256=%s" % (
        args.seed, len(data["sites"]), len(data["events"]), len(data["observations"]),
        len(data["drafts"]), len(data["accounts"]), digest))
    return 0


if __name__ == "__main__":
    sys.exit(main())
