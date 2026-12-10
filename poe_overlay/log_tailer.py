"""Seguimiento de Client.txt en solo lectura (tipo ``tail -f``).

* Empieza a leer desde el final del archivo: no repasa el historial.
* No mantiene el archivo abierto: en cada consulta abre, lee lo nuevo y cierra,
  para no estorbar al juego.
* Aguanta que el archivo no exista todavía, que se trunque o que se borre y se
  vuelva a crear (en esos casos se lee desde el principio del archivo nuevo).
"""

from __future__ import annotations

import os
from pathlib import Path

_CHUNK = 1024 * 1024
#: Tamaño máximo de un archivo "nuevo" que se lee desde el principio.
_REPLAY_LIMIT = 256 * 1024


def _decode(raw: bytes) -> str:
    return raw.rstrip(b"\r").decode("utf-8", errors="replace")


class LogTailer:
    def __init__(self, path: str | os.PathLike) -> None:
        self.path = Path(path)
        self._pos: int | None = None  # None: aún no se ha podido abrir
        self._buf = b""
        self._seen_missing = False
        #: True si en la última consulta el archivo no existía o no se pudo leer.
        self.missing = False

    @staticmethod
    def _fresh_start(size: int) -> int:
        """Posición inicial para un archivo que acaba de aparecer o de encoger.

        Un log recién creado es pequeño y se lee entero. Si es grande no es un
        log nuevo sino uno antiguo (recortado a mano, o en un disco que acaba
        de conectarse): repasarlo metería en la ruta cambios de zona de hace
        días, así que se trata como al arrancar y se empieza por el final.
        """
        return 0 if size <= _REPLAY_LIMIT else size

    def poll(self) -> list[str]:
        """Devuelve las líneas completas añadidas desde la última consulta."""
        try:
            size = os.stat(self.path).st_size
        except OSError:
            self.missing = True
            self._seen_missing = True
            self._pos = None
            self._buf = b""
            return []
        self.missing = False

        if self._pos is None:
            # Si el archivo ya existía al arrancar, se empieza por el final.
            # Si ha aparecido después, es un log recién creado: todo es nuevo.
            self._pos = self._fresh_start(size) if self._seen_missing else size
            self._seen_missing = False
        elif size < self._pos:
            # Truncado o recreado: se lee desde el principio.
            self._pos = self._fresh_start(size)
            self._buf = b""

        if size <= self._pos:
            return []

        try:
            with open(self.path, "rb") as fh:
                fh.seek(self._pos)
                remaining = size - self._pos
                chunks: list[bytes] = []
                while remaining > 0:
                    data = fh.read(min(_CHUNK, remaining))
                    if not data:
                        break
                    chunks.append(data)
                    remaining -= len(data)
        except OSError:
            # Bloqueado un instante por otro proceso: se reintenta en la próxima.
            return []

        data = b"".join(chunks)
        self._pos += len(data)
        parts = (self._buf + data).split(b"\n")
        self._buf = parts.pop()  # última línea, quizá a medio escribir
        return [_decode(p) for p in parts]


def read_tail_lines(path: str | os.PathLike, max_bytes: int = 512 * 1024) -> list[str]:
    """Líneas completas de los últimos ``max_bytes`` del archivo (solo lectura).

    Se usa una vez al arrancar para saber en qué zona estabas, sin procesar
    esas líneas como cambios de zona.
    """
    try:
        with open(path, "rb") as fh:
            fh.seek(0, os.SEEK_END)
            size = fh.tell()
            start = max(0, size - max_bytes)
            fh.seek(start)
            data = fh.read()
    except OSError:
        return []
    parts = data.split(b"\n")
    if start > 0 and parts:
        parts.pop(0)  # primera línea cortada
    return [_decode(p) for p in parts if p]
