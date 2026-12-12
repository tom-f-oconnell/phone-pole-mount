import pytest

from polemount.params import Params, load


def test_defaults_are_valid():
    Params().validate()


def test_params_file_matches_defaults(tmp_path):
    """params.toml documents the defaults; it must not silently drift."""
    from pathlib import Path

    loaded = load(Path(__file__).resolve().parent.parent / "params.toml")
    assert loaded.as_dict() == Params().as_dict()


def test_overrides_are_typed():
    p = load(None, ["pole.diameter=32", "phone.grip_ridges=false", "phone.lugs=portrait"])
    assert p.pole.diameter == 32.0
    assert p.phone.grip_ridges is False
    assert p.phone.lugs == "portrait"


@pytest.mark.parametrize(
    "override",
    ["pole.diameter=5", "pole.diameter=80", "phone.width_max=50", "phone.lugs=sideways", "brush.grip_length=20"],
)
def test_out_of_range_values_are_rejected(override):
    with pytest.raises(ValueError):
        load(None, [override])


@pytest.mark.parametrize("override", ["pole.radius=5", "nonsense=1", "pole.diameter"])
def test_unknown_or_malformed_overrides_are_rejected(override):
    with pytest.raises((KeyError, ValueError)):
        load(None, [override])
