# vehicles.py
import pygame
import random
import math

# Simple color for vehicles
VEHICLE_COLOR = (0, 200, 255)

# Lane offset from road center (for left-hand traffic)
LANE_OFFSET = 15  # pixels


def _jid_to_rc(jid):
    """
    Convert J1..J9 → (row, col)
    """
    idx = int(jid[1:]) - 1
    return idx // 3, idx % 3


def _rc_to_jid(row, col):
    """
    Convert (row, col) → J1..J9
    """
    return f"J{row * 3 + col + 1}"


def build_node_path(start_jid, end_jid):
    """
    Simple Manhattan path from start junction to end junction.
    Example: J1 → J3 → J6 → J9
    """
    sr, sc = _jid_to_rc(start_jid)
    er, ec = _jid_to_rc(end_jid)

    r, c = sr, sc
    path = [start_jid]

    while c != ec:
        c += 1 if ec > c else -1
        path.append(_rc_to_jid(r, c))

    while r != er:
        r += 1 if er > r else -1
        path.append(_rc_to_jid(r, c))

    return path


def build_route_points(junction_ids, junction_positions, extra_offset=500):
    """
    Convert list of junction IDs → coordinates along correct lane offsets.

    Also adds:
    - Starting point far outside city
    - Ending point far outside city
    So vehicles enter from edge and leave the map properly.
    """

    if len(junction_ids) < 2:
        return [junction_positions[junction_ids[0]]]

    coords = [junction_positions[j] for j in junction_ids]
    pts = []

    def push(p):
        if not pts or pts[-1] != p:
            pts.append(p)

    # FIRST SEGMENT OFFSET
    x1, y1 = coords[0]
    x2, y2 = coords[1]
    dx, dy = x2 - x1, y2 - y1

    # Horizontal start
    if abs(dx) > 0:
        if dx > 0:  # going RIGHT
            lane_y = y1 - LANE_OFFSET
            start = (x1 - extra_offset, lane_y)
            first_lane = (x1, lane_y)
        else:       # LEFT
            lane_y = y1 + LANE_OFFSET
            start = (x1 + extra_offset, lane_y)
            first_lane = (x1, lane_y)

    # Vertical start
    else:
        if dy > 0:  # DOWN
            lane_x = x1 + LANE_OFFSET
            start = (lane_x, y1 - extra_offset)
            first_lane = (lane_x, y1)
        else:       # UP
            lane_x = x1 - LANE_OFFSET
            start = (lane_x, y1 + extra_offset)
            first_lane = (lane_x, y1)

    push(start)
    push(first_lane)

    # MIDDLE SEGMENTS
    for i in range(len(coords) - 1):
        xA, yA = coords[i]
        xB, yB = coords[i + 1]
        dx, dy = xB - xA, yB - yA

        if abs(dx) > 0:
            lane_y = yA - LANE_OFFSET if dx > 0 else yA + LANE_OFFSET
            push((xA, lane_y))
            push((xB, lane_y))
        else:
            lane_x = xA + LANE_OFFSET if dy > 0 else xA - LANE_OFFSET
            push((lane_x, yA))
            push((lane_x, yB))

    # LAST SEGMENT OFFSET
    xn_1, yn_1 = coords[-2]
    xn, yn = coords[-1]
    dx2, dy2 = xn - xn_1, yn - yn_1

    if abs(dx2) > 0:
        if dx2 > 0:  # RIGHT
            lane_y = yn - LANE_OFFSET
            end = (xn + extra_offset, lane_y)
        else:        # LEFT
            lane_y = yn + LANE_OFFSET
            end = (xn - extra_offset, lane_y)
    else:
        if dy2 > 0:  # DOWN
            lane_x = xn + LANE_OFFSET
            end = (lane_x, yn + extra_offset)
        else:        # UP
            lane_x = xn - LANE_OFFSET
            end = (lane_x, yn - extra_offset)

    push(end)
    return pts


def choose_random_entry_exit():
    """
    Pick random entry and exit on outer boundary junctions.
    Also force minimal Manhattan distance >= 2 to avoid tiny paths.
    """
    boundary = ["J1","J2","J3","J4","J6","J7","J8","J9"]

    while True:
        s = random.choice(boundary)
        e = random.choice([j for j in boundary if j != s])
        sr, sc = _jid_to_rc(s)
        er, ec = _jid_to_rc(e)

        if abs(sr - er) + abs(sc - ec) >= 2:
            return s, e


class Vehicle:
    def __init__(self, route_points, speed=None, size=10):
        if speed is None:
            # in Vehicle.__init__
            speed = random.uniform(35.0, 55.0)  # slower, smoother
        # variable speeds

        self.speed = speed
        self.size = size
        self.color = VEHICLE_COLOR

        self.route = route_points
        self.current_index = 0
        self.x, self.y = self.route[0]
        self.reached_end = False

    def update(self, dt, leader=None, min_gap=14.0):
        """
        Move along route but:
        - Don't overlap leader
        - Stop if instructed externally (main.py decides signals)
        """
        if self.reached_end:
            return

        old_x, old_y = self.x, self.y
        old_idx = self.current_index

        # Move along current segment
        if self.current_index < len(self.route) - 1:
            tx, ty = self.route[self.current_index + 1]
            dx, dy = tx - self.x, ty - self.y
            dist = math.hypot(dx, dy)
            step = self.speed * dt

            if dist > 1e-3:
                if step >= dist:
                    self.x, self.y = tx, ty
                    self.current_index += 1
                    if self.current_index >= len(self.route) - 1:
                        self.reached_end = True
                else:
                    self.x += dx / dist * step
                    self.y += dy / dist * step

        # Lane following: rollback if too close
        if leader is not None and not self.reached_end:
            distL = math.hypot(leader.x - self.x, leader.y - self.y)
            if distL < min_gap:
                self.x, self.y = old_x, old_y
                self.current_index = old_idx

    def draw(self, surface):
        rect = pygame.Rect(
            int(self.x - self.size/2),
            int(self.y - self.size/2),
            self.size,
            self.size,
        )
        pygame.draw.rect(surface, self.color, rect)


def create_random_vehicle(junction_positions, speed=None):
    s, e = choose_random_entry_exit()
    nodes = build_node_path(s, e)
    route = build_route_points(nodes, junction_positions)
    return Vehicle(route, speed=speed)
