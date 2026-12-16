from __future__ import annotations

import math
from typing import Any

import torch
from torch import nn


class ConnectomeMapEncoder(nn.Module):
    def __init__(self, input_dim: int, hidden_dim: int):
        super().__init__()
        self.input_projection = nn.Linear(input_dim, hidden_dim)
        self.child_projection = nn.Linear(hidden_dim, hidden_dim, bias=False)
        self.message_projection = nn.Linear(hidden_dim, hidden_dim, bias=False)
        self.update = nn.GRUCell(hidden_dim, hidden_dim)
        self.normalization = nn.LayerNorm(hidden_dim)
        self.pool_score = nn.Linear(hidden_dim, 1)

    def forward(
        self,
        node_features: torch.Tensor,
        edge_index: torch.Tensor,
        edge_weight: torch.Tensor | None = None,
        child_context: torch.Tensor | None = None,
    ) -> tuple[torch.Tensor, torch.Tensor]:
        if node_features.ndim != 2 or node_features.shape[0] == 0:
            raise ValueError("node_features must be a non-empty [nodes, features] tensor.")
        if edge_index.ndim != 2 or edge_index.shape[0] != 2:
            raise ValueError("edge_index must have shape [2, edges].")
        if edge_index.dtype != torch.long:
            raise ValueError("edge_index must use torch.long indices.")

        hidden = self.input_projection(node_features)
        if child_context is not None:
            hidden = hidden + self.child_projection(child_context).unsqueeze(0)

        if edge_index.shape[1]:
            source, target = edge_index[0], edge_index[1]
            if torch.any(source < 0) or torch.any(target < 0):
                raise ValueError("Edge indices cannot be negative.")
            if torch.any(source >= hidden.shape[0]) or torch.any(target >= hidden.shape[0]):
                raise ValueError("Edge index exceeds the neuron count.")

            if edge_weight is None:
                weights = hidden.new_ones((edge_index.shape[1], 1))
            else:
                if edge_weight.ndim != 1 or edge_weight.shape[0] != edge_index.shape[1]:
                    raise ValueError("edge_weight must contain one value per edge.")
                weights = edge_weight.to(device=hidden.device, dtype=hidden.dtype).unsqueeze(-1)

            messages = self.message_projection(hidden.index_select(0, source)) * weights
            aggregated = torch.zeros_like(hidden)
            aggregated.index_add_(0, target, messages)

            degree = hidden.new_zeros((hidden.shape[0], 1))
            degree.index_add_(0, target, weights.abs())
            aggregated = aggregated / degree.clamp_min(1.0)

            hidden = self.update(aggregated, hidden)

        hidden = self.normalization(hidden)
        scores = self.pool_score(hidden).squeeze(-1)
        attention = torch.softmax(scores, dim=0)
        pooled = torch.sum(hidden * attention.unsqueeze(-1), dim=0)
        return hidden, pooled


class NestedConnectomeEncoder(nn.Module):
    """Encode a largest-to-smallest cube chain without flattening its graphs.

    Each child map is processed first. Its summary is passed into the enclosing
    map as context. A preset then attends over the per-map summaries.
    """

    def __init__(
        self,
        map_ids: list[str],
        input_dim: int,
        hidden_dim: int = 256,
        preset_names: list[str] | None = None,
    ):
        super().__init__()
        if not map_ids or len(map_ids) != len(set(map_ids)):
            raise ValueError("map_ids must be a non-empty list of unique IDs.")
        self.map_ids = list(map_ids)
        self.preset_names = preset_names or [
            "executive_cortex",
            "sensory_cortex",
            "hippocampal_memory",
            "cerebellar_predictor",
            "basal_ganglia_selector",
            "brainstem_reflex",
            "limbic_value",
            "motor_sequence",
            "insect_mushroom_body",
            "insect_central_complex",
            "cephalopod_distributed_control",
        ]
        self.encoders = nn.ModuleList([
            ConnectomeMapEncoder(input_dim, hidden_dim) for _ in self.map_ids
        ])
        self.preset_embedding = nn.Embedding(len(self.preset_names), hidden_dim)
        self.context_key = nn.Linear(hidden_dim, hidden_dim, bias=False)
        self.context_value = nn.Linear(hidden_dim, hidden_dim, bias=False)
        self.output_norm = nn.LayerNorm(hidden_dim)

    def forward(
        self,
        graphs: dict[str, dict[str, torch.Tensor]],
        preset: str = "executive_cortex",
    ) -> tuple[torch.Tensor, dict[str, torch.Tensor]]:
        if preset not in self.preset_names:
            raise ValueError(f"Unknown neural preset: {preset}")
        missing = [map_id for map_id in self.map_ids if map_id not in graphs]
        if missing:
            raise ValueError("Missing connectome graph inputs: " + ", ".join(missing))

        preset_index = self.preset_names.index(preset)
        device = next(self.parameters()).device
        query = self.preset_embedding(
            torch.tensor(preset_index, dtype=torch.long, device=device)
        )

        contexts: list[torch.Tensor | None] = [None] * len(self.map_ids)
        child_context: torch.Tensor | None = None
        for index in reversed(range(len(self.map_ids))):
            graph = graphs[self.map_ids[index]]
            _, pooled = self.encoders[index](
                node_features=graph["node_features"],
                edge_index=graph["edge_index"],
                edge_weight=graph.get("edge_weight"),
                child_context=child_context,
            )
            contexts[index] = pooled
            child_context = pooled

        stacked = torch.stack([item for item in contexts if item is not None], dim=0)
        scores = torch.mv(self.context_key(stacked), query) / math.sqrt(stacked.shape[-1])
        weights = torch.softmax(scores, dim=0)
        values = self.context_value(stacked)
        global_context = self.output_norm(torch.sum(values * weights.unsqueeze(-1), dim=0))
        per_map = {map_id: contexts[index] for index, map_id in enumerate(self.map_ids)}
        return global_context, {
            "map_contexts": per_map,
            "preset_attention": weights,
        }
