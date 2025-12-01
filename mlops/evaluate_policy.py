import os
import sys
import csv
import json

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if ROOT not in sys.path:
    sys.path.append(ROOT)

from app.config_loader import _project_root


def load_model(path):
    with open(path, "r") as f:
        return json.load(f)


def base_stats_from_data(raw_path):
    """Reuse avg queue from traffic_log as baseline difficulty."""
    if not os.path.exists(raw_path):
        return {"avg_queue": 6.0}  # fallback

    queues = []
    with open(raw_path, "r") as f:
        reader = csv.DictReader(f)
        for row in reader:
            queues.append(int(row["queue_len"]))
    if not queues:
        return {"avg_queue": 6.0}

    avg_q = sum(queues) / len(queues)
    return {"avg_queue": avg_q}


def estimate_metrics(model_cfg, base_avg_q):
    """
    Fake but consistent evaluation:
    - Higher alpha_fairness + lower queue_threshold => slightly lower avg queue.
    - We just derive an approximate 'expected_avg_queue' and 'expected_wait'.
    """
    alpha = model_cfg.get("alpha_fairness", 0.3)
    q_th = model_cfg.get("queue_threshold", 5)

    # relative improvement factor (clipped)
    improvement = min(0.25, max(0.05, 0.10 + (alpha - 0.3) * 0.2))

    # if threshold is too low, can cause more switching → slightly worse
    if q_th <= 3:
        improvement *= 0.9

    expected_avg_queue = base_avg_q * (1.0 - improvement)
    expected_wait = expected_avg_queue * 2.0  # simple scaling

    return {
        "expected_avg_queue": expected_avg_queue,
        "expected_avg_wait": expected_wait,
    }


def main():
    root = _project_root()
    models_dir = os.path.join(root, "models")
    data_dir = os.path.join(root, "data")
    processed_dir = os.path.join(data_dir, "processed")
    os.makedirs(processed_dir, exist_ok=True)

    model_v1_path = os.path.join(models_dir, "model_v1.json")
    model_v2_path = os.path.join(models_dir, "model_v2.json")
    raw_path = os.path.join(root, "data", "raw", "traffic_log.csv")

    if not os.path.exists(model_v1_path) or not os.path.exists(model_v2_path):
        print("[evaluate_policy] ERROR: model_v1.json or model_v2.json missing.")
        return

    base_stats = base_stats_from_data(raw_path)
    base_avg_q = base_stats["avg_queue"]

    m1 = load_model(model_v1_path)
    m2 = load_model(model_v2_path)

    metrics1 = estimate_metrics(m1, base_avg_q)
    metrics2 = estimate_metrics(m2, base_avg_q)

    out_path = os.path.join(processed_dir, "eval_results.csv")

    with open(out_path, "w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["model_file", "version", "expected_avg_queue", "expected_avg_wait"])
        writer.writerow([
            "model_v1.json",
            m1.get("version", "v1"),
            f"{metrics1['expected_avg_queue']:.3f}",
            f"{metrics1['expected_avg_wait']:.3f}",
        ])
        writer.writerow([
            "model_v2.json",
            m2.get("version", "v2"),
            f"{metrics2['expected_avg_queue']:.3f}",
            f"{metrics2['expected_avg_wait']:.3f}",
        ])

    print(f"[evaluate_policy] Wrote evaluation results → {out_path}")
    print(f"  v1 expected_avg_queue = {metrics1['expected_avg_queue']:.2f}")
    print(f"  v2 expected_avg_queue = {metrics2['expected_avg_queue']:.2f}")


if __name__ == "__main__":
    main()
