from __future__ import annotations

from contextlib import nullcontext
from pathlib import Path
from typing import Any

import torch
from torch import nn
from transformers import PreTrainedModel

from .model import NestedConnectomeEncoder


class NeuroConditionedCausalLM(PreTrainedModel):
    base_model_prefix = "language_model"
    def __init__(
        self,
        base_model: nn.Module,
        neuro_encoder: NestedConnectomeEncoder,
        graphs: dict[str, dict[str, Any]],
        default_preset: str = "executive_cortex",
    ):
        super().__init__(base_model.config)
        if set(neuro_encoder.map_ids) != set(graphs):
            raise ValueError("The neural encoder map IDs must match the loaded graph collection.")
        self.language_model = base_model
        self.neuro_encoder = neuro_encoder
        self.graphs = graphs
        self.default_preset = default_preset
        embedding = base_model.get_input_embeddings()
        embedding_dim = int(embedding.weight.shape[-1])
        hidden_dim = int(neuro_encoder.output_norm.normalized_shape[0])
        self.neuro_to_embedding = nn.Sequential(
            nn.Linear(hidden_dim, embedding_dim),
            nn.LayerNorm(embedding_dim),
        )
        self.neuro_encoder.to(device=embedding.weight.device, dtype=embedding.weight.dtype)
        self.neuro_to_embedding.to(device=embedding.weight.device, dtype=embedding.weight.dtype)
        self._graph_cache: dict[str, dict[str, dict[str, torch.Tensor]]] = {}

    @property
    def device(self):
        return self.language_model.get_input_embeddings().weight.device

    @property
    def dtype(self):
        return self.language_model.get_input_embeddings().weight.dtype

    @property
    def is_parallelizable(self):
        return getattr(self.language_model, "is_parallelizable", False)

    def can_generate(self) -> bool:
        return True

    def disable_adapter(self):
        if hasattr(self.language_model, "disable_adapter"):
            return self.language_model.disable_adapter()
        return nullcontext()

    def get_input_embeddings(self):
        return self.language_model.get_input_embeddings()

    def get_output_embeddings(self):
        return self.language_model.get_output_embeddings()

    def gradient_checkpointing_enable(self, *args, **kwargs):
        if hasattr(self.language_model, "gradient_checkpointing_enable"):
            return self.language_model.gradient_checkpointing_enable(*args, **kwargs)
        return None

    def gradient_checkpointing_disable(self):
        if hasattr(self.language_model, "gradient_checkpointing_disable"):
            return self.language_model.gradient_checkpointing_disable()
        return None

    def enable_input_require_grads(self):
        if hasattr(self.language_model, "enable_input_require_grads"):
            return self.language_model.enable_input_require_grads()
        return None

    def _device_graphs(self, device: torch.device) -> dict[str, dict[str, torch.Tensor]]:
        key = str(device)
        if key not in self._graph_cache:
            moved: dict[str, dict[str, torch.Tensor]] = {}
            graph_dtype = self.neuro_encoder.encoders[0].input_projection.weight.dtype
            for map_id, graph in self.graphs.items():
                moved[map_id] = {}
                for name, value in graph.items():
                    if name not in {"node_features", "edge_index", "edge_weight", "edge_type"}:
                        continue
                    if name in {"node_features", "edge_weight"}:
                        moved[map_id][name] = value.to(
                            device=device, dtype=graph_dtype, non_blocking=True
                        )
                    else:
                        moved[map_id][name] = value.to(device=device, non_blocking=True)
            self._graph_cache[key] = moved
        return self._graph_cache[key]

    def neural_prefix(self, batch_size: int, preset: str | None = None) -> torch.Tensor:
        if batch_size < 1:
            raise ValueError("batch_size must be positive.")
        selected_preset = preset or self.default_preset
        embedding_device = self.device
        graphs = self._device_graphs(embedding_device)
        context, _ = self.neuro_encoder(graphs, preset=selected_preset)
        projected = self.neuro_to_embedding(context.to(dtype=self.dtype))
        return projected.reshape(1, 1, -1).expand(batch_size, 1, -1)

    def forward(
        self,
        input_ids: torch.Tensor | None = None,
        attention_mask: torch.Tensor | None = None,
        inputs_embeds: torch.Tensor | None = None,
        labels: torch.Tensor | None = None,
        neural_preset: str | None = None,
        **kwargs,
    ):
        if input_ids is None and inputs_embeds is None:
            raise ValueError("input_ids or inputs_embeds are required.")
        if inputs_embeds is None:
            inputs_embeds = self.get_input_embeddings()(input_ids)
        batch_size, sequence_length = inputs_embeds.shape[:2]
        prefix = self.neural_prefix(batch_size, neural_preset).to(
            device=inputs_embeds.device, dtype=inputs_embeds.dtype
        )
        conditioned = torch.cat([prefix, inputs_embeds], dim=1)

        if attention_mask is None:
            attention_mask = torch.ones(
                (batch_size, sequence_length),
                dtype=torch.long,
                device=inputs_embeds.device,
            )
        prefix_mask = torch.ones(
            (batch_size, 1), dtype=attention_mask.dtype, device=attention_mask.device
        )
        conditioned_mask = torch.cat([prefix_mask, attention_mask], dim=1)
        if labels is not None:
            ignored = torch.full(
                (batch_size, 1), -100, dtype=labels.dtype, device=labels.device
            )
            labels = torch.cat([ignored, labels], dim=1)

        kwargs.pop("position_ids", None)
        kwargs.pop("cache_position", None)
        output = self.language_model(
            inputs_embeds=conditioned,
            attention_mask=conditioned_mask,
            labels=labels,
            **kwargs,
        )
        if hasattr(output, "logits"):
            output.logits = output.logits[:, 1:, :]
        return output

    @torch.no_grad()
    def generate(
        self,
        input_ids: torch.Tensor,
        attention_mask: torch.Tensor | None = None,
        neural_preset: str | None = None,
        **kwargs,
    ):
        if input_ids.ndim != 2 or input_ids.shape[1] == 0:
            raise ValueError("input_ids must be a non-empty [batch, sequence] tensor.")
        batch_size, sequence_length = input_ids.shape
        if attention_mask is None:
            attention_mask = torch.ones_like(input_ids)
        token_embeddings = self.get_input_embeddings()(input_ids)
        prefix = self.neural_prefix(batch_size, neural_preset).to(
            device=token_embeddings.device, dtype=token_embeddings.dtype
        )
        inputs_embeds = torch.cat([prefix, token_embeddings], dim=1)
        prefix_mask = torch.ones(
            (batch_size, 1), dtype=attention_mask.dtype, device=attention_mask.device
        )
        extended_mask = torch.cat([prefix_mask, attention_mask], dim=1)
        prefix_token = getattr(self.config, "bos_token_id", None)
        if prefix_token is None:
            prefix_token = getattr(self.config, "eos_token_id", 0)
        prefix_ids = torch.full(
            (batch_size, 1), int(prefix_token), dtype=input_ids.dtype, device=input_ids.device
        )
        extended_ids = torch.cat([prefix_ids, input_ids], dim=1)
        kwargs.pop("position_ids", None)
        kwargs.pop("cache_position", None)
        generated = self.language_model.generate(
            input_ids=extended_ids,
            inputs_embeds=inputs_embeds,
            attention_mask=extended_mask,
            **kwargs,
        )
        return generated[:, 1:] if isinstance(generated, torch.Tensor) else generated

    def save_pretrained(self, directory: str | Path, **kwargs) -> None:
        destination = Path(directory)
        destination.mkdir(parents=True, exist_ok=True)
        language_path = destination / "language_adapter"
        self.language_model.save_pretrained(language_path, **kwargs)
        torch.save(
            {
                "format_version": 1,
                "map_ids": list(self.neuro_encoder.map_ids),
                "hidden_dim": int(self.neuro_encoder.output_norm.normalized_shape[0]),
                "input_dim": int(self.neuro_encoder.encoders[0].input_projection.in_features),
                "preset_names": list(self.neuro_encoder.preset_names),
                "default_preset": self.default_preset,
                "neuro_encoder": self.neuro_encoder.state_dict(),
                "neuro_to_embedding": self.neuro_to_embedding.state_dict(),
            },
            destination / "neuro_adapter.pt",
        )
