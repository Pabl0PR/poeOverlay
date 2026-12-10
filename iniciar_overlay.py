"""Punto de entrada (también el que usa PyInstaller para generar el .exe)."""

from poe_overlay.app import main

if __name__ == "__main__":
    raise SystemExit(main())
