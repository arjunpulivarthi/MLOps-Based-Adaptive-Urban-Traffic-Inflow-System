import pygame
import sys
import random
import math

from vehicles import create_random_vehicle
from config_loader import load_model_config

MODEL_CONFIG = load_model_config()
ALPHA_FAIRNESS = MODEL_CONFIG.get("alpha_fairness", 0.3)
MIN_GREEN = MODEL_CONFIG.get("min_green", 4.0)
MAX_GREEN = MODEL_CONFIG.get("max_green", 10.0)
QUEUE_THRESHOLD = MODEL_CONFIG.get("queue_threshold", 5)

pygame.init()

# -----------------------------------------------------------
# WINDOW / LAYOUT
# -----------------------------------------------------------

WIDTH, HEIGHT = 1300, 600
WIN = pygame.display.set_mode((WIDTH, HEIGHT))
pygame.display.set_caption("Traffic Management – 9 Junctions, AI Signals")

FPS = 60
CLOCK = pygame.time.Clock()

MAP_WIDTH = 800
PANEL_WIDTH = WIDTH - MAP_WIDTH

# -----------------------------------------------------------
# COLORS
# -----------------------------------------------------------

ROAD_COLOR = (50, 50, 50)
BG_COLOR = (20, 20, 20)
SIGNAL_RED = (200, 40, 40)
SIGNAL_YELLOW = (220, 220, 40)
SIGNAL_GREEN = (40, 200, 40)
WHITE = (240, 240, 240)
PANEL_COLOR = (30, 30, 30)
DIVIDER_COLOR = (180, 180, 180)
BORDER_COLOR = (80, 80, 80)
LOG_BG = (10, 10, 10)

# -----------------------------------------------------------
# ROAD / JUNCTION GEOMETRY
# -----------------------------------------------------------

ROAD_WIDTH = 60
HALF_ROAD = ROAD_WIDTH // 2

# MUST MATCH vehicles.LANE_OFFSET
LANE_OFFSET = 15

X_POSITIONS = [
    int(MAP_WIDTH * 0.22),
    int(MAP_WIDTH * 0.50),
    int(MAP_WIDTH * 0.78),
]

Y_POSITIONS = [
    int(HEIGHT * 0.20),
    int(HEIGHT * 0.50),
    int(HEIGHT * 0.80),
]

JUNCTIONS = {}
jid = 1
for y in Y_POSITIONS:
    for x in X_POSITIONS:
        JUNCTIONS[f"J{jid}"] = (x, y)
        jid += 1

SIGNAL_SIZE = 12

# -----------------------------------------------------------
# MODES / SIGNAL STATE
# -----------------------------------------------------------

MODE_AI = "AI"
MODE_MANUAL = "MANUAL"
MODE_TIMER = "TIMER"
current_mode = MODE_AI

DIRECTIONS = ["N", "E", "S", "W"]

GREEN_DURATION = 3.0
YELLOW_DURATION = 0.5
ALL_RED_DURATION = 0.0

# Each junction has its own timer & phase
junction_states = {}
for j in JUNCTIONS.keys():
    junction_states[j] = {
        "dir_index": random.randint(0, 3),   # active direction index
        "phase": "GREEN",                    # GREEN / YELLOW / ALL_RED
        # random offset so they don't all sync
        "elapsed": random.uniform(0.0, GREEN_DURATION),
    }

# Direction "age" – time since each dir got GREEN (used for fairness)
junction_age = {
    j: {d: random.uniform(0, 3) for d in DIRECTIONS}
    for j in JUNCTIONS.keys()
}

# -----------------------------------------------------------
# VEHICLES / SPAWNING
# -----------------------------------------------------------

vehicles = []

spawn_input_active = False
spawn_input_text = ""
spawn_pending_count = 0
SPAWN_INTERVAL = 0.7
spawn_timer = 0.0

BASE_TARGET_VEHICLES = 40

BACKGROUND_SPAWN_INTERVAL = 1.5
background_spawn_timer = 0.0

# -----------------------------------------------------------
# LOGGING
# -----------------------------------------------------------

logs = []
MAX_LOG_LINES = 200
font = pygame.font.SysFont("arial", 18)
font_small = pygame.font.SysFont("arial", 14)

show_log_view = False
log_scroll = 0  # index of first visible line in overlay


def add_log(msg: str):
    global logs, log_scroll
    logs.append(msg)
    if len(logs) > MAX_LOG_LINES:
        logs.pop(0)
    if not show_log_view:
        log_scroll = max(0, len(logs) - 1)

# -----------------------------------------------------------
# DRAW FUNCTIONS
# -----------------------------------------------------------

def draw_roads(surface):
    # Vertical
    for x in X_POSITIONS:
        pygame.draw.rect(surface, ROAD_COLOR, (x - HALF_ROAD, 0, ROAD_WIDTH, HEIGHT))

        lane_x = x
        dash = 16
        gap = 16
        y = 0
        while y < HEIGHT:
            pygame.draw.rect(surface, DIVIDER_COLOR, (lane_x - 2, y, 4, dash))
            y += dash + gap

    # Horizontal
    for y in Y_POSITIONS:
        pygame.draw.rect(surface, ROAD_COLOR, (0, y - HALF_ROAD, MAP_WIDTH, ROAD_WIDTH))

        lane_y = y
        dash = 16
        gap = 16
        x = 0
        while x < MAP_WIDTH:
            pygame.draw.rect(surface, DIVIDER_COLOR, (x, lane_y - 2, dash, 4))
            x += dash + gap


def draw_zebra(surface):
    stripe = 5
    gap = 5
    thick = 20

    for (cx, cy) in JUNCTIONS.values():
        x1, x2 = cx - HALF_ROAD, cx + HALF_ROAD
        y1, y2 = cy - HALF_ROAD, cy + HALF_ROAD

        # north
        yy = cy - HALF_ROAD - thick
        xx = x1
        while xx < x2:
            pygame.draw.rect(surface, WHITE, (xx, yy, stripe, thick))
            xx += stripe + gap

        # south
        yy = cy + HALF_ROAD
        xx = x1
        while xx < x2:
            pygame.draw.rect(surface, WHITE, (xx, yy, stripe, thick))
            xx += stripe + gap

        # west
        xx = cx - HALF_ROAD - thick
        yy = y1
        while yy < y2:
            pygame.draw.rect(surface, WHITE, (xx, yy, thick, stripe))
            yy += stripe + gap

        # east
        xx = cx + HALF_ROAD
        yy = y1
        while yy < y2:
            pygame.draw.rect(surface, WHITE, (xx, yy, thick, stripe))
            yy += stripe + gap


def get_signal_positions(cx, cy):
    # Layout you confirmed as correct
    off = 18  # distance away from junction box
    return {
        "S": (cx + off, cy - off),
        "W": (cx + off, cy + off),
        "N": (cx - off, cy + off),
        "E": (cx - off, cy - off),
    }


def get_signal_color(j, d):
    state = junction_states[j]
    active_dir = DIRECTIONS[state["dir_index"]]

    if d == active_dir:
        if state["phase"] == "GREEN":
            return SIGNAL_GREEN
        elif state["phase"] == "YELLOW":
            return SIGNAL_YELLOW
        else:
            return SIGNAL_RED
    else:
        return SIGNAL_RED


def draw_signals(surface):
    for j, (cx, cy) in JUNCTIONS.items():
        pos = get_signal_positions(cx, cy)
        for d, (sx, sy) in pos.items():
            pygame.draw.rect(
                surface,
                get_signal_color(j, d),
                (sx - SIGNAL_SIZE // 2, sy - SIGNAL_SIZE // 2, SIGNAL_SIZE, SIGNAL_SIZE),
            )


def draw_vehicles(surface):
    for v in vehicles:
        v.draw(surface)


def draw_panel(surface):
    pygame.draw.rect(surface, PANEL_COLOR, (MAP_WIDTH, 0, PANEL_WIDTH, HEIGHT))
    pygame.draw.line(surface, BORDER_COLOR, (MAP_WIDTH, 0), (MAP_WIDTH, HEIGHT), 2)

    x0 = MAP_WIDTH + 20
    y = 18

    # --------- HEADER ----------
    surface.blit(font.render("Traffic AI – Ops Console", True, WHITE), (x0, y))
    y += 32

    # --------- MODEL / PIPELINE INFO ----------
    surface.blit(font_small.render("Model & Pipeline", True, WHITE), (x0, y))
    y += 20

    surface.blit(
        font_small.render(
            f"Production model : {MODEL_CONFIG.get('version', 'unknown')}",
            True, WHITE
        ),
        (x0, y),
    )
    y += 18

    surface.blit(
        font_small.render(
            f"alpha_fairness  : {ALPHA_FAIRNESS:.2f}",
            True, WHITE
        ),
        (x0, y),
    )
    y += 18

    surface.blit(
        font_small.render(
            f"queue_threshold : {QUEUE_THRESHOLD}",
            True, WHITE
        ),
        (x0, y),
    )
    y += 18

    surface.blit(
        font_small.render(
            f"controller_mode : {current_mode}",
            True, WHITE
        ),
        (x0, y),
    )
    y += 26

    # --------- RUNTIME METRICS (quick aggregation) ----------
    surface.blit(font_small.render("Realtime Metrics", True, WHITE), (x0, y))
    y += 20

    # Use current queues snapshot
    queues = get_vehicle_queues()
    total_q = 0
    count_q = 0
    congested_approaches = 0

    for j, qdict in queues.items():
        for d, qv in qdict.items():
            total_q += qv
            count_q += 1
            if qv >= QUEUE_THRESHOLD:
                congested_approaches += 1

    avg_q = (total_q / count_q) if count_q > 0 else 0.0

    surface.blit(
        font_small.render(
            f"Active junctions : {len(JUNCTIONS)}",
            True, WHITE
        ),
        (x0, y),
    )
    y += 18

    surface.blit(
        font_small.render(
            f"Vehicles in system : {len(vehicles)}",
            True, WHITE
        ),
        (x0, y),
    )
    y += 18

    surface.blit(
        font_small.render(
            f"Avg queue length  : {avg_q:.1f} veh/lane",
            True, WHITE
        ),
        (x0, y),
    )
    y += 18

    surface.blit(
        font_small.render(
            f"Congested lanes   : {congested_approaches}",
            True, WHITE
        ),
        (x0, y),
    )
    y += 26

    # --------- TRAFFIC CONTROL / INPUT ----------
    surface.blit(font_small.render("Traffic Injection", True, WHITE), (x0, y))
    y += 20

    if spawn_input_active:
        txt = f"Add vehicles (N) : {spawn_input_text}_"
    else:
        txt = "Press N to schedule extra vehicles"

    surface.blit(font_small.render(txt, True, WHITE), (x0, y))
    y += 18

    surface.blit(
        font_small.render(
            f"Pending to spawn  : {spawn_pending_count}",
            True, WHITE
        ),
        (x0, y),
    )
    y += 18

    surface.blit(
        font_small.render(
            f"Base load target  : {BASE_TARGET_VEHICLES} vehicles",
            True, WHITE
        ),
        (x0, y),
    )
    y += 26

    # --------- CONTROLS ----------
    surface.blit(font_small.render("Controls", True, WHITE), (x0, y))
    y += 20

    controls = [
        "1 : AI controller",
        "2 : Manual controller",
        "3 : Fixed-timer controller",
        "N : Inject traffic burst",
        "L : Open log viewer",
        "ESC : Quit",
    ]
    for line in controls:
        surface.blit(font_small.render(line, True, WHITE), (x0, y))
        y += 18

    # --------- RECENT EVENTS (mini log tail) ----------
    y = HEIGHT - 110
    surface.blit(font_small.render("Recent events", True, WHITE), (x0, y))
    y += 18
    for line in logs[-4:]:
        surface.blit(font_small.render(line, True, WHITE), (x0, y))
        y += 16



def draw_log_overlay(surface):
    """Scrollable log window inside the right panel."""
    if not show_log_view:
        return

    overlay_rect = pygame.Rect(MAP_WIDTH + 5, 5, PANEL_WIDTH - 10, HEIGHT - 10)
    pygame.draw.rect(surface, LOG_BG, overlay_rect)
    pygame.draw.rect(surface, BORDER_COLOR, overlay_rect, 2)

    title = font_small.render("AI / Signal Logs (L to close, ↑/↓ scroll)",
                              True, WHITE)
    surface.blit(title, (overlay_rect.x + 8, overlay_rect.y + 8))

    line_start_y = overlay_rect.y + 30
    line_h = 16
    max_lines = (overlay_rect.height - 40) // line_h

    global log_scroll
    if len(logs) <= max_lines:
        log_scroll = 0
        start_idx = 0
    else:
        log_scroll = max(0, min(log_scroll, len(logs) - max_lines))
        start_idx = log_scroll

    y = line_start_y
    for i in range(start_idx, min(start_idx + max_lines, len(logs))):
        surface.blit(font_small.render(logs[i], True, WHITE),
                     (overlay_rect.x + 8, y))
        y += line_h

# -----------------------------------------------------------
# SIGNAL / AI LOGIC
# -----------------------------------------------------------

def find_target_junction_for_segment_end(x2, y2):
    """Given end of a lane segment, find nearest junction."""
    best_name = None
    best_d2 = None
    max_r2 = (HALF_ROAD + 50) ** 2

    for jname, (jx, jy) in JUNCTIONS.items():
        dx = jx - x2
        dy = jy - y2
        d2 = dx * dx + dy * dy
        if d2 <= max_r2 and (best_d2 is None or d2 < best_d2):
            best_d2 = d2
            best_name = jname

    return best_name


def get_vehicle_queues():
    """
    Returns per-junction approach counts:
      { 'J1': {'N':count, 'E':count, 'S':count, 'W':count}, ... }
    """
    queues = {j: {"N": 0, "E": 0, "S": 0, "W": 0} for j in JUNCTIONS.keys()}
    threshold = 80

    for v in vehicles:
        if v.reached_end:
            continue
        if v.current_index >= len(v.route) - 1:
            continue

        x1, y1 = v.route[v.current_index]
        x2, y2 = v.route[v.current_index + 1]

        target = find_target_junction_for_segment_end(x2, y2)
        if target is None:
            continue

        dx = x2 - x1
        dy = y2 - y1
        if abs(dx) > abs(dy):
            direction = "E" if dx > 0 else "W"
        else:
            direction = "S" if dy > 0 else "N"

        jx, jy = JUNCTIONS[target]
        dist = math.hypot(v.x - jx, v.y - jy)
        if dist < threshold:
            queues[target][direction] += 1

    return queues


def get_signal_state(jname, direction):
    """Returns GREEN, YELLOW, or RED from the viewpoint of `direction`."""
    st = junction_states[jname]
    active = DIRECTIONS[st["dir_index"]]

    if direction == active:
        if st["phase"] == "GREEN":
            return "GREEN"
        elif st["phase"] == "YELLOW":
            return "YELLOW"
        else:
            return "RED"
    else:
        return "RED"


def update_direction_age(dt):
    for j in JUNCTIONS.keys():
        for d in DIRECTIONS:
            junction_age[j][d] += dt


def update_signals(dt):
    """
    For each junction:
      GREEN → YELLOW → ALL_RED → next GREEN
    Next GREEN direction:
      - TIMER : rotate N→E→S→W
      - AI    : pick by (queue + alpha * age)
      - MANUAL: keep same direction
    """
    queues = get_vehicle_queues()

    for j, st in junction_states.items():
        st["elapsed"] += dt

        if st["phase"] == "GREEN" and st["elapsed"] >= GREEN_DURATION:
            st["phase"] = "YELLOW"
            st["elapsed"] = 0.0
            dir_now = DIRECTIONS[st["dir_index"]]
            add_log(f"[{j}] GREEN → YELLOW for {dir_now}")

        elif st["phase"] == "YELLOW" and st["elapsed"] >= YELLOW_DURATION:
            st["phase"] = "ALL_RED"
            st["elapsed"] = 0.0
            add_log(f"[{j}] YELLOW → ALL_RED")

        elif st["phase"] == "ALL_RED" and st["elapsed"] >= ALL_RED_DURATION:
            prev_dir = DIRECTIONS[st["dir_index"]]

            if current_mode == MODE_TIMER:
                st["dir_index"] = (st["dir_index"] + 1) % 4
                reason = "Timer rotation"


            elif current_mode == MODE_AI:

                q = queues[j]

                ages = junction_age[j]

                def score(d):

                    # queue length + alpha_fairness * time_since_served

                    return q[d] + ALPHA_FAIRNESS * ages[d]

                best_dir = max(DIRECTIONS, key=score)

                st["dir_index"] = DIRECTIONS.index(best_dir)

                reason = (

                    f"AI: chose {best_dir} (queue={q[best_dir]}, "

                    f"age={ages[best_dir]:.1f}s, alpha={ALPHA_FAIRNESS})"

                )


            else:  # MANUAL
                reason = "Manual: keeping same direction"

            new_dir = DIRECTIONS[st["dir_index"]]
            st["phase"] = "GREEN"
            st["elapsed"] = 0.0
            junction_age[j][new_dir] = 0.0
            add_log(f"[{j}] ALL_RED → GREEN on {new_dir} ({reason}, prev {prev_dir})")

# -----------------------------------------------------------
# STOP / VEHICLE UPDATE LOGIC
# -----------------------------------------------------------

def should_stop_at_signal(v):
    """
    Final stop rule:

    - Find junction this segment is heading into.
    - If vehicle is OUTSIDE the junction box and is close,
      and signal for that approach direction is not GREEN,
      then stop.

    - If vehicle is already INSIDE the junction box, never
      stop it here (so turns clear smoothly after entering
      on GREEN).
    """
    if v.reached_end:
        return False

    if v.current_index >= len(v.route) - 1:
        return False

    x1, y1 = v.route[v.current_index]
    x2, y2 = v.route[v.current_index + 1]

    target_junction = find_target_junction_for_segment_end(x2, y2)
    if target_junction is None:
        return False

    jx, jy = JUNCTIONS[target_junction]

    # distance from vehicle to junction centre
    dist = math.hypot(v.x - jx, v.y - jy)

    # 1) already inside box? never stop here
    INSIDE_RADIUS = HALF_ROAD + 5
    if dist <= INSIDE_RADIUS:
        return False

    # approach direction based on segment orientation
    if abs(x2 - x1) > abs(y2 - y1):
        direction = "E" if x2 > x1 else "W"
    else:
        direction = "S" if y2 > y1 else "N"

    phase = get_signal_state(target_junction, direction)

    if phase == "GREEN":
        return False

    # 2) stop only in band just before intersection
    STOP_BAND_INNER = INSIDE_RADIUS
    STOP_BAND_OUTER = HALF_ROAD + 45.0

    return STOP_BAND_INNER < dist < STOP_BAND_OUTER


def update_background(dt):
    global background_spawn_timer
    if len(vehicles) >= BASE_TARGET_VEHICLES:
        background_spawn_timer = 0.0
        return

    background_spawn_timer += dt
    if background_spawn_timer >= BACKGROUND_SPAWN_INTERVAL:
        background_spawn_timer = 0.0
        vehicles.append(create_random_vehicle(JUNCTIONS))


def update_extra_spawns(dt):
    global spawn_timer, spawn_pending_count
    if spawn_pending_count <= 0:
        return

    spawn_timer += dt
    if spawn_timer >= SPAWN_INTERVAL:
        spawn_timer = 0.0
        vehicles.append(create_random_vehicle(JUNCTIONS))
        spawn_pending_count -= 1


def update_vehicles_lane(dt):
    global vehicles

    lanes = {}

    for v in vehicles:
        if v.reached_end:
            continue
        if v.current_index >= len(v.route) - 1:
            continue

        x1, y1 = v.route[v.current_index]
        x2, y2 = v.route[v.current_index + 1]

        seg_len = math.hypot(x2 - x1, y2 - y1)
        if seg_len < 1e-6:
            s = 0.0
        else:
            s = ((v.x - x1) * (x2 - x1) + (v.y - y1) * (y2 - y1)) / seg_len

        key = (x1, y1, x2, y2)
        lanes.setdefault(key, []).append((s, v))

    for key, items in lanes.items():
        items.sort(key=lambda t: t[0], reverse=True)

        leader = None
        for _, v in items:
            if should_stop_at_signal(v):
                old_x, old_y = v.x, v.y
                v.update(dt, leader)
                v.x, v.y = old_x, old_y
                leader = v
            else:
                v.update(dt, leader)
                leader = v

    vehicles = [v for v in vehicles if not v.reached_end]

# -----------------------------------------------------------
# MAIN LOOP
# -----------------------------------------------------------

def main():
    global current_mode, spawn_input_active, spawn_input_text
    global spawn_pending_count, show_log_view, log_scroll

    # Log the loaded model once
    add_log(f"[SYS] Loaded model: {MODEL_CONFIG.get('version', 'unknown')} "
            f"(alpha={ALPHA_FAIRNESS}, min_green={MIN_GREEN}, "
            f"max_green={MAX_GREEN})")

    running = True
    while running:
        dt = CLOCK.tick(FPS) / 1000.0

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False

            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_1:
                    current_mode = MODE_AI
                    add_log("[SYS] Switched to AI mode")
                elif event.key == pygame.K_2:
                    current_mode = MODE_MANUAL
                    add_log("[SYS] Switched to Manual mode")
                elif event.key == pygame.K_3:
                    current_mode = MODE_TIMER
                    add_log("[SYS] Switched to Timer mode")
                elif event.key == pygame.K_n:
                    spawn_input_active = True
                    spawn_input_text = ""
                elif event.key == pygame.K_l:
                    show_log_view = not show_log_view
                elif event.key == pygame.K_ESCAPE:
                    running = False

                # numeric input for extra spawns
                elif spawn_input_active:
                    if event.key == pygame.K_RETURN:
                        if spawn_input_text.isdigit():
                            spawn_pending_count += int(spawn_input_text)
                            add_log(f"[SYS] Queued {spawn_input_text} extra vehicles")
                        spawn_input_text = ""
                        spawn_input_active = False
                    elif event.key == pygame.K_BACKSPACE:
                        spawn_input_text = spawn_input_text[:-1]
                    elif event.unicode.isdigit():
                        spawn_input_text += event.unicode

                # log scrolling when overlay open
                if show_log_view:
                    if event.key == pygame.K_UP:
                        log_scroll = max(0, log_scroll - 1)
                    elif event.key == pygame.K_DOWN:
                        log_scroll = min(max(0, len(logs) - 1), log_scroll + 1)
                    elif event.key == pygame.K_PAGEUP:
                        log_scroll = max(0, log_scroll - 10)
                    elif event.key == pygame.K_PAGEDOWN:
                        log_scroll = min(max(0, len(logs) - 1), log_scroll + 10)

        # UPDATE
        update_direction_age(dt)
        update_signals(dt)
        update_background(dt)
        update_extra_spawns(dt)
        update_vehicles_lane(dt)

        # DRAW
        WIN.fill(BG_COLOR)
        draw_roads(WIN)
        draw_zebra(WIN)
        draw_signals(WIN)
        draw_vehicles(WIN)
        draw_panel(WIN)
        draw_log_overlay(WIN)

        pygame.display.flip()

    pygame.quit()
    sys.exit()


if __name__ == "__main__":
    main()
