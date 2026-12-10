"""Tests del seguimiento del archivo de log."""

from poe_overlay.log_tailer import LogTailer, iter_chunks_backwards, read_tail_lines


def append(path, data: bytes):
    with open(path, "ab") as fh:
        fh.write(data)


def test_empieza_por_el_final(tmp_path):
    log = tmp_path / "Client.txt"
    log.write_bytes(b"vieja 1\r\nvieja 2\r\n")
    tailer = LogTailer(log)
    assert tailer.poll() == []
    append(log, b"nueva\r\n")
    assert tailer.poll() == ["nueva"]
    assert tailer.poll() == []


def test_linea_a_medio_escribir_espera_al_salto(tmp_path):
    log = tmp_path / "Client.txt"
    log.write_bytes(b"")
    tailer = LogTailer(log)
    tailer.poll()
    append(log, b"primera\r\nsegun")
    assert tailer.poll() == ["primera"]
    append(log, b"da\r\ntercera\n")
    assert tailer.poll() == ["segunda", "tercera"]


def test_truncado_se_lee_desde_el_principio(tmp_path):
    log = tmp_path / "Client.txt"
    log.write_bytes(b"x" * 500 + b"\n")
    tailer = LogTailer(log)
    tailer.poll()
    append(log, b"antes\n")
    assert tailer.poll() == ["antes"]
    log.write_bytes(b"tras truncar\n")  # archivo más corto que la posición anterior
    assert tailer.poll() == ["tras truncar"]
    append(log, b"sigue\n")
    assert tailer.poll() == ["sigue"]


def test_truncado_descarta_la_linea_a_medias_anterior(tmp_path):
    log = tmp_path / "Client.txt"
    log.write_bytes(b"x" * 100 + b"\n")
    tailer = LogTailer(log)
    tailer.poll()
    append(log, b"a medias")
    assert tailer.poll() == []
    log.write_bytes(b"nueva\n")
    assert tailer.poll() == ["nueva"]


def test_archivo_que_no_existe_y_aparece_despues(tmp_path):
    log = tmp_path / "Client.txt"
    tailer = LogTailer(log)
    assert tailer.poll() == []
    assert tailer.missing
    log.write_bytes(b"primera del archivo nuevo\n")
    assert tailer.poll() == ["primera del archivo nuevo"]
    assert not tailer.missing


def test_borrado_y_recreado(tmp_path):
    log = tmp_path / "Client.txt"
    log.write_bytes(b"algo\n")
    tailer = LogTailer(log)
    tailer.poll()
    log.unlink()
    assert tailer.poll() == []
    log.write_bytes(b"recreado con mas contenido que antes\n")
    assert tailer.poll() == ["recreado con mas contenido que antes"]


def test_log_antiguo_grande_que_aparece_despues_no_se_repasa(tmp_path):
    # P. ej. un disco que se conecta tarde: no es un log nuevo, es historial.
    log = tmp_path / "Client.txt"
    tailer = LogTailer(log)
    assert tailer.poll() == []
    log.write_bytes(b"historial antiguo\n" * 20_000)      # ~360 KB
    assert tailer.poll() == []
    append(log, b"nueva\n")
    assert tailer.poll() == ["nueva"]


def test_log_recortado_a_mano_pero_grande_no_se_repasa(tmp_path):
    log = tmp_path / "Client.txt"
    log.write_bytes(b"historial antiguo\n" * 40_000)
    tailer = LogTailer(log)
    tailer.poll()
    log.write_bytes(b"historial antiguo\n" * 20_000)      # más corto, pero sigue siendo historial
    assert tailer.poll() == []
    append(log, b"nueva\n")
    assert tailer.poll() == ["nueva"]


def test_utf8_y_bytes_invalidos_no_rompen(tmp_path):
    log = tmp_path / "Client.txt"
    log.write_bytes(b"")
    tailer = LogTailer(log)
    tailer.poll()
    append(log, "Campamento ñ á\r\n".encode("utf-8") + b"\xff\xfe roto\r\n")
    lines = tailer.poll()
    assert lines[0] == "Campamento ñ á"
    assert "roto" in lines[1]


def test_no_modifica_el_archivo(tmp_path):
    log = tmp_path / "Client.txt"
    log.write_bytes(b"uno\ndos\n")
    before = (log.read_bytes(), log.stat().st_mtime_ns)
    tailer = LogTailer(log)
    tailer.poll()
    read_tail_lines(log)
    list(iter_chunks_backwards(log))
    assert (log.read_bytes(), log.stat().st_mtime_ns) == before


def test_read_tail_lines_descarta_la_primera_linea_cortada(tmp_path):
    log = tmp_path / "Client.txt"
    log.write_bytes(b"linea larga que se corta\r\nsegunda\r\ntercera\r\n")
    assert read_tail_lines(log, max_bytes=20) == ["segunda", "tercera"]
    assert read_tail_lines(log, max_bytes=10_000) == ["linea larga que se corta", "segunda", "tercera"]
    assert read_tail_lines(tmp_path / "no_existe.txt") == []


def test_trozos_hacia_atras_no_parten_ninguna_linea(tmp_path):
    log = tmp_path / "Client.txt"
    lines = [f"linea {i} ".encode() + b"x" * (i % 37) for i in range(300)]
    log.write_bytes(b"\r\n".join(lines) + b"\r\n")
    for chunk_size in (16, 64, 1000, 1 << 20):
        chunks = list(iter_chunks_backwards(log, chunk_size=chunk_size))
        assert chunks[0].rstrip(b"\r\n").endswith(lines[-1])        # el primero es el final del archivo
        rebuilt = b"\n".join(reversed([chunk.rstrip(b"\n") for chunk in chunks]))
        assert [line.rstrip(b"\r") for line in rebuilt.split(b"\n")] == lines
    log.write_bytes(b"una sola linea larga sin salto " * 20)
    assert b"".join(iter_chunks_backwards(log, chunk_size=32)) == log.read_bytes()
    log.write_bytes(b"")
    assert list(iter_chunks_backwards(log)) == []
    assert list(iter_chunks_backwards(tmp_path / "no_existe.txt")) == []
