# Author: Banh Vinh (@apacheservices68)
"""File operations on the source video once a processed copy replaces it."""
import os

from PyQt6.QtCore import QFile

from app.core.project_file import project_path


def project_data_path(video_path: str) -> str:
    """The project JSON that the app saves next to a video."""
    return project_path(video_path)  # 12272026 never the file of another app


def is_same_file(first: str, second: str) -> bool:
    if not first or not second:
        return False
    try:
        return os.path.samefile(first, second)
    except OSError:
        return os.path.normcase(os.path.abspath(first)) == os.path.normcase(os.path.abspath(second))


def is_usable_output(source_path: str, output_path: str) -> bool:
    """True when the output is a non-empty file that is not the source itself."""
    if not output_path or not os.path.isfile(output_path) or os.path.getsize(output_path) == 0:
        return False
    return not is_same_file(source_path, output_path)


def move_to_trash(path: str) -> bool:
    result = QFile.moveToTrash(path)
    return result[0] if isinstance(result, tuple) else result


def delete_original(video_path: str, delete_data: bool):
    """
    Move the source video (and optionally its project JSON) to the system trash.
    Return (moved_paths, failed_paths). Nothing is erased permanently, and the
    JSON is kept when the video itself could not be moved.
    """
    targets = [video_path]
    data_path = project_data_path(video_path)
    if delete_data and os.path.isfile(data_path):
        targets.append(data_path)

    moved, failed = [], []
    for path in targets:
        if move_to_trash(path):
            moved.append(path)
        else:
            failed.append(path)
            if path == video_path:
                break
    return moved, failed
