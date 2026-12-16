from __future__ import annotations

import argparse
import hashlib
import json
import urllib.request
from pathlib import Path

import numpy as np
import pyarrow.feather as feather


RECORD = "https://zenodo.org/records/10676866"
FILES = {
    "proofread_connections_783.feather": {
        "url": f"{RECORD}/files/proofread_connections_783.feather?download=1",
        "md5": "f48f972d262323a102aed49af1396b8a",
    },
    "proofread_root_ids_783.npy": {
        "url": f"{RECORD}/files/proofread_root_ids_783.npy?download=1",
        "md5": "e0e6c19732fd8c7a4e39a2d170105421",
    },
}
NEUROTRANSMITTERS = ("gaba_avg", "ach_avg", "glut_avg", "oct_avg", "ser_avg", "da_avg")


def md5_file(path: Path) -> str:
    digest = hashlib.md5()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(8 * 1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def download_verified(name: str, destination: Path) -> None:
    spec = FILES[name]
    destination.parent.mkdir(parents=True, exist_ok=True)
    if destination.is_file() and md5_file(destination) == spec["md5"]:
        print(f"Verified cached file: {destination}")
        return
    temporary = destination.with_suffix(destination.suffix + ".part")
    request = urllib.request.Request(
        spec["url"],
        headers={"User-Agent": "KLOD-Neuro-Connectome-Importer/1.0"},
    )
    try:
        with urllib.request.urlopen(request, timeout=90) as response, temporary.open("wb") as output:
            while True:
                block = response.read(8 * 1024 * 1024)
                if not block:
                    break
                output.write(block)
        actual = md5_file(temporary)
        if actual != spec["md5"]:
            raise ValueError(f"{name} checksum mismatch: expected {spec['md5']}, got {actual}")
        temporary.replace(destination)
    except Exception:
        temporary.unlink(missing_ok=True)
        raise


def _numpy_column(table, name: str, dtype):
    if name not in table.column_names:
        raise ValueError(f"FlyWire release is missing required column: {name}")
    return table[name].combine_chunks().to_numpy(zero_copy_only=False).astype(dtype, copy=False)


def import_flywire(cache_dir: Path, output_root: Path) -> dict:
    connection_path = cache_dir / "proofread_connections_783.feather"
    root_path = cache_dir / "proofread_root_ids_783.npy"
    for name in FILES:
        path = cache_dir / name
        if not path.exists() or md5_file(path) != FILES[name]["md5"]:
            download_verified(name, path)

    root_ids = np.load(root_path, allow_pickle=False).astype(np.uint64, copy=False)
    order = np.argsort(root_ids)
    sorted_ids = root_ids[order]
    if np.unique(sorted_ids).size != sorted_ids.size:
        raise ValueError("FlyWire root IDs contain duplicates.")

    table = feather.read_table(connection_path, memory_map=True)
    pre_raw = _numpy_column(table, "pre_pt_root_id", np.uint64)
    post_raw = _numpy_column(table, "post_pt_root_id", np.uint64)
    syn_count = _numpy_column(table, "syn_count", np.float32)
    source_indices = np.searchsorted(sorted_ids, pre_raw)
    target_indices = np.searchsorted(sorted_ids, post_raw)
    valid = (
        (source_indices < sorted_ids.size)
        & (target_indices < sorted_ids.size)
    )
    safe_source = np.minimum(source_indices, sorted_ids.size - 1)
    safe_target = np.minimum(target_indices, sorted_ids.size - 1)
    valid &= (sorted_ids[safe_source] == pre_raw) & (sorted_ids[safe_target] == post_raw)
    source_indices = source_indices[valid].astype(np.int32, copy=False)
    target_indices = target_indices[valid].astype(np.int32, copy=False)
    weights = np.maximum(syn_count[valid], 0.0).astype(np.float32, copy=False)

    neuron_count = sorted_ids.size
    out_degree = np.bincount(source_indices, minlength=neuron_count).astype(np.float32)
    in_degree = np.bincount(target_indices, minlength=neuron_count).astype(np.float32)
    out_synapses = np.bincount(source_indices, weights=weights, minlength=neuron_count).astype(np.float32)
    in_synapses = np.bincount(target_indices, weights=weights, minlength=neuron_count).astype(np.float32)

    feature_columns = []
    for name in NEUROTRANSMITTERS:
        if name in table.column_names:
            probabilities = _numpy_column(table, name, np.float32)[valid]
            weighted_sum = np.bincount(
                source_indices,
                weights=np.clip(probabilities, 0.0, 1.0) * weights,
                minlength=neuron_count,
            ).astype(np.float32)
            feature_columns.append(weighted_sum / np.maximum(out_synapses, 1.0))
        else:
            feature_columns.append(np.zeros(neuron_count, dtype=np.float32))

    node_features = np.column_stack([
        np.log1p(in_degree),
        np.log1p(out_degree),
        np.log1p(in_synapses),
        np.log1p(out_synapses),
        *feature_columns,
    ]).astype(np.float32, copy=False)
    edge_index = np.vstack([source_indices, target_indices]).astype(np.int32, copy=False)
    edge_type = np.zeros(weights.shape[0], dtype=np.uint8)

    destination = output_root / "flywire_fafb_female_v783"
    destination.mkdir(parents=True, exist_ok=True)
    graph_path = destination / "graph.npz"
    np.savez_compressed(
        graph_path,
        node_ids=sorted_ids,
        node_features=node_features,
        edge_index=edge_index,
        edge_weight=weights,
        edge_type=edge_type,
    )
    metadata = {
        "map_id": "flywire_fafb_female_v783",
        "species": "Drosophila melanogaster",
        "dataset": "FlyWire FAFB adult female whole-brain connectome",
        "version": "783",
        "scope": "adult female whole brain including optic lobes",
        "neuron_count": int(neuron_count),
        "edge_records": int(weights.size),
        "synapse_count": int(round(float(weights.sum()))),
        "synapse_count_sum": int(round(float(weights.sum()))),
        "gap_junction_count": 0,
        "connection_pair_count": None,
        "edge_record_semantics": "one record per pre/post/neuropil row; repeated neuron pairs across neuropils are retained",
        "node_feature_dim": int(node_features.shape[1]),
        "edge_types": {"0": "chemical_synapse"},
        "license": "CC-BY-4.0 as stated by the Zenodo/VFB static release; preserve attribution and recheck consortium terms before redistribution",
        "source_record": RECORD,
        "source_files": {
            name: {
                "url": FILES[name]["url"],
                "md5": FILES[name]["md5"],
            }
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
    parser.add_argument("--dataset", choices=["flywire-fafb-v783"], default="flywire-fafb-v783")
    parser.add_argument("--cache-dir", type=Path, default=Path("data/raw/flywire_fafb_v783"))
    parser.add_argument("--output-root", type=Path, default=Path("data/neuro/graphs"))
    args = parser.parse_args()
    result = import_flywire(args.cache_dir, args.output_root)
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
