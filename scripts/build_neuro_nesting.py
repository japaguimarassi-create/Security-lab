import argparse
import json
from pathlib import Path

from klod.neuro.nesting import build_nested_cube_chain, flatten_nested_cube, load_catalog


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--catalog", type=Path, default=Path("configs/neuro/connectome_catalog.json"))
    parser.add_argument("--output", type=Path, default=Path("data/neuro/nested_maps.json"))
    args = parser.parse_args()

    maps = load_catalog(args.catalog)
    root = build_nested_cube_chain(maps)
    payload = {
        "architecture": "concentric_nested_connectome_cubes",
        "ordering": "largest_outside_smallest_inside",
        "scale_metric": "neuron_count_plus_synapse_count",
        "map_count": len(maps),
        "layers": flatten_nested_cube(root),
        "root": root.to_dict(),
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\\n", encoding="utf-8")
    print(json.dumps({"output": str(args.output), "maps": len(maps), "innermost": payload["layers"][-1]["map_id"]}))


if __name__ == "__main__":
    main()
