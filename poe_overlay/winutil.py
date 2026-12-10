"""Utilidades de Windows para el overlay.

Solo se pregunta a Windows por el TÍTULO de la ventana en primer plano y se
ajustan estilos de la ventana del propio overlay. No se abre ni se consulta
el proceso del juego, ni se le envía nada.
"""

from __future__ import annotations

import ctypes
import sys
from ctypes import wintypes

GWL_EXSTYLE = -20
WS_EX_TRANSPARENT = 0x00000020
WS_EX_TOOLWINDOW = 0x00000080
WS_EX_LAYERED = 0x00080000
WS_EX_NOACTIVATE = 0x08000000

HWND_TOPMOST = -1
SWP_NOSIZE = 0x0001
SWP_NOMOVE = 0x0002
SWP_NOACTIVATE = 0x0010

ERROR_ALREADY_EXISTS = 183

if sys.platform == "win32":
    _user32 = ctypes.WinDLL("user32", use_last_error=True)
    _kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

    _user32.GetForegroundWindow.restype = wintypes.HWND
    _user32.GetWindowTextLengthW.argtypes = (wintypes.HWND,)
    _user32.GetWindowTextW.argtypes = (wintypes.HWND, wintypes.LPWSTR, ctypes.c_int)
    _user32.GetWindowLongPtrW.argtypes = (wintypes.HWND, ctypes.c_int)
    _user32.GetWindowLongPtrW.restype = ctypes.c_ssize_t
    _user32.SetWindowLongPtrW.argtypes = (wintypes.HWND, ctypes.c_int, ctypes.c_ssize_t)
    _user32.SetWindowLongPtrW.restype = ctypes.c_ssize_t
    _user32.SetWindowPos.argtypes = (
        wintypes.HWND, wintypes.HWND, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, wintypes.UINT,
    )
    _user32.SetWindowPos.restype = wintypes.BOOL
    _kernel32.CreateMutexW.argtypes = (ctypes.c_void_p, wintypes.BOOL, wintypes.LPCWSTR)
    _kernel32.CreateMutexW.restype = wintypes.HANDLE
else:  # permite importar el paquete (tests) fuera de Windows
    _user32 = _kernel32 = None


def foreground_window_title() -> str:
    """Título de la ventana que tiene el foco ahora mismo ('' si no hay)."""
    if _user32 is None:
        return ""
    hwnd = _user32.GetForegroundWindow()
    if not hwnd:
        return ""
    length = _user32.GetWindowTextLengthW(hwnd)
    if length <= 0:
        return ""
    buffer = ctypes.create_unicode_buffer(length + 1)
    _user32.GetWindowTextW(hwnd, buffer, length + 1)
    return buffer.value


def get_ex_style(hwnd: int) -> int:
    return _user32.GetWindowLongPtrW(hwnd, GWL_EXSTYLE) if _user32 else 0


def set_click_through(hwnd: int, enabled: bool) -> None:
    """Con ``enabled`` la ventana deja pasar todos los clics a lo que haya
    debajo. En ambos casos la ventana nunca toma el foco (NOACTIVATE)."""
    if _user32 is None:
        return
    style = get_ex_style(hwnd) | WS_EX_LAYERED | WS_EX_NOACTIVATE | WS_EX_TOOLWINDOW
    if enabled:
        style |= WS_EX_TRANSPARENT
    else:
        style &= ~WS_EX_TRANSPARENT
    _user32.SetWindowLongPtrW(hwnd, GWL_EXSTYLE, style)


def keep_on_top(hwnd: int) -> None:
    """Reafirma "siempre encima" sin activar la ventana."""
    if _user32 is None:
        return
    _user32.SetWindowPos(hwnd, HWND_TOPMOST, 0, 0, 0, 0, SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE)


_instance_mutex = None


def acquire_single_instance(name: str = "PoE2LevelingOverlay.SingleInstance") -> bool:
    """False si ya hay otro overlay en marcha (evita hotkeys duplicados)."""
    global _instance_mutex
    if _kernel32 is None:
        return True
    handle = _kernel32.CreateMutexW(None, False, name)
    if ctypes.get_last_error() == ERROR_ALREADY_EXISTS:
        return False
    _instance_mutex = handle  # se mantiene vivo hasta que el proceso termina
    return True
