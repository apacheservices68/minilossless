# Author: Banh Vinh (@apacheservices68)
"""12272026 The soft edge of the face blur is calculated in whole numbers: faster, and right for every value."""
import cv2
import numpy as np
import pytest

from app.ai import pipeline


def test_blend_is_right_for_every_value():
    over, under = (values.astype(np.uint8) for values in np.meshgrid(np.arange(256), np.arange(256)))
    for level in range(256):
        mask = np.full((256, 256), level, np.uint8)
        got = pipeline.blend(cv2.merge([over] * 3), cv2.merge([under] * 3), mask)
        wanted = (over.astype(int) * level + under.astype(int) * (255 - level)) // 255
        assert (got == wanted[:, :, None]).all()


@pytest.mark.parametrize("size", [(1, 1), (4, 1), (1, 4), (37, 53)])
def test_blend_takes_parts_of_any_size(size):
    random = np.random.default_rng(3)
    over, under = (random.integers(0, 256, (90, 90, 3), np.uint8)[5:5 + size[0], 7:7 + size[1]] for _ in range(2))
    mask = random.integers(0, 256, size, np.uint8)
    fractions = over * (mask / 255.0)[:, :, None] + under * (1.0 - (mask / 255.0)[:, :, None])
    assert abs(pipeline.blend(over, under, mask).astype(float) - fractions).max() < 1.001
