from __future__ import annotations

import argparse
import json
from pathlib import Path

import torch
from torch import nn

from klod.neuro.graph_data import discover_graph_maps, load_graph_collection
from klod.neuro.model import NestedConnectomeEncoder


def _link_loss(states: torch.Tensor, edge_index: torch.Tensor, generator: torch.Generator) -> torch.Tensor:
    if edge_index.shape[1] == 0:
        return states.sum() * 0.0
    device = states.device
    count = min(4096, edge_index.shape[1])
    selected = torch.randperm(edge_index.shape[1], generator=generator, device="cpu")[:count].to(device)
    positive = edge_index[:, selected]
    node_count = states.shape[0]
    negative = torch.randint(node_count, (2, count), generator=generator, device="cpu").to(device)
    diagonal = negative[0] == negative[1]
    negative[1, diagonal] = (negative[1, diagonal] + 1) % node_count
    positive_logits = (states[positive[0]] * states[positive[1]]).sum(dim=-1) / (states.shape[-1] ** 0.5)
    negative_logits = (states[negative[0]] * states[negative[1]]).sum(dim=-1) / (states.shape[-1] ** 0.5)
    logits = torch.cat([positive_logits, negative_logits])
    labels = torch.cat([torch.ones_like(positive_logits), torch.zeros_like(negative_logits)])
    return nn.functional.binary_cross_entropy_with_logits(logits, labels)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--catalog", type=Path, default=Path("configs/neuro/connectome_catalog.json"))
    parser.add_argument("--graph-root", type=Path, default=Path("data/neuro/graphs"))
    parser.add_argument("--output", type=Path, default=Path("outputs/neuro_pretrain/neuro_encoder.pt"))
    parser.add_argument("--device", choices=["auto", "cpu", "cuda"], default="auto")
    parser.add_argument("--hidden-dim", type=int, default=64)
    parser.add_argument("--max-nodes", type=int, default=10000)
    parser.add_argument("--max-edges", type=int, default=100000)
    parser.add_argument("--epochs", type=int, default=8)
    parser.add_argument("--learning-rate", type=float, default=0.001)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    if args.epochs < 1 or args.hidden_dim < 16:
        raise SystemExit("epochs must be positive and hidden_dim must be at least 16.")
    if args.device == "cuda" and not torch.cuda.is_available():
        raise SystemExit("CUDA was requested but is unavailable.")
    device = torch.device("cuda" if args.device == "cuda" or (
        args.device == "auto" and torch.cuda.is_available()) else "cpu")
    torch.manual_seed(args.seed)
    map_ids = discover_graph_maps(args.catalog, args.graph_root)
    graphs = load_graph_collection(
        map_ids,
        args.graph_root,
        max_nodes_per_map=args.max_nodes,
        max_edges_per_map=args.max_edges,
        seed=args.seed,
        device=device,
    )
    encoder = NestedConnectomeEncoder(
        map_ids=map_ids,
        input_dim=10,
        hidden_dim=args.hidden_dim,
    ).to(device)
    optimizer = torch.optim.AdamW(encoder.parameters(), lr=args.learning_rate, weight_decay=1e-4)
    presets = list(encoder.preset_names)
    generator = torch.Generator(device="cpu").manual_seed(args.seed)
    history = []

    encoder.train()
    for epoch in range(args.epochs):
        optimizer.zero_grad(set_to_none=True)
        preset = presets[epoch % len(presets)]
        _, extra = encoder(graphs, preset=preset)
        losses = []
        for map_id in map_ids:
            states = extra["map_node_states"][map_id]
            edges = graphs[map_id]["edge_index"]
            losses.append(_link_loss(states, edges, generator))
        loss = torch.stack(losses).mean()
        if not torch.isfinite(loss):
            raise RuntimeError(f"Non-finite connectome pretraining loss at epoch {epoch + 1}.")
        loss.backward()
        torch.nn.utils.clip_grad_norm_(encoder.parameters(), 1.0)
        optimizer.step()
        history.append({"epoch": epoch + 1, "loss": float(loss.detach().cpu()), "preset": preset})
        print(json.dumps(history[-1]))

    args.output.parent.mkdir(parents=True, exist_ok=True)
    torch.save(
        {
            "format_version": 1,
            "map_ids": map_ids,
            "input_dim": 10,
            "hidden_dim": args.hidden_dim,
            "preset_names": presets,
            "encoder_state": encoder.state_dict(),
            "history": history,
            "graphs": {map_id: graphs[map_id]["metadata"] for map_id in map_ids},
            "objective": "sampled positive-vs-random-negative connectome edge prediction",
            "training_device": str(device),
        },
        args.output,
    )
    print(json.dumps({
        "saved_to": str(args.output),
        "map_count": len(map_ids),
        "training_device": str(device),
        "final_loss": history[-1]["loss"],
    }, indent=2))


if __name__ == "__main__":
    main()
