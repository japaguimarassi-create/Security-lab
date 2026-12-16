import numpy as np
import pytest


torch = pytest.importorskip("torch")
pytest.importorskip("transformers")

from klod.neuro.graph_data import FEATURE_DIM, load_graph_bundle
from klod.neuro.model import ConnectomeMapEncoder, NestedConnectomeEncoder
from klod.neuro.bridge import NeuroConditionedCausalLM


def test_graph_bundle_samples_induced_subgraph(tmp_path):
    root = tmp_path / "graph.npz"
    np.savez_compressed(
        root,
        node_ids=np.asarray([11, 22, 33, 44], dtype=np.uint64),
        node_features=np.ones((4, FEATURE_DIM), dtype=np.float32),
        edge_index=np.asarray([[0, 1, 2, 3], [1, 2, 3, 0]], dtype=np.int32),
        edge_weight=np.asarray([1, 2, 3, 4], dtype=np.float32),
        edge_type=np.zeros(4, dtype=np.uint8),
    )
    graph = load_graph_bundle(root, "toy", max_nodes=4, max_edges=2, seed=4)
    assert graph["node_features"].shape == (4, FEATURE_DIM)
    assert graph["edge_index"].shape == (2, 2)
    assert graph["edge_type"].shape == (2,)
    assert graph["metadata"]["sampled_nodes"] == 4
    assert graph["metadata"]["sampled_edges"] == 2


class TinyLanguageModel(torch.nn.Module):
    def __init__(self):
        super().__init__()
        from transformers import PretrainedConfig

        self.embedding = torch.nn.Embedding(16, 8)
        self.output = torch.nn.Linear(8, 16)
        self.config = PretrainedConfig(
            bos_token_id=1,
            eos_token_id=2,
            max_position_embeddings=64,
            is_encoder_decoder=False,
            use_cache=False,
            vocab_size=16,
        )

    def get_input_embeddings(self):
        return self.embedding

    def get_output_embeddings(self):
        return self.output

    def forward(self, inputs_embeds, attention_mask=None, labels=None, **kwargs):
        logits = self.output(inputs_embeds)
        loss = None
        if labels is not None:
            loss = torch.nn.functional.cross_entropy(
                logits[:, :-1].reshape(-1, logits.shape[-1]),
                labels[:, 1:].reshape(-1),
                ignore_index=-100,
            )
        from types import SimpleNamespace
        return SimpleNamespace(logits=logits, loss=loss)

    def generate(self, input_ids, inputs_embeds, attention_mask=None, **kwargs):
        token = torch.full(
            (input_ids.shape[0], 1), 3, dtype=input_ids.dtype, device=input_ids.device
        )
        return torch.cat([input_ids, token], dim=1)


def make_toy_graph():
    return {
        "toy": {
            "node_features": torch.randn(4, FEATURE_DIM),
            "edge_index": torch.tensor([[0, 1, 2], [1, 2, 3]], dtype=torch.long),
            "edge_weight": torch.ones(3),
            "edge_type": torch.zeros(3, dtype=torch.long),
        }
    }


def test_neural_prefix_is_prepended_and_logits_are_aligned():
    graph = make_toy_graph()
    encoder = NestedConnectomeEncoder(["toy"], FEATURE_DIM, hidden_dim=16)
    model = NeuroConditionedCausalLM(TinyLanguageModel(), encoder, graph)
    input_ids = torch.tensor([[4, 5, 6]], dtype=torch.long)
    output = model(input_ids=input_ids, labels=input_ids)
    assert output.logits.shape == (1, 3, 16)
    assert output.loss is not None
    output.loss.backward()
    assert model.neuro_to_embedding[0].weight.grad is not None
    assert any(parameter.grad is not None for parameter in encoder.parameters())


def test_neural_generation_hides_internal_prefix_token():
    graph = make_toy_graph()
    encoder = NestedConnectomeEncoder(["toy"], FEATURE_DIM, hidden_dim=16)
    model = NeuroConditionedCausalLM(TinyLanguageModel(), encoder, graph)
    input_ids = torch.tensor([[4, 5]], dtype=torch.long)
    output = model.generate(input_ids=input_ids, max_new_tokens=1)
    assert output.tolist() == [[4, 5, 3]]


def test_putative_inhibitory_chemical_edges_have_separate_trainable_projection():
    encoder = ConnectomeMapEncoder(FEATURE_DIM, hidden_dim=16)
    nodes = torch.randn(5, FEATURE_DIM)
    edge_index = torch.tensor([[0, 1, 2], [1, 2, 3]], dtype=torch.long)
    edge_type = torch.tensor([0, 1, 2], dtype=torch.long)
    hidden, pooled = encoder(
        node_features=nodes,
        edge_index=edge_index,
        edge_weight=torch.ones(3),
        edge_type=edge_type,
    )
    (hidden.square().mean() + pooled.square().mean()).backward()
    assert encoder.inhibitory_chemical_message_projection.weight.grad is not None
    assert encoder.electrical_message_projection.weight.grad is not None
