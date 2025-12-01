import os
import sys
import csv

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if ROOT not in sys.path:
    sys.path.append(ROOT)

from app.config_loader import _project_root


def main():
    root = _project_root()
    eval_path = os.path.join(root, "data", "processed", "eval_results.csv")
    registry_path = os.path.join(root, "registry", "production_model.txt")

    if not os.path.exists(eval_path):
        print("[register_model] ERROR: eval_results.csv not found. Run evaluate_policy.py first.")
        return

    best_model = None
    best_score = None

    with open(eval_path, "r") as f:
        reader = csv.DictReader(f)
        for row in reader:
            model_file = row["model_file"]
            avg_q = float(row["expected_avg_queue"])
            if best_score is None or avg_q < best_score:
                best_score = avg_q
                best_model = model_file

    if best_model is None:
        print("[register_model] ERROR: no models in eval_results.csv.")
        return

    with open(registry_path, "w") as f:
        f.write(best_model.strip())

    print(f"[register_model] Selected {best_model} as production model (expected_avg_queue={best_score:.2f})")
    print(f"[register_model] Updated registry → {registry_path}")


if __name__ == "__main__":
    main()
