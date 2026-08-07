import pytest

from hand_utils import height_to_volume


def test_top_of_band_is_max_volume():
    assert height_to_volume(0.1) == pytest.approx(0.6)


def test_bottom_of_band_is_min_volume():
    assert height_to_volume(0.9) == pytest.approx(0.05)


def test_center_is_mid_volume():
    assert height_to_volume(0.5) == pytest.approx(0.325)


def test_above_band_clamps_to_max():
    assert height_to_volume(0.0) == pytest.approx(0.6)


def test_below_band_clamps_to_min():
    assert height_to_volume(1.0) == pytest.approx(0.05)
