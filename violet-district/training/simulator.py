import math
import random
import numpy as np

FEATURE_COUNT = 24
ACTION_COUNT = 6
SCENARIOS = ("pursuit", "escape", "combat", "patrol", "protect", "rescue", "obstacle")
ACTIONS = ("approach", "retreat", "strafe_left", "strafe_right", "interact", "recover")

def clamp(value, low, high):
    return max(low, min(high, value))

def unit(x, y):
    length = math.hypot(x, y)
    if length < 1e-8:
        return 0.0, 0.0
    return x / length, y / length

def _direction_risk(ax, ay, direction, obstacles):
    dx, dy = direction
    risk = 0.0
    for ox, oy, radius in obstacles:
        rx, ry = ox - ax, oy - ay
        projection = rx * dx + ry * dy
        lateral = abs(rx * dy - ry * dx)
        if 0.0 < projection < 20.0 and lateral < radius + 4.0:
            risk = max(risk, clamp(1.0 - projection / 20.0, 0.0, 1.0))
    return risk

def observe(agent, target, civilian, obstacles, scenario, hostile):
    dx, dy = target["x"] - agent["x"], target["y"] - agent["y"]
    distance = math.hypot(dx, dy)
    ux, uy = unit(dx, dy)
    left = (-uy, ux)
    right = (uy, -ux)
    forward_risk = _direction_risk(agent["x"], agent["y"], (ux, uy), obstacles)
    back_risk = _direction_risk(agent["x"], agent["y"], (-ux, -uy), obstacles)
    left_risk = _direction_risk(agent["x"], agent["y"], left, obstacles)
    right_risk = _direction_risk(agent["x"], agent["y"], right, obstacles)
    cdx = (civilian["x"] - agent["x"]) / 50.0 if civilian else 0.0
    cdy = (civilian["y"] - agent["y"]) / 50.0 if civilian else 0.0
    task = [1.0 if name == scenario else 0.0 for name in SCENARIOS]
    features = [
        clamp(dx / 50.0, -1.0, 1.0),
        clamp(dy / 50.0, -1.0, 1.0),
        clamp(distance / 100.0, 0.0, 1.0),
        agent["health"] / 100.0,
        agent["stamina"] / 100.0,
        target["health"] / 100.0,
        clamp(target.get("vx", 0.0) / 4.0, -1.0, 1.0),
        clamp(target.get("vy", 0.0) / 4.0, -1.0, 1.0),
        forward_risk,
        back_risk,
        left_risk,
        right_risk,
        1.0 if forward_risk < 0.8 else 0.0,
        1.0 if hostile else 0.0,
        1.0 if civilian else 0.0,
        clamp(cdx, -1.0, 1.0),
        clamp(cdy, -1.0, 1.0),
        *task,
    ]
    return np.asarray(features, dtype=np.float32), distance, (forward_risk, back_risk, left_risk, right_risk)

def expert_action(features, distance, risks, scenario):
    forward, back, left, right = risks
    health, stamina = float(features[3]), float(features[4])
    target_health = float(features[5])
    hostile = bool(features[13] > 0.5)
    if (health < 0.22 or stamina < 0.12) and distance > 8.0:
        return 5
    safe_strafe = 2 if left <= right else 3
    if scenario == "escape":
        if distance < 72.0:
            if back > 0.55:
                return safe_strafe
            return 1
        return safe_strafe if forward > 0.35 else 1
    if scenario in ("combat", "pursuit", "protect"):
        if hostile and distance < 13.0 and target_health > 0.0:
            return 4
        if forward > 0.38:
            return safe_strafe
        if scenario == "protect" and features[14] > 0.5 and distance < 24.0:
            return safe_strafe
        return 0
    if distance < 10.0:
        return 4
    if forward > 0.32:
        if left < right:
            return 2
        return 3
    return 0

def value_target(features, distance, risks, scenario):
    health, stamina = float(features[3]), float(features[4])
    forward, back, left, right = risks
    safety = 1.0 - max(forward, back, left, right)
    if scenario == "escape":
        distance_score = min(distance / 100.0, 1.0)
    else:
        distance_score = 1.0 - min(distance / 100.0, 1.0)
    return float(clamp(0.34 * health + 0.16 * stamina + 0.24 * distance_score + 0.26 * safety, 0.0, 1.0))

def generate_dataset(episodes=640, steps=12, seed=41721):
    rng = random.Random(seed)
    observations, labels, values, scenario_ids = [], [], [], []
    for episode in range(episodes):
        scenario = SCENARIOS[episode % len(SCENARIOS)]
        agent = {"x": rng.uniform(8, 92), "y": rng.uniform(8, 92), "health": rng.uniform(45, 100), "stamina": rng.uniform(35, 100)}
        target = {"x": rng.uniform(8, 92), "y": rng.uniform(8, 92), "health": 100.0, "vx": 0.0, "vy": 0.0}
        if math.hypot(target["x"] - agent["x"], target["y"] - agent["y"]) < 8:
            target["x"] = clamp(target["x"] + 24, 0, 100)
        hostile = scenario in ("pursuit", "escape", "combat", "protect")
        civilian = None
        if scenario == "protect":
            civilian = {"x": clamp(agent["x"] + rng.uniform(-15, 15), 0, 100), "y": clamp(agent["y"] + rng.uniform(-15, 15), 0, 100)}
        obstacles = []
        for _ in range(rng.randint(3, 9)):
            ox, oy = rng.uniform(5, 95), rng.uniform(5, 95)
            if math.hypot(ox - agent["x"], oy - agent["y"]) > 7:
                obstacles.append((ox, oy, rng.uniform(3, 7)))
        for step in range(steps):
            features, distance, risks = observe(agent, target, civilian, obstacles, scenario, hostile)
            label = expert_action(features, distance, risks, scenario)
            if rng.random() < 0.025:
                label = rng.randrange(ACTION_COUNT)
            observations.append(features)
            labels.append(label)
            values.append(value_target(features, distance, risks, scenario))
            scenario_ids.append(SCENARIOS.index(scenario))
            if label == 0:
                vx, vy = unit(target["x"] - agent["x"], target["y"] - agent["y"])
            elif label == 1:
                vx, vy = unit(agent["x"] - target["x"], agent["y"] - target["y"])
            elif label == 2:
                ux, uy = unit(target["x"] - agent["x"], target["y"] - agent["y"])
                vx, vy = -uy, ux
            elif label == 3:
                ux, uy = unit(target["x"] - agent["x"], target["y"] - agent["y"])
                vx, vy = uy, -ux
            else:
                vx, vy = 0.0, 0.0
            speed = 4.0 if label != 5 else 0.0
            nx, ny = clamp(agent["x"] + vx * speed, 0, 100), clamp(agent["y"] + vy * speed, 0, 100)
            collision = any(math.hypot(nx - ox, ny - oy) < radius + 2 for ox, oy, radius in obstacles)
            if collision:
                agent["health"] = max(0.0, agent["health"] - 2.0)
                agent["stamina"] = max(0.0, agent["stamina"] - 3.0)
            else:
                agent["x"], agent["y"] = nx, ny
            if label == 5:
                agent["health"] = min(100.0, agent["health"] + 4.0)
                agent["stamina"] = min(100.0, agent["stamina"] + 8.0)
            else:
                agent["stamina"] = max(0.0, agent["stamina"] - 1.2)
            if label == 4 and distance < 13 and hostile:
                target["health"] = max(0.0, target["health"] - 12.0)
            elif scenario in ("pursuit", "combat", "protect") and rng.random() < 0.45:
                tx, ty = unit(agent["x"] - target["x"], agent["y"] - target["y"])
                target["vx"], target["vy"] = tx * 1.5, ty * 1.5
                target["x"] = clamp(target["x"] + target["vx"], 0, 100)
                target["y"] = clamp(target["y"] + target["vy"], 0, 100)
            elif scenario == "escape" and rng.random() < 0.55:
                tx, ty = unit(agent["x"] - target["x"], agent["y"] - target["y"])
                target["vx"], target["vy"] = tx * 2.0, ty * 2.0
                target["x"] = clamp(target["x"] + target["vx"], 0, 100)
                target["y"] = clamp(target["y"] + target["vy"], 0, 100)
            if target["health"] <= 0 or agent["health"] <= 0 or distance < 2:
                break
    return (
        np.asarray(observations, dtype=np.float32),
        np.asarray(labels, dtype=np.int64),
        np.asarray(values, dtype=np.float32),
        np.asarray(scenario_ids, dtype=np.int64),
    )
