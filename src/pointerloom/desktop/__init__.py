"""Pointerloom Desktop for Windows and Linux."""


def main():
    import sys

    if sys.platform == "win32":
        from .._win32 import ensure_dpi_aware

        ensure_dpi_aware()
    from .ui import launch

    launch()
