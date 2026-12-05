# Author: Banh Vinh (@apacheservices68)
import os
import sys

from PyQt6.QtCore import QProcess


def restart_command():
    """Return (program, arguments) that start this app again."""
    if getattr(sys, "frozen", False):
        return sys.executable, sys.argv[1:]
    return sys.executable, [os.path.abspath(sys.argv[0]), *sys.argv[1:]]


def start_new_instance() -> bool:
    program, arguments = restart_command()
    result = QProcess.startDetached(program, arguments)
    return result[0] if isinstance(result, tuple) else result
