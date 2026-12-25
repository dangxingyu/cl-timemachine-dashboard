"""Slim data for the landing page: per track, the ranked runs and two per-period curves.

Reads data.json (all verified v0 receipts) and writes site-data.json.
"""
import json
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
d = json.loads((ROOT / "data.json").read_text())
NAMES = {
    "naive": "Naive online", "ewc": "EWC", "replay": "Uniform replay", "log_replay": "Recency replay",
    "ema_replay": "EMA + replay", "ema_log_replay": "EMA + recency replay",
    "ema_size_log_replay": "Volume + recency replay + EMA", "ema_adaptive_replay": "Adaptive replay + EMA",
}
SIZE = {"small": "88M", "medium": "308M", "large": "560M"}
out = {"generated_at": d["generated_at"], "dataset_sha256": d["runs"][0]["dataset_sha256"], "tracks": {}}
for tg in ("weekly", "daily", "annual"):
    runs = sorted((r for r in d["runs"] if r["track_group"] == tg), key=lambda r: r["summary"]["mean_forward_bpb"])
    rows = []
    for i, r in enumerate(runs):
        h = r["hyperparams"]
        rows.append({
            "rank": i + 1, "method": NAMES.get(r["strategy"], r["strategy"]), "strategy": r["strategy"],
            "size": SIZE.get(r["model_preset"], r["model_preset"]), "bpb": r["summary"]["mean_forward_bpb"],
            "minutes": round(r["summary"]["train_wall_sec"] / 60, 1), "seed": r["seed"],
            "detail": ", ".join(x for x in [
                f"lr {h.get('anchor_lr'):g}",
                f"replay {h.get('replay_ratio'):g}" if h.get("replay_ratio") else "",
                f"EMA {h.get('ema_decay'):g}" if h.get("ema_decay") else "",
                f"{h.get('anchor_steps')} steps/period",
            ] if x),
            "run": r["run_name"],
        })
    best = runs[0]
    naive = next(r for r in runs if r["strategy"] == "naive" and r["model_preset"] == best["model_preset"])
    pa = best["pa"]
    n = len(pa["f"])
    if tg == "annual":
        labels = [str(y) for y in pa["y"]]
    elif tg == "weekly":
        s0, dt = pa["ep"]["s0"], pa["ep"]["dt"]
        labels = [datetime.fromtimestamp(s0 + i * dt, timezone.utc).strftime("%Y-%m-%d") for i in range(n)]
    else:
        t, labels = 0, []  # delta-encoded day ends (gaps where a day was skipped)
        for e in pa["ep"]:
            t += e
            labels.append(datetime.fromtimestamp(t, timezone.utc).strftime("%Y-%m-%d"))
    out["tracks"][tg] = {
        "runs": len(runs), "rows": rows, "labels": labels,
        "best": {"label": NAMES.get(best["strategy"]), "size": SIZE[best["model_preset"]], "f": pa["f"]},
        "naive": {"label": "Naive online", "size": SIZE[naive["model_preset"]], "f": naive["pa"]["f"], "bpb": naive["summary"]["mean_forward_bpb"]},
    }
(ROOT / "site-data.json").write_text(json.dumps(out, separators=(",", ":")))
print({k: (v["runs"], len(v["labels"]), v["labels"][:2], v["rows"][0]["bpb"], v["naive"]["bpb"]) for k, v in out["tracks"].items()})
