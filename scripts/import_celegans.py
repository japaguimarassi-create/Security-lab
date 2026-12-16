from __future__ import annotations

import argparse
import hashlib
import json
import urllib.request
from pathlib import Path

import numpy as np


SOURCE_REPOSITORY = "https://github.com/shlizee/C-elegans-Neural-Interactome"
SOURCE_COMMIT = "bdb94ca174980e46777f7b1936f539903c688719"
FILES = ("chem.json", "gap.json", "emask.npy")


def download_file(name: str, destination: Path) -> None:
    if name not in FILES:
        raise ValueError(f"Unsupported source file: {name}")
    url = (
        f"https://raw.githubusercontent.com/shlizee/C-elegans-Neural-Interactome/"
        f"{SOURCE_COMMIT}/{name}"
    )
    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary = destination.with_suffix(destination.suffix + ".part")
    request = urllib.request.Request(
        url,
        headers={"User-Agent": "KLOD-Neuro-Connectome-Importer/1.0"},
    )
    try:
        with urllib.request.urlopen(request, timeout=60) as response, temporary.open("wb") as output:
            output.write(response.read())
        if temporary.stat().st_size == 0:
            raise ValueError(f"Downloaded an empty source file: {name}")
        temporary.replace(destination)
    except Exception:
        temporary.unlink(missing_ok=True)
        raise


def read_source(cache_dir: Path) -> tuple[dict, dict, np.ndarray]:
    for name in FILES:
        path = cache_dir / name
        if not path.is_file():
            download_file(name, path)
    chemical = json.loads((cache_dir / "chem.json").read_text(encoding="utf-8"))
    electrical = json.loads((cache_dir / "gap.json").read_text(encoding="utf-8"))
    inhibitory = np.load(cache_dir / "emask.npy", allow_pickle=False)
    return chemical, electrical, inhibitory


def _edges(document: dict, node_count: int, label: str) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    links = document.get("links")
    if not isinstance(links, list):
        raise ValueError(f"{label} source does not contain a links array.")
    if not links:
        return (
            np.empty((2, 0), dtype=np.int32),
            np.empty((0,), dtype=np.float32),
            np.empty((0,), dtype=np.int64),
        )
    sources = np.asarray([int(item["source"]) for item in links], dtype=np.int64)
    targets = np.asarray([int(item["target"]) for item in links], dtype=np.int64)
    weights = np.asarray([float(item["value"]) for item in links], dtype=np.float32)
    if (
        np.any(sources < 0) or np.any(targets < 0)
        or np.any(sources >= node_count) or np.any(targets >= node_count)
        or np.any(~np.isfinite(weights)) or np.any(weights <= 0)
    ):
        raise ValueError(f"{label} source contains invalid edge indices or weights.")
    return np.vstack([sources, targets]).astype(np.int32), weights, sources


def import_celegans(cache_dir: Path, output_root: Path) -> dict:
    chemical, electrical, inhibitory_mask = read_source(cache_dir)
    nodes = chemical.get("nodes")
    gap_nodes = electrical.get("nodes")
    if not isinstance(nodes, list) or not isinstance(gap_nodes, list):
        raise ValueError("Both chemical and electrical source files must include node arrays.")
    names = [str(node.get("name", "")) for node in nodes]
    gap_names = [str(node.get("name", "")) for node in gap_nodes]
    if len(names) != 279 or names != gap_names or any(not name for name in names):
        raise ValueError(
            "The pinned headless source must contain the same 279 named neurons in both edge tables."
        )
    if len(set(names)) != len(names):
        raise ValueError("Neuron labels are not unique.")
    inhibitory = np.asarray(inhibitory_mask)
    if inhibitory.ndim != 2 or inhibitory.shape[0] != len(nodes) or inhibitory.shape[1] < 1:
        raise ValueError("The inhibitory-neuron mask does not match the 279-node source.")
    inhibitory = inhibitory[:, 0].astype(bool, copy=False)

    chemical_edges, chemical_weights, chemical_sources = _edges(
        chemical, len(nodes), "chemical"
    )
    electrical_edges, electrical_weights, _ = _edges(
        electrical, len(nodes), "electrical"
    )
    chemical_types = np.where(inhibitory[chemical_sources], 2, 0).astype(np.uint8)
    electrical_types = np.ones(electrical_weights.shape[0], dtype=np.uint8)

    edge_index = np.concatenate([chemical_edges, electrical_edges], axis=1)
    edge_weight = np.concatenate([chemical_weights, electrical_weights])
    edge_type = np.concatenate([chemical_types, electrical_types])

    node_count = len(nodes)
    in_chemical = np.bincount(chemical_edges[1], minlength=node_count).astype(np.float32)
    out_chemical = np.bincount(chemical_edges[0], minlength=node_count).astype(np.float32)
    in_chemical_weight = np.bincount(
        chemical_edges[1], weights=chemical_weights, minlength=node_count
    ).astype(np.float32)
    out_chemical_weight = np.bincount(
        chemical_edges[0], weights=chemical_weights, minlength=node_count
    ).astype(np.float32)
    in_electrical = np.bincount(electrical_edges[1], minlength=node_count).astype(np.float32)
    out_electrical = np.bincount(electrical_edges[0], minlength=node_count).astype(np.float32)
    in_electrical_weight = np.bincount(
        electrical_edges[1], weights=electrical_weights, minlength=node_count
    ).astype(np.float32)
    out_electrical_weight = np.bincount(
        electrical_edges[0], weights=electrical_weights, minlength=node_count
    ).astype(np.float32)
    positions = np.asarray(
        [[float(node.get("x", 0)), float(node.get("y", 0))] for node in nodes],
        dtype=np.float32,
    )
    ranges = np.maximum(positions.max(axis=0) - positions.min(axis=0), 1.0)
    normalized_positions = (positions - positions.min(axis=0)) / ranges

    features = np.column_stack([
        np.log1p(in_chemical),
        np.log1p(out_chemical),
        np.log1p(in_chemical_weight),
        np.log1p(out_chemical_weight),
        np.log1p(in_electrical),
        np.log1p(out_electrical),
        np.log1p(in_electrical_weight),
        np.log1p(out_electrical_weight),
        normalized_positions[:, 0],
        normalized_positions[:, 1],
    ]).astype(np.float32, copy=False)

    map_id = "celegans_neural_interactome_headless_279"
    destination = output_root / map_id
    destination.mkdir(parents=True, exist_ok=True)
    graph_path = destination / "graph.npz"
    np.savez_compressed(
        graph_path,
        node_ids=np.arange(node_count, dtype=np.uint16),
        node_features=features,
        edge_index=edge_index,
        edge_weight=edge_weight,
        edge_type=edge_type,
    )
    metadata = {
        "map_id": map_id,
        "species": "Caenorhabditis elegans",
        "dataset": "C. elegans Neural Interactome headless network",
        "version": SOURCE_COMMIT,
        "scope": "279-neuron headless neural network; partial nervous-system map, not the complete 302-neuron hermaphrodite connectome",
        "completeness": "partial_headless_neural_network",
        "neuron_count": node_count,
        "chemical_edge_records": int(chemical_weights.size),
        "electrical_edge_records": int(electrical_weights.size),
        "putative_inhibitory_chemical_edge_records": int(np.count_nonzero(chemical_types == 2)),
        "chemical_weight_sum": float(chemical_weights.sum()),
        "electrical_weight_sum": float(electrical_weights.sum()),
        "chemical_synapse_count": int(round(float(chemical_weights.sum()))),
        "synapse_count": int(round(float(chemical_weights.sum()))),
        "gap_junction_count": int(round(float(electrical_weights.sum()))),
        "node_labels": names,
        "node_feature_dim": int(features.shape[1]),
        "edge_types": {
            "0": "putative_excitatory_chemical_synapse",
            "1": "electrical_gap_junction",
            "2": "putative_inhibitory_chemical_synapse",
        },
        "inhibition_note": "The source emask marks putative inhibitory neurons; its original paper/code describes the polarity assignment as a hypothesis. Preserve the 'putative' qualifier.",
        "source_repository": SOURCE_REPOSITORY,
        "source_commit": SOURCE_COMMIT,
        "source_license": "BSD-3-Clause",
        "source_citation": "Kim, Leahy & Shlizerman, Neural Interactome: Interactive Simulation of a Neuronal System, Frontiers in Computational Neuroscience (2019), https://doi.org/10.3389/fncom.2019.00008",
        "source_files": {
            name: f"https://raw.githubusercontent.com/shlizee/C-elegans-Neural-Interactome/{SOURCE_COMMIT}/{name}"
            for name in FILES
        },
        "graph_file": str(graph_path),
    }
    (destination / "metadata.json").write_text(
        json.dumps(metadata, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return metadata


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dataset", choices=["celegans-headless-279"], default="celegans-headless-279")
    parser.add_argument("--cache-dir", type=Path, default=Path("data/raw/celegans_headless_279"))
    parser.add_argument("--output-root", type=Path, default=Path("data/neuro/graphs"))
    args = parser.parse_args()
    result = import_celegans(args.cache_dir, args.output_root)
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
