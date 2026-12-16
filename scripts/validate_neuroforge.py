from pathlib import Path
import sys

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from neuroforge.nested import NeuralMap, build_nested_chain
from neuroforge.rl import LANGUAGES_55


def main():
    catalog = yaml.safe_load((ROOT / "configs/connectomes/catalog.yaml").read_text())
    plan = yaml.safe_load((ROOT / "configs/training/languages_55.yaml").read_text())
    assert len(LANGUAGES_55) == 55
    assert len(set(LANGUAGES_55)) == 55
    assert plan["languages"] == LANGUAGES_55
    assert len(catalog["datasets"]) >= 5

    maps = [
        NeuralMap("outer", "organism A", "dataset A", 100.0, 1000, 5000, "partial", "unknown"),
        NeuralMap("middle", "organism B", "dataset B", 10.0, 100, 500, "partial", "unknown"),
        NeuralMap("inner", "organism C", "dataset C", 1.0, 10, 50, "partial", "unknown"),
    ]
    nested = build_nested_chain(maps)
    assert nested.root.children[0].children[0].map_id == "inner"

    try:
        build_nested_chain([
            NeuralMap("large", "A", "A", 1, 1, 1, "x", "x"),
            NeuralMap("same", "B", "B", 1, 1, 1, "x", "x"),
        ])
    except ValueError:
        pass
    else:
        raise AssertionError("Equal-scale maps must not form a strict nesting chain.")

    print("NeuroForge validation passed: recursive containment, scale ordering, catalog and 55 languages.")


if __name__ == "__main__":
    main()
