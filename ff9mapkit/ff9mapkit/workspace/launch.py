"""The ``ff9mapkit-workspace`` launcher: open the Workspace, or say why it can't.

The launcher is a console-less gui-script, so an ``ImportError`` for PySide6 (an install without the ``gui``
extra) used to end the process with nothing on screen and no crash log -- ``shell`` imports Qt at the top,
before the crash log starts. This module imports nothing from Qt until it knows Qt is there.
"""

from __future__ import annotations

import sys

NO_QT_TITLE = "Dream World IX"
NO_QT_MESSAGE = (
    "The Dream World IX Workspace needs PySide6, which isn't installed with this copy of the kit.\n\n"
    "Installed with the Dream World IX installer: run the installer again.\n"
    'Installed with pip: run  pip install "ff9mapkit[gui]"  and open the Workspace again.')


def _tell(message: str) -> None:
    """Say it where the user can see it: a message box on Windows (no console), stderr elsewhere."""
    print(message, file=sys.stderr)
    if sys.platform == "win32":
        try:
            import ctypes
            ctypes.windll.user32.MessageBoxW(None, message, NO_QT_TITLE, 0x10)   # MB_ICONERROR
        except Exception:                               # noqa: BLE001 -- stderr already has it
            pass


def main(*args, **kwargs):
    try:
        import PySide6  # noqa: F401
    except ImportError:
        _tell(NO_QT_MESSAGE)
        return 1
    from .shell import main as shell_main
    return shell_main(*args, **kwargs)


if __name__ == "__main__":
    sys.exit(main())
