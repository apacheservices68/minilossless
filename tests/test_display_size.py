# Author: Banh Vinh (@apacheservices68)
import pytest

from app.core.helpers import get_display_size


@pytest.mark.parametrize("extra, expected", [
    ({}, (1920, 1080)),
    ({"side_data_list": [{"rotation": -90}]}, (1080, 1920)),
    ({"side_data_list": [{"rotation": 90}]}, (1080, 1920)),
    ({"side_data_list": [{"rotation": 180}]}, (1920, 1080)),
    ({"tags": {"rotate": "270"}}, (1080, 1920)),
])
def test_get_display_size(extra, expected):
    assert get_display_size({"width": 1920, "height": 1080, **extra}) == expected
