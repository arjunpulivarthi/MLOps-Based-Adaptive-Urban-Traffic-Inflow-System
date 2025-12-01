import os
import sys
import csv
import random

# Ensure project root on path
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if ROOT not in sys.path:
    sys.path.append(ROOT)

from app.config_loader import _project_root  # just to reuse root logic

DIRECTIONS = ["N", "E", "S", "W"]
JUNCTION_IDS = [f"J{i}" for i in range(1, 10)]  # J1..J9


def simulate_baseline_traffic(duration_sec=300, dt=1.0):
    """
    Fake but structured traffic data:
    - Fixed-time controller at each junction
    - Queues grow on red, shrink on green
    - Rotates N→E→S→W
    """
    # controller cycle
    GREEN = 20
    YELLOW = 3
    ALL_RED = 2
    CYCLE = GREEN + YELLOW + ALL_RED

    # state per junction
    state = {
        j: {
            "dir_index": random.randint(0, 3),
            "phase_time": random.uniform(0, CYCLE),
            "queues": {d: random.randint(0, 3) for d in DIRECTIONS},
        }
        for j in JUNCTION_IDS
    }

    t = 0.0
    rows = []

    while t < duration_sec:
        for j in JUNCTION_IDS:
            st = state[j]

            # figure out phase within cycle
            phase_t = st["phase_time"] % CYCLE
            if phase_t < GREEN:
                phase = "GREEN"
            elif phase_t < GREEN + YELLOW:
                phase = "YELLOW"
            else:
                phase = "ALL_RED"

            green_dir = DIRECTIONS[st["dir_index"]]

            # update queues
            for d in DIRECTIONS:
                q = st["queues"][d]

                # traffic inflow noise
                inflow = random.randint(0, 2)

                if phase == "GREEN" and d == green_dir:
                    # vehicles leaving
                    outflow = random.randint(0, 3)
                    q = max(0, q + inflow - outflow)
                else:
                    # red / yellow directions grow slowly
                    q = q + inflow

                # small chance some vehicles leave anyway
                if q > 0 and random.random() < 0.1:
                    q = max(0, q - 1)

                st["queues"][d] = q

            # advance phase for next step
            st["phase_time"] += dt
            if st["phase_time"] >= CYCLE:
                st["phase_time"] -= CYCLE
                st["dir_index"] = (st["dir_index"] + 1) % 4

            # record row for each direction
            for d in DIRECTIONS:
                q = st["queues"][d]
                is_green = int(phase == "GREEN" and d == green_dir)
                rows.append({
                    "time": int(t),
                    "junction_id": j,
                    "direction": d,
                    "queue_len": q,
                    "is_green": is_green,
                    "controller_mode": "TIMER_BASELINE",
                })

        t += dt

    return rows


def main():
    root = _project_root()
    raw_dir = os.path.join(root, "data", "raw")
    os.makedirs(raw_dir, exist_ok=True)
    out_path = os.path.join(raw_dir, "traffic_log.csv")

    rows = simulate_baseline_traffic(duration_sec=300, dt=1.0)

    fieldnames = ["time", "junction_id", "direction", "queue_len",
                  "is_green", "controller_mode"]

    with open(out_path, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)

    print(f"[collect_data] Wrote {len(rows)} rows → {out_path}")


if __name__ == "__main__":
    main()
