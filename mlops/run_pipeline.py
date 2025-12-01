import os
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if ROOT not in sys.path:
    sys.path.append(ROOT)

from mlops import collect_data, train_policy, evaluate_policy, register_model


def main():
    print("=== MLOps Pipeline: Start ===")

    print("\n[1/4] Collecting baseline traffic data...")
    collect_data.main()

    print("\n[2/4] Training policy from collected data...")
    train_policy.main()

    print("\n[3/4] Evaluating baseline vs trained model...")
    evaluate_policy.main()

    print("\n[4/4] Registering best model as production...")
    register_model.main()

    print("\n=== MLOps Pipeline: Done ===")


if __name__ == "__main__":
    main()
