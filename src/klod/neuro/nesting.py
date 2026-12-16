from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class ConnectomeMap:
    id: str
    species: str
    scope: str
    neuron_count: int
    synapse_count: int | None
    completeness: str
    source_url: str
    version: str
    license: str
    notes: str = ""
    connection_count: int | None = None
    gap_junction_count: int | None = None

    @property
    def scale_units(self) -> int:
        edge_count = self.synapse_count if self.synapse_count is not None else (self.connection_count or 0)
        return max(1, self.neuron_count + edge_count + (self.gap_junction_count or 0))

    @property
    def scale_basis(self) -> str:
        if self.synapse_count is not None:
            return "neurons+chemical_synapses+gap_junctions"
        if self.connection_count is not None:
            return "neurons+connection_pairs_proxy+gap_junctions"
        return "neurons_only_lower_bound"

    @property
    def intrinsic_side(self) -> float:
        return self.scale_units ** (1.0 / 3.0)

    @classmethod
    def from_dict(cls, item: dict[str, Any]) -> "ConnectomeMap":
        return cls(
            id=str(item["id"]),
            species=str(item["species"]),
            scope=str(item["scope"]),
            neuron_count=int(item["neuron_count"]),
            synapse_count=int(item["synapse_count"]) if item.get("synapse_count") is not None else None,
            completeness=str(item["completeness"]),
            source_url=str(item["source_url"]),
            version=str(item.get("version", "unspecified")),
            license=str(item.get("license", "verify_at_source")),
            notes=str(item.get("notes", "")),
            connection_count=int(item["connection_count"]) if item.get("connection_count") is not None else None,
            gap_junction_count=int(item["gap_junction_count"]) if item.get("gap_junction_count") is not None else None,
        )


@dataclass(frozen=True)
class NestedCube:
    map: ConnectomeMap
    side_length: float
    child: "NestedCube | None" = None

    def to_dict(self, depth: int = 0) -> dict[str, Any]:
        return {
            "depth": depth,
            "map_id": self.map.id,
            "species": self.map.species,
            "scope": self.map.scope,
            "size_units": self.map.scale_units,
            "scale_basis": self.map.scale_basis,
            "connection_count": self.map.connection_count,
            "gap_junction_count": self.map.gap_junction_count,
            "side_length": round(self.side_length, 8),
            "completeness": self.map.completeness,
            "source_url": self.map.source_url,
            "version": self.map.version,
            "license": self.map.license,
            "notes": self.map.notes,
            "child": self.child.to_dict(depth + 1) if self.child else None,
        }


def load_catalog(
    path: str | Path,
    graph_root: str | Path | None = None,
) -> list[ConnectomeMap]:
    raw = json.loads(Path(path).read_text(encoding="utf-8"))
    records = raw.get("records", raw.get("connectomes", [])) if isinstance(raw, dict) else raw
    root = Path(graph_root) if graph_root is not None else None
    ready = []
    for record in records:
        if not record.get("ingestion_ready", True):
            continue
        merged = dict(record)
        if root is not None:
            metadata_path = root / str(record["id"]) / "metadata.json"
            if metadata_path.is_file():
                metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
                for key in (
                    "species", "scope", "completeness", "version", "license",
                    "neuron_count", "synapse_count", "connection_count", "gap_junction_count"
                ):
                    if metadata.get(key) is not None:
                        merged[key] = metadata[key]
        if merged.get("neuron_count") is not None:
            ready.append(merged)
    maps = [ConnectomeMap.from_dict(record) for record in ready]
    if not maps:
        raise ValueError("The connectome catalog has no import-ready records.")
    ids = [item.id for item in maps]
    if len(ids) != len(set(ids)):
        raise ValueError("Connectome IDs must be unique.")
    for item in maps:
        if item.neuron_count < 1:
            raise ValueError(f"{item.id}: neuron_count must be positive.")
    return maps


def build_nested_cube_chain(
    maps: list[ConnectomeMap],
    outer_side: float = 1.0,
    containment_ratio: float = 0.95,
) -> NestedCube:
    """Place independent connectome maps in a single cube-within-cube chain.

    The largest graph is the outer cube and the smallest is the innermost.
    Graph size uses recorded neurons plus chemical synapses and gap junctions;
    when synapse counts are unavailable, connection-pair counts are a labelled
    proxy. The layout never merges or rewrites the source graph.
    """
    if not maps:
        raise ValueError("At least one connectome map is required.")
    if outer_side <= 0:
        raise ValueError("outer_side must be positive.")
    if not 0 < containment_ratio < 1:
        raise ValueError("containment_ratio must be between 0 and 1.")

    ordered = sorted(maps, key=lambda item: (-item.scale_units, item.id))
    largest = ordered[0].scale_units
    sized_layers: list[tuple[ConnectomeMap, float]] = []
    parent_side = outer_side

    for index, item in enumerate(ordered):
        proposed_side = outer_side * (item.scale_units / largest) ** (1.0 / 3.0)
        side = outer_side if index == 0 else min(proposed_side, parent_side * containment_ratio)
        if side <= 0:
            raise ValueError(f"{item.id}: calculated cube size is not positive.")
        sized_layers.append((item, side))
        parent_side = side

    child: NestedCube | None = None
    for item, side in reversed(sized_layers):
        child = NestedCube(map=item, side_length=side, child=child)

    if child is None:
        raise RuntimeError("Failed to build nested cube chain.")
    validate_nested_cube(child)
    return child


def flatten_nested_cube(root: NestedCube) -> list[dict[str, Any]]:
    result: list[dict[str, Any]] = []
    current: NestedCube | None = root
    depth = 0
    while current is not None:
        result.append({
            "depth": depth,
            "map_id": current.map.id,
            "size_units": current.map.scale_units,
            "side_length": current.side_length,
        })
        current = current.child
        depth += 1
    return result


def validate_nested_cube(root: NestedCube) -> None:
    current: NestedCube | None = root
    previous_side = float("inf")
    seen: set[str] = set()
    while current is not None:
        if current.map.id in seen:
            raise ValueError("A connectome map cannot contain itself.")
        seen.add(current.map.id)
        if current.side_length >= previous_side:
            raise ValueError("Every inner cube must be strictly smaller than its parent.")
        if current.side_length <= 0:
            raise ValueError("Cube side lengths must be positive.")
        previous_side = current.side_length
        current = current.child
