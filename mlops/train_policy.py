import os
import sys
import csv
import json
import statistics

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if ROOT not in sys.path:
    sys.path.append(ROOT)

from app.config_loader import _project_root, DEFAULT_MODEL_CONFIG


def load_traffic_data(path):
    data = []
    with open(path, "r") as f:
        reader = csv.DictReader(f)
        for row in reader:
            row["queue_len"] = int(row["queue_len"])
            data.append(row)
    return data


def compute_stats(data):
    queues = [r["queue_len"] for r in data]
    if not queues:
        return {
            "avg_queue": 0.0,
            "max_queue": 0,
        }
    return {
        "avg_queue": statistics.mean(queues),
        "max_queue": max(queues),
    }


def derive_model_config(stats):
    """
    Very simple 'training':
    - If avg_queue is high, increase fairness weight
    - queue_threshold roughly at avg_queue
    """
    avg_q = stats["avg_queue"]
    max_q = stats["max_queue"]

    if avg_q < 4:
        alpha = 0.25
    elif avg_q < 7:
        alpha = 0.35
    else:
        alpha = 0.5

    queue_threshold = max(3, round(avg_q))

    cfg = DEFAULT_MODEL_CONFIG.copy()
    cfg.update({
        "version": "v2",
        "description": "Trained from simulated baseline traffic data",
        "alpha_fairness": alpha,
        "queue_threshold": queue_threshold,
        "min_green": 4.0,
        "max_green": 10.0,
    })
    return cfg


def main():
    root = _project_root()
    raw_path = os.path.join(root, "data", "raw", "traffic_log.csv")
    models_dir = os.path.join(root, "models")
    os.makedirs(models_dir, exist_ok=True)

    if not os.path.exists(raw_path):
        print("[train_policy] ERROR: data/raw/traffic_log.csv not found. Run collect_data.py first.")
        return

    data = load_traffic_data(raw_path)
    stats = compute_stats(data)

    print(f"[train_policy] avg_queue={stats['avg_queue']:.2f}, max_queue={stats['max_queue']}")

    cfg = derive_model_config(stats)
    out_path = os.path.join(models_dir, "model_v2.json")

    with open(out_path, "w") as f:
        json.dump(cfg, f, indent=2)

    print(f"[train_policy] Saved trained model → {out_path}")


if __name__ == "__main__":
    main()
