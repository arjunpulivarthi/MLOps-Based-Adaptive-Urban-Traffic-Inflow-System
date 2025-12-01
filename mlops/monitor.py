import os
import sys
import csv
from collections import defaultdict

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if ROOT not in sys.path:
    sys.path.append(ROOT)

from app.config_loader import _project_root, load_model_config


def main():
    root = _project_root()
    raw_path = os.path.join(root, "data", "raw", "traffic_log.csv")

    cfg = load_model_config()
    print(f"[monitor] Production model: {cfg.get('version', 'unknown')}")
    print(f"[monitor] alpha_fairness={cfg.get('alpha_fairness')}, queue_threshold={cfg.get('queue_threshold')}")

    if not os.path.exists(raw_path):
        print("[monitor] No traffic_log.csv found. Run collect_data.py or hook simulator logging.")
        return

    # Aggregate avg queue per junction
    sum_q = defaultdict(int)
    count_q = defaultdict(int)

    with open(raw_path, "r") as f:
        reader = csv.DictReader(f)
        for row in reader:
            j = row["junction_id"]
            q = int(row["queue_len"])
            sum_q[j] += q
            count_q[j] += 1

    avg_per_j = []
    for j in sorted(sum_q.keys()):
        if count_q[j] > 0:
            avg_q = sum_q[j] / count_q[j]
        else:
            avg_q = 0.0
        avg_per_j.append((j, avg_q))

    avg_per_j.sort(key=lambda t: t[1], reverse=True)

    print("\n[monitor] Top congested junctions by avg queue:")
    for j, avg_q in avg_per_j[:5]:
        print(f"  {j} : avg_queue = {avg_q:.2f}")

    overall_avg = (sum(sum_q.values()) / sum(count_q.values())) if count_q else 0.0
    print(f"\n[monitor] Overall avg queue across all junctions = {overall_avg:.2f}")


if __name__ == "__main__":
    main()
