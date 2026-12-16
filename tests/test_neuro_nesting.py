from klod.neuro.nesting import ConnectomeMap, build_nested_cube_chain, flatten_nested_cube, validate_nested_cube


def make_map(name: str, neurons: int, synapses: int | None) -> ConnectomeMap:
    return ConnectomeMap(name, "test species", "test scope", neurons, synapses, "partial", "https://example.org", "test", "test")


def test_largest_map_is_outermost_and_smallest_is_innermost():
    maps = [
        make_map("small", 10, 10),
        make_map("large", 1000, 9000),
        make_map("medium", 100, 900),
    ]
    root = build_nested_cube_chain(maps)
    layers = flatten_nested_cube(root)
    assert [item["map_id"] for item in layers] == ["large", "medium", "small"]
    assert layers[0]["side_length"] > layers[1]["side_length"] > layers[2]["side_length"]
    validate_nested_cube(root)


def test_equal_sized_maps_are_still_strictly_nested_deterministically():
    maps = [make_map("b", 100, 100), make_map("a", 100, 100)]
    root = build_nested_cube_chain(maps)
    assert [item["map_id"] for item in flatten_nested_cube(root)] == ["a", "b"]
    assert root.side_length > root.child.side_length


def test_unknown_synapse_count_is_not_fabricated():
    item = make_map("unknown", 100, None)
    assert item.scale_units == 100
