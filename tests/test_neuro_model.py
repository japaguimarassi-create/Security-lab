import pytest

torch = pytest.importorskip("torch")

from klod.neuro.model import NestedConnectomeEncoder


def test_nested_encoder_propagates_from_inner_map_to_outer_map():
    model = NestedConnectomeEncoder(["outer", "inner"], input_dim=3, hidden_dim=8)
    graphs = {
        "outer": {
            "node_features": torch.randn(4, 3),
            "edge_index": torch.tensor([[0, 1, 2], [1, 2, 3]], dtype=torch.long),
            "edge_weight": torch.ones(3),
        },
        "inner": {
            "node_features": torch.randn(2, 3),
            "edge_index": torch.tensor([[0], [1]], dtype=torch.long),
            "edge_weight": torch.ones(1),
        },
    }
    context, details = model(graphs, preset="hippocampal_memory")
    assert context.shape == (8,)
    assert details["preset_attention"].shape == (2,)
    assert set(details["map_contexts"]) == {"outer", "inner"}
    assert torch.isfinite(context).all()
