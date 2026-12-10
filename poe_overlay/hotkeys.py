"""Hotkeys globales con la API de Windows ``RegisterHotKey``.

No hay hooks de teclado ni se envía ninguna tecla a ningún programa: Windows
avisa al overlay cuando se pulsa una combinación registrada, y nada más.
Mientras una combinación está registrada, Windows se la entrega solo al
overlay (el juego no la recibe).
"""

from __future__ import annotations

import ctypes
import sys
from ctypes import wintypes

MOD_ALT = 0x0001
MOD_CONTROL = 0x0002
MOD_SHIFT = 0x0004
MOD_WIN = 0x0008
MOD_NOREPEAT = 0x4000
WM_HOTKEY = 0x0312

_MODIFIERS = {
    "ctrl": MOD_CONTROL, "control": MOD_CONTROL,
    "alt": MOD_ALT,
    "shift": MOD_SHIFT, "mayus": MOD_SHIFT, "mayús": MOD_SHIFT,
    "win": MOD_WIN,
}

_KEYS = {
    "left": 0x25, "izquierda": 0x25,
    "up": 0x26, "arriba": 0x26,
    "right": 0x27, "derecha": 0x27,
    "down": 0x28, "abajo": 0x28,
    "pageup": 0x21, "repag": 0x21,
    "pagedown": 0x22, "avpag": 0x22,
    "end": 0x23, "fin": 0x23,
    "home": 0x24, "inicio": 0x24,
    "insert": 0x2D, "ins": 0x2D,
    "delete": 0x2E, "supr": 0x2E,
    "space": 0x20, "espacio": 0x20,
    "tab": 0x09,
    "pause": 0x13, "pausa": 0x13,
    "multiply": 0x6A, "add": 0x6B, "subtract": 0x6D, "divide": 0x6F,
}
_KEYS.update({f"f{n}": 0x70 + n - 1 for n in range(1, 25)})
_KEYS.update({f"numpad{n}": 0x60 + n for n in range(10)})
_KEYS.update({chr(c): ord(chr(c).upper()) for c in range(ord("a"), ord("z") + 1)})
_KEYS.update({str(n): 0x30 + n for n in range(10)})


def parse_hotkey(text: str) -> tuple[int, int]:
    """«ctrl+alt+right» -> (modificadores, código de tecla). ValueError si no vale."""
    parts = [part.strip().lower() for part in text.split("+")]
    if not text.strip() or any(not part for part in parts):
        raise ValueError(f"combinación no válida «{text}»: usa el formato «ctrl+alt+tecla»")
    mods = 0
    key: int | None = None
    for part in parts:
        if part in _MODIFIERS:
            mods |= _MODIFIERS[part]
        elif part in _KEYS:
            if key is not None:
                raise ValueError(f"«{text}» tiene más de una tecla que no es modificador")
            key = _KEYS[part]
        else:
            raise ValueError(
                f"tecla desconocida «{part}» en «{text}». Valen letras, números, f1-f24, "
                f"left/right/up/down, pageup/pagedown, home/end, insert/delete, space, tab, "
                f"numpad0-numpad9, y los modificadores ctrl, alt, shift, win"
            )
    if key is None:
        raise ValueError(f"a «{text}» le falta la tecla (solo tiene modificadores)")
    return mods, key


class HotkeyManager:
    """Registra y libera un conjunto de hotkeys. Debe usarse desde el hilo de
    la interfaz: los avisos ``WM_HOTKEY`` llegan a la cola de ese hilo."""

    def __init__(self, bindings: dict[str, tuple[int, int]]) -> None:
        # acción -> (modificadores, tecla); los ids empiezan en 1
        self._by_id = {i: (action, combo) for i, (action, combo) in enumerate(bindings.items(), start=1)}
        self._registered: set[int] = set()
        self.active = False
        if sys.platform == "win32":
            self._user32 = ctypes.WinDLL("user32", use_last_error=True)
            self._user32.RegisterHotKey.argtypes = (wintypes.HWND, ctypes.c_int, wintypes.UINT, wintypes.UINT)
            self._user32.RegisterHotKey.restype = wintypes.BOOL
            self._user32.UnregisterHotKey.argtypes = (wintypes.HWND, ctypes.c_int)
            self._user32.UnregisterHotKey.restype = wintypes.BOOL
        else:  # solo para poder importar el módulo fuera de Windows
            self._user32 = None

    def action_for(self, hotkey_id: int) -> str | None:
        entry = self._by_id.get(hotkey_id)
        return entry[0] if entry else None

    def register_all(self) -> list[str]:
        """Registra todo lo que falte. Devuelve las acciones que han fallado
        (normalmente porque otro programa ya usa esa combinación)."""
        failed: list[str] = []
        self.active = True
        if self._user32 is None:
            return failed
        for hotkey_id, (action, (mods, key)) in self._by_id.items():
            if hotkey_id in self._registered:
                continue
            if self._user32.RegisterHotKey(None, hotkey_id, mods | MOD_NOREPEAT, key):
                self._registered.add(hotkey_id)
            else:
                failed.append(action)
        return failed

    def unregister_all(self) -> None:
        self.active = False
        if self._user32 is None:
            return
        for hotkey_id in list(self._registered):
            self._user32.UnregisterHotKey(None, hotkey_id)
        self._registered.clear()
