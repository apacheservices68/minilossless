# Author: Banh Vinh (@apacheservices68)
"""The players must not decode on the GPU on Windows."""
import os

import pytest

from app.core import platform_setup

VARIABLE = platform_setup.HW_DECODE_VARIABLE


@pytest.fixture
def clean_environ(monkeypatch):
    monkeypatch.setattr(os, "environ", {k: v for k, v in os.environ.items() if k != VARIABLE})


def test_windows_turns_gpu_decoding_off(clean_environ, monkeypatch):
    monkeypatch.setattr(platform_setup.sys, "platform", "win32")
    platform_setup.disable_player_hw_decoding()
    assert os.environ[VARIABLE] == "none"


def test_a_value_set_by_the_user_is_kept(clean_environ, monkeypatch):
    monkeypatch.setattr(platform_setup.sys, "platform", "win32")
    os.environ[VARIABLE] = "d3d11va"
    platform_setup.disable_player_hw_decoding()
    assert os.environ[VARIABLE] == "d3d11va"


@pytest.mark.parametrize("system", ["linux", "darwin"])
def test_other_systems_are_left_alone(clean_environ, monkeypatch, system):
    monkeypatch.setattr(platform_setup.sys, "platform", system)
    platform_setup.disable_player_hw_decoding()
    assert VARIABLE not in os.environ
