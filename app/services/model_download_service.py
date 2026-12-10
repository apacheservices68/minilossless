# Author: Banh Vinh (@apacheservices68)
"""Download the Auto caption speech model from the project's GitHub release. No Qt in this module."""
import hashlib
import os
import shutil
import ssl
import urllib.request
from typing import NamedTuple

from app.core.i18n import _
from app.services import transcribe_service

BASE_URL = "https://github.com/apacheservices68/minilossless/releases/download/model-phowhisper-v1"
CHUNK_SIZE = 1024 * 1024
TIMEOUT_SECONDS = 20
SPARE_BYTES = 100 * 1024 * 1024


class ModelFile(NamedTuple):
    name: str
    size: int
    sha256: str


# 12102026 model.bin comes last: the model only counts as ready once everything is there
FILES = (
    ModelFile("config.json", 2257,
              "3622a2ddc41ec0e0fd4e68c13c6830f03b90c38d89aaad184de02c8c642cf807"),
    ModelFile("preprocessor_config.json", 339,
              "a6a76d28c93edb273669eb9e0b0636a2bddbb1272c3261e47b7ca6dfdbac1b8d"),
    ModelFile("tokenizer.json", 2204003,
              "c218b12acbc2168cad951ae8a8c8d345df09dfa63b787214d4ac27762170fd7b"),
    ModelFile("vocabulary.json", 1068103,
              "5ad28279db5e546349708b9a74736e2c018737ac5a600f1048f1f26c99b85b47"),
    ModelFile("model.bin", 774731149,
              "8e9fe0c55c040d7ed9c4428babcab67327dfc70ad55bb5f0b7521d54a8975f4e"),
)


class DownloadCancelled(Exception):
    pass


def total_size(files=FILES) -> int:
    return sum(item.size for item in files)


def _ssl_context():
    """12102026 System certificates plus certifi's: a packaged app may not find the system ones on its own."""
    context = ssl.create_default_context()
    try:
        import certifi
        context.load_verify_locations(certifi.where())
    except (ImportError, OSError):
        pass
    return context


def _size(path: str) -> int:
    try:
        return os.path.getsize(path)
    except OSError:
        return 0


def _sha256(path: str, is_cancelled) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as source:
        while chunk := source.read(CHUNK_SIZE):
            if is_cancelled():
                raise DownloadCancelled()
            digest.update(chunk)
    return digest.hexdigest()


def download_model(folder: str = "", on_progress=lambda done, total: None, is_cancelled=lambda: False,
                   base_url: str = "", files=None) -> str:
    """
    Fetch the model files that are missing into `folder` and return it. A stopped download continues where it
    was. Every file is checked against its size and SHA-256 before it gets its real name.
    """
    folder = folder or transcribe_service.default_model_dir()
    base_url = base_url or BASE_URL
    files = FILES if files is None else files
    os.makedirs(folder, exist_ok=True)
    total = total_size(files)
    wanted = [item for item in files if _size(os.path.join(folder, item.name)) != item.size]
    done = total - total_size(wanted)
    missing = sum(max(0, item.size - _size(os.path.join(folder, item.name + ".part"))) for item in wanted)
    if wanted and shutil.disk_usage(folder).free < missing + SPARE_BYTES:
        raise OSError(_("Not enough free disk space: {size} MB are needed in {path}").format(
            size=(missing + SPARE_BYTES) // (1024 * 1024), path=folder))
    on_progress(done, total)
    context = _ssl_context()
    for item in wanted:
        _fetch(f"{base_url}/{item.name}", os.path.join(folder, item.name), item, context,
               lambda size, base=done: on_progress(base + size, total), is_cancelled)
        done += item.size
    return folder


def _fetch(url, target, item, context, on_size, is_cancelled):
    part = target + ".part"
    offset = _size(part)
    if offset > item.size:
        offset = 0
    if offset < item.size:
        headers = {"User-Agent": "minilossless"}
        if offset:
            headers["Range"] = f"bytes={offset}-"
        request = urllib.request.Request(url, headers=headers)
        with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS, context=context) as response:
            if offset and response.status != 206:
                offset = 0  # the server sends the whole file again
            with open(part, "ab" if offset else "wb") as output:
                while chunk := response.read(CHUNK_SIZE):
                    if is_cancelled():
                        raise DownloadCancelled()
                    output.write(chunk)
                    offset += len(chunk)
                    on_size(min(offset, item.size))
    if _size(part) < item.size:
        raise OSError(_("The download stopped before the end. Please try again."))
    if _size(part) != item.size or _sha256(part, is_cancelled) != item.sha256:
        os.remove(part)
        raise OSError(_("The downloaded file is damaged. Please try again."))
    os.replace(part, target)
    on_size(item.size)
