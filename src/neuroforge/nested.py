"""Literal recursive containment for connectome maps.

A map is a graph with its own coordinate frame. A parent contains a child map
as a bounded volume; the child is not flattened into the parent's neuron list.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


class NestingError(ValueError):
    pass


@dataclass
class NeuralMap:
    map_id: str
    organism: str
    dataset: str
    scale: float
    neurons: int
    synapses: int
    coverage: str
    license: str
    metadata: dict[str, Any] = field(default_factory=dict)
    children: list["NeuralMap"] = field(default_factory=list)

    def add_child(self, child: "NeuralMap") -> None:
        if child is self:
            raise NestingError("A map cannot contain itself.")
        if child.scale >= self.scale:
            raise NestingError(
                f"Child scale ({child.scale}) must be smaller than parent ({self.scale})."
            )
        if any(existing.map_id == child.map_id for existing in self.children):
            raise NestingError(f"Duplicate child map: {child.map_id}")
        self.children.append(child)

    def validate(self, ancestors: set[int] | None = None) -> None:
        ancestors = set() if ancestors is None else ancestors
        identity = id(self)
        if identity in ancestors:
            raise NestingError("Containment cycle detected.")
        if self.scale <= 0 or self.neurons < 0 or self.synapses < 0:
            raise NestingError(f"Invalid dimensions or counts in {self.map_id}.")
        next_ancestors = ancestors | {identity}
        seen: set[str] = set()
        for child in self.children:
            if child.map_id in seen:
                raise NestingError(f"Duplicate child map: {child.map_id}")
            seen.add(child.map_id)
            if child.scale >= self.scale:
                raise NestingError("Every child must be strictly smaller than its parent.")
            child.validate(next_ancestors)

    def to_dict(self) -> dict[str, Any]:
        return {
            "map_id": self.map_id,
            "organism": self.organism,
            "dataset": self.dataset,
            "scale": self.scale,
            "neurons": self.neurons,
            "synapses": self.synapses,
            "coverage": self.coverage,
            "license": self.license,
            "metadata": self.metadata,
            "children": [child.to_dict() for child in self.children],
        }


@dataclass
class NestedConnectome:
    root: NeuralMap
    bridge_edges: list[dict[str, Any]] = field(default_factory=list)

    def validate(self) -> None:
        self.root.validate()
        known = self._ids(self.root)
        for edge in self.bridge_edges:
            if edge.get("source_map") not in known or edge.get("target_map") not in known:
                raise NestingError("Bridge edge references an unknown map.")
            if edge["source_map"] == edge["target_map"]:
                raise NestingError("Cross-map bridge must connect distinct maps.")
            if not edge.get("kind"):
                raise NestingError("Bridge edges require an explicit kind.")

    @staticmethod
    def _ids(node: NeuralMap) -> set[str]:
        result = {node.map_id}
        for child in node.children:
            result.update(NestedConnectome._ids(child))
        return result

    def to_dict(self) -> dict[str, Any]:
        self.validate()
        return {"root": self.root.to_dict(), "bridge_edges": self.bridge_edges}


def build_nested_chain(maps: list[NeuralMap]) -> NestedConnectome:
    """Build a strict largest-to-smallest chain, without merging graph contents."""
    if not maps:
        raise NestingError("At least one map is required.")
    ordered = sorted(maps, key=lambda item: item.scale, reverse=True)
    if len({item.map_id for item in ordered}) != len(ordered):
        raise NestingError("Map IDs must be unique.")
    for parent, child in zip(ordered, ordered[1:]):
        parent.add_child(child)
    result = NestedConnectome(ordered[0])
    result.validate()
    return result
