from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Any

import numpy as np
import torch


FEATURE_DIM = 10


def _stable_seed(name: str, seed: int) -> int:
    digest = hashlib.sha256(name.encode("utf-8")).digest()
    return (int.from_bytes(digest[:4], "big") + int(seed)) % (2**32)


def load_graph_bundle(
    path: str | Path,
    map_id: str,
    max_nodes: int = 12000,
    max_edges: int = 120000,
    seed: int = 42,
    device: str | torch.device = "cpu",
) -> dict[str, torch.Tensor]:
    if max_nodes < 2 or max_edges < 1:
        raise ValueError("max_nodes must be >= 2 and max_edges must be positive.")
    source = Path(path)
    if not source.is_file():
        raise FileNotFoundError(f"Connectome graph not found: {source}")

    with np.load(source, allow_pickle=False) as archive:
        required = {"node_ids", "node_features", "edge_index", "edge_weight"}
        missing = sorted(required - set(archive.files))
        if missing:
            raise ValueError(f"{source} is missing graph arrays: {', '.join(missing)}")
        node_ids = np.asarray(archive["node_ids"])
        features = np.asarray(archive["node_features"], dtype=np.float32)
        edge_index = np.asarray(archive["edge_index"], dtype=np.int64)
        edge_weight = np.asarray(archive["edge_weight"], dtype=np.float32)
        edge_type = (
            np.asarray(archive["edge_type"], dtype=np.int64)
            if "edge_type" in archive.files
            else np.zeros(edge_weight.shape[0], dtype=np.int64)
        )

    if node_ids.ndim != 1 or features.ndim != 2:
        raise ValueError("node_ids must be 1D and node_features must be 2D.")
    if features.shape != (node_ids.shape[0], FEATURE_DIM):
        raise ValueError(f"node_features must have shape [nodes, {FEATURE_DIM}].")
    if edge_index.ndim != 2 or edge_index.shape[0] != 2:
        raise ValueError("edge_index must have shape [2, edges].")
    if edge_index.shape[1] != edge_weight.shape[0] or edge_type.shape[0] != edge_weight.shape[0]:
        raise ValueError("Edge indices, weights and types must have matching lengths.")
    if node_ids.shape[0] < 2:
        raise ValueError("A connectome graph must contain at least two neurons.")
    if edge_index.size and (
        edge_index.min() < 0 or edge_index.max() >= node_ids.shape[0]
    ):
        raise ValueError("edge_index contains an invalid neuron index.")

    rng = np.random.default_rng(_stable_seed(map_id, seed))
    original_nodes = node_ids.shape[0]
    selected = np.arange(original_nodes, dtype=np.int64)
    if original_nodes > max_nodes:
        selected = np.sort(rng.choice(original_nodes, size=max_nodes, replace=False))
    node_mask = np.zeros(original_nodes, dtype=bool)
    node_mask[selected] = True

    keep = node_mask[edge_index[0]] & node_mask[edge_index[1]]
    selected_edges = np.flatnonzero(keep)
    if selected_edges.size > max_edges:
        selected_edges = np.sort(rng.choice(selected_edges, size=max_edges, replace=False))

    remap = np.full(original_nodes, -1, dtype=np.int64)
    remap[selected] = np.arange(selected.size, dtype=np.int64)
    sampled_edges = remap[edge_index[:, selected_edges]]
    sampled_features = features[selected].copy()
    sampled_weights = edge_weight[selected_edges].copy()
    sampled_types = edge_type[selected_edges].copy()

    target_device = torch.device(device)
    return {
        "node_features": torch.as_tensor(sampled_features, dtype=torch.float32, device=target_device),
        "edge_index": torch.as_tensor(sampled_edges, dtype=torch.long, device=target_device),
        "edge_weight": torch.as_tensor(np.log1p(np.maximum(sampled_weights, 0.0)), dtype=torch.float32, device=target_device),
        "edge_type": torch.as_tensor(sampled_types, dtype=torch.long, device=target_device),
        "metadata": {
            "map_id": map_id,
            "source_path": str(source),
            "original_nodes": int(original_nodes),
            "original_edges": int(edge_index.shape[1]),
            "sampled_nodes": int(selected.size),
            "sampled_edges": int(selected_edges.size),
            "sampling": "deterministic_induced_subgraph",
            "seed": int(seed),
        },
    }


def discover_graph_maps(
    catalog_path: str | Path,
    graph_root: str | Path,
) -> list[str]:
    import json

    catalog = json.loads(Path(catalog_path).read_text(encoding="utf-8"))
    records = catalog.get("records", catalog.get("connectomes", []))
    root = Path(graph_root)
    from .nesting import ConnectomeMap

    imported = []
    for record in records:
        map_id = str(record.get("id", ""))
        metadata_path = root / map_id / "metadata.json"
        graph_path = root / map_id / "graph.npz"
        if not record.get("ingestion_ready", True) or not graph_path.is_file():
            continue
        merged = dict(record)
        if metadata_path.is_file():
            metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
            for key in (
                "species", "scope", "completeness", "version", "license",
                "neuron_count", "synapse_count", "connection_count", "gap_junction_count"
            ):
                if key in metadata and metadata[key] is not None:
                    merged[key] = metadata[key]
        if merged.get("neuron_count") is None:
            continue
        merged["id"] = map_id
        imported.append(ConnectomeMap.from_dict(merged))
    imported.sort(key=lambda item: (-item.scale_units, item.id))
    found = [item.id for item in imported]
    if not found:
        raise FileNotFoundError(
            f"No imported graph.npz files exist under {root}. Run scripts/import_connectomes.py first."
        )
    return found


def load_graph_collection(
    map_ids: list[str],
    graph_root: str | Path,
    max_nodes_per_map: int = 12000,
    max_edges_per_map: int = 120000,
    seed: int = 42,
    device: str | torch.device = "cpu",
) -> dict[str, dict[str, torch.Tensor]]:
    if not map_ids or len(map_ids) != len(set(map_ids)):
        raise ValueError("map_ids must be a non-empty list of unique IDs.")
    root = Path(graph_root)
    return {
        map_id: load_graph_bundle(
            root / map_id / "graph.npz",
            map_id,
            max_nodes=max_nodes_per_map,
            max_edges=max_edges_per_map,
            seed=seed,
            device=device,
        )
        for map_id in map_ids
    }
