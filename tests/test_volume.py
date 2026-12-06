# Author: Banh Vinh (@apacheservices68)
"""Volume block: dB box and slider stay in sync; the command applies the gain."""
from app.services import volume_service as svc
from app.ui.components.audio.volume_widget import VolumeWidget


def test_command_boosts_with_limiter():
    cmd = svc.build_command("in.mp4", "out.mp4", 6)
    assert "volume=6.000dB,alimiter=limit=0.98" in cmd
    assert "copy" in cmd


def test_db_is_clamped():
    assert "volume=30.000dB" in " ".join(svc.build_command("in.mp4", "out.mp4", 99))
    assert "volume=0.001dB" in " ".join(svc.build_command("in.mp4", "out.mp4", -5))


def test_unique_output_path(tmp_path):
    video = str(tmp_path / "clip.mp4")
    assert svc.unique_output_path(video).endswith("clip_vol.mp4")
    (tmp_path / "clip_vol.mp4").write_text("x")
    assert svc.unique_output_path(video).endswith("clip_vol_2.mp4")


def test_slider_and_box_sync(app):
    w = VolumeWidget()
    assert w.slider.minimum() == 1 and w.spin.minimum() == 0.001
    w.slider.setValue(125)
    assert w.db == 12.5
    w.spin.setValue(3.04)
    assert w.slider.value() == 30
    assert w.db == 3.04
    w.spin.setValue(-9)
    assert w.db == 0.001
    w.reset_ui()
    assert w.db == 0.001 and w.slider.value() == 1
