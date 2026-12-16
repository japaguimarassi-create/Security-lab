import argparse
import json
from pathlib import Path

from klod.neuro.graph_data import discover_graph_maps
from klod.neuro.nesting import build_nested_cube_chain, flatten_nested_cube, load_catalog


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--catalog", type=Path, default=Path("configs/neuro/connectome_catalog.json"))
    parser.add_argument("--graph-root", type=Path, default=Path("data/neuro/graphs"))
    parser.add_argument("--output", type=Path, default=Path("data/neuro/nested_maps.json"))
    parser.add_argument("--require-imported", action="store_true")
    args = parser.parse_args()

    maps = load_catalog(args.catalog, graph_root=args.graph_root)
    registered_count = len(maps)
    imported_ids = []
    if args.require_imported:
        imported_ids = discover_graph_maps(args.catalog, args.graph_root)
        imported_set = set(imported_ids)
        maps = [item for item in maps if item.id in imported_set]
    if not maps:
        raise SystemExit("No connectome maps are available for the requested nesting mode.")
    root = build_nested_cube_chain(maps)
    payload = {
        "architecture": "concentric_nested_connectome_cubes",
        "topology": "single_recursive_containment_chain",
        "ordering": "largest_outside_smallest_inside",
        "scale_metric": "neuron_count_plus_chemical_synapses_plus_gap_junctions; connection_pairs_are_a_labelled_proxy",
        "registered_map_count": registered_count,
        "imported_map_count": len(imported_ids),
        "nested_map_count": len(maps),
        "imported_map_ids": imported_ids,
        "layers": flatten_nested_cube(root),
        "root": root.to_dict(),
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "output": str(args.output),
        "registered_maps": registered_count,
        "imported_maps": len(imported_ids),
        "nested_maps": len(maps),
        "innermost": payload["layers"][-1]["map_id"],
    }, ensure_ascii=False))


if __name__ == "__main__":
    main()
