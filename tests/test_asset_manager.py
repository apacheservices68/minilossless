import io
import os

import pytest

from app.core.asset_manager import ASSETS, ATTEMPTS, MODELS_DIR, download, ensure_assets_exist

def test_ensure_assets_exist_all_present(mocker):
    """
    Test when all assets already exist, nothing is downloaded.
    """
    # Mock os.path.exists to return True
    mock_exists = mocker.patch("os.path.exists", return_value=True)
    mock_download = mocker.patch("app.core.asset_manager.download")
    # Mock os.makedirs
    mock_makedirs = mocker.patch("os.makedirs")

    ensure_assets_exist()

    # Since they exist, download should not be called
    mock_download.assert_not_called()
    mock_makedirs.assert_called_once_with(MODELS_DIR, exist_ok=True)

def test_ensure_assets_exist_missing_download(mocker):
    """
    Test when assets do not exist, they are downloaded.
    """
    # Mock os.path.exists to return False
    mock_exists = mocker.patch("os.path.exists", return_value=False)
    mock_download = mocker.patch("app.core.asset_manager.download")
    # Mock os.makedirs
    mock_makedirs = mocker.patch("os.makedirs")

    ensure_assets_exist()

    # download should be called for each asset
    assert mock_download.call_count == len(ASSETS)
    mock_makedirs.assert_called_once_with(MODELS_DIR, exist_ok=True)

    # Verify download URL and path for each asset
    for filename, url in ASSETS.items():
        expected_path = os.path.join(MODELS_DIR, filename)
        mock_download.assert_any_call(url, expected_path)


class Response(io.BytesIO):
    headers = {"Content-Length": "5"}


def test_a_download_tries_again_and_leaves_no_half_file(mocker, tmp_path):
    mocker.patch("time.sleep")
    target = tmp_path / "model.onnx"
    # A timeout, a connection cut in the middle, then the whole file
    answers = mocker.patch("urllib.request.urlopen", side_effect=[TimeoutError(), Response(b"mod"), Response(b"model")])
    download("http://127.0.0.1:9/model", str(target))
    assert answers.call_count == 3 and target.read_bytes() == b"model"
    target.unlink()

    answers = mocker.patch("urllib.request.urlopen", side_effect=lambda *_args, **_options: Response(b"mod"))
    with pytest.raises(OSError):
        download("http://127.0.0.1:9/model", str(target))
    assert answers.call_count == ATTEMPTS and list(tmp_path.iterdir()) == []
