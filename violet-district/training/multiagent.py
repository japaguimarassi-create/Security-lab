import numpy as np
from simulator import SCENARIOS, generate_dataset

SUPERVISOR_ACTIONS = (
    "PATROL",
    "EVACUATE",
    "INTERCEPT",
    "PROTECT",
    "BANDIT_PRESSURE",
    "REGROUP",
)

ROLE_SCENARIOS = {
    "Citizen": ("escape", "patrol", "rescue", "obstacle"),
    "Bandit": ("pursuit", "escape", "combat", "obstacle"),
    "Police": ("pursuit", "patrol", "protect", "rescue", "obstacle"),
}

SUPERVISOR_FEATURES = (
    "threat_level",
    "civilian_exposure",
    "bandits_in_town",
    "bandits_near_players",
    "police_near_town",
    "police_near_threat",
    "civilian_population",
    "bandit_population",
    "police_population",
    "civilian_health",
    "bandit_health",
    "police_health",
    "player_in_town",
    "player_in_arena",
    "escape_route_safety",
    "bridge_security",
    "active_incidents",
    "recent_attack",
    "bandit_grouping",
    "police_grouping",
    "civilian_spread",
    "town_security",
    "threat_distance",
    "event_pressure",
)

def generate_supervisor_dataset(samples=12000, seed=41731):
    rng = np.random.default_rng(seed)
    features = rng.uniform(0.0, 1.0, (samples, len(SUPERVISOR_FEATURES))).astype(np.float32)
    regimes = np.arange(samples, dtype=np.int64) % len(SUPERVISOR_ACTIONS)
    rng.shuffle(regimes)

    for regime in range(len(SUPERVISOR_ACTIONS)):
        mask = regimes == regime
        count = int(np.sum(mask))
        if count == 0:
            continue
        group = features[mask]
        if regime == 0:
            group[:, 0] = rng.uniform(0.0, 0.34, count)
            group[:, 1] = rng.uniform(0.0, 0.25, count)
            group[:, 2] = rng.uniform(0.0, 0.22, count)
            group[:, 3] = rng.uniform(0.0, 0.28, count)
            group[:, 17] = rng.uniform(0.0, 0.12, count)
            group[:, 21] = rng.uniform(0.65, 1.0, count)
        elif regime == 1:
            group[:, 0] = rng.uniform(0.72, 1.0, count)
            group[:, 1] = rng.uniform(0.62, 1.0, count)
            group[:, 2] = rng.uniform(0.35, 1.0, count)
            group[:, 17] = rng.uniform(0.62, 1.0, count)
            group[:, 21] = rng.uniform(0.0, 0.38, count)
            group[:, 23] = rng.uniform(0.72, 1.0, count)
        elif regime == 2:
            group[:, 0] = rng.uniform(0.45, 0.82, count)
            group[:, 2] = rng.uniform(0.62, 1.0, count)
            group[:, 5] = rng.uniform(0.0, 0.38, count)
            group[:, 17] = rng.uniform(0.1, 0.55, count)
            group[:, 21] = rng.uniform(0.1, 0.48, count)
        elif regime == 3:
            group[:, 0] = rng.uniform(0.35, 0.72, count)
            group[:, 1] = rng.uniform(0.58, 1.0, count)
            group[:, 2] = rng.uniform(0.15, 0.58, count)
            group[:, 5] = rng.uniform(0.18, 0.62, count)
            group[:, 17] = rng.uniform(0.15, 0.58, count)
            group[:, 21] = rng.uniform(0.05, 0.42, count)
        elif regime == 4:
            group[:, 0] = rng.uniform(0.55, 0.92, count)
            group[:, 1] = rng.uniform(0.0, 0.35, count)
            group[:, 3] = rng.uniform(0.62, 1.0, count)
            group[:, 5] = rng.uniform(0.0, 0.38, count)
            group[:, 17] = rng.uniform(0.25, 0.72, count)
            group[:, 18] = rng.uniform(0.55, 1.0, count)
        else:
            group[:, 0] = rng.uniform(0.22, 0.62, count)
            group[:, 1] = rng.uniform(0.12, 0.48, count)
            group[:, 4] = rng.uniform(0.25, 0.72, count)
            group[:, 5] = rng.uniform(0.0, 0.32, count)
            group[:, 19] = rng.uniform(0.0, 0.22, count)
            group[:, 16] = rng.uniform(0.35, 0.82, count)
            group[:, 21] = rng.uniform(0.2, 0.62, count)

        features[mask] = group

    labels = np.zeros(samples, dtype=np.int64)
    threat = features[:, 0]
    exposure = features[:, 1]
    bandits_in_town = features[:, 2]
    bandits_near_players = features[:, 3]
    police_near_threat = features[:, 5]
    recent_attack = features[:, 17]
    police_grouping = features[:, 19]
    active_incidents = features[:, 16]
    town_security = features[:, 21]

    labels[:] = 0
    labels[recent_attack > 0.58] = 1
    labels[(threat > 0.78) & (exposure > 0.42)] = 1
    labels[(bandits_in_town > 0.55) & (police_near_threat < 0.46)] = 2
    labels[(exposure > 0.48) & (town_security < 0.5)] = 3
    labels[(bandits_near_players > 0.58) & (threat > 0.48) & (police_near_threat < 0.42)] = 4
    labels[(police_grouping < 0.2) & (active_incidents > 0.32) & (threat < 0.72)] = 5

    desired = regimes
    for index in range(samples):
        if rng.random() < 0.78:
            labels[index] = desired[index]

    values = np.clip(
        0.25 + 0.28 * features[:, 21] + 0.22 * features[:, 14] - 0.18 * threat - 0.15 * exposure,
        0.0,
        1.0,
    ).astype(np.float32)
    return features, labels, values, regimes

def generate_role_datasets(episodes=960, steps=14, seed=41721):
    features, labels, values, scenario_ids = generate_dataset(episodes, steps, seed)
    datasets = {}
    for offset, (role, scenarios) in enumerate(ROLE_SCENARIOS.items()):
        indices = [SCENARIOS.index(name) for name in scenarios]
        mask = np.isin(scenario_ids, indices)
        role_labels = labels[mask].copy()
        if role == "Citizen":
            role_labels[role_labels == 4] = 1
        datasets[role] = (
            features[mask],
            role_labels,
            values[mask],
            scenario_ids[mask],
        )
    return datasets

def validate_training_data():
    features, labels, values, regimes = generate_supervisor_dataset(6000, 41731)
    assert features.shape == (6000, len(SUPERVISOR_FEATURES))
    assert labels.shape == (6000,)
    assert values.shape == (6000,)
    assert set(labels.tolist()) == set(range(len(SUPERVISOR_ACTIONS)))
    assert set(regimes.tolist()) == set(range(len(SUPERVISOR_ACTIONS)))
    role_sets = generate_role_datasets(420, 8, 12345)
    assert set(role_sets) == set(ROLE_SCENARIOS)
    for role, dataset in role_sets.items():
        assert len(dataset[0]) > 100
        assert dataset[0].shape[1] == len(SUPERVISOR_FEATURES)
        assert set(dataset[1].tolist()).issubset(set(range(6)))
    return True

if __name__ == "__main__":
    validate_training_data()
    print("PASS: supervisor dataset and Citizen/Bandit/Police specialist datasets.")
