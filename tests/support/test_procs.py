"""
Tests de la gestión de procesos servidor (`hipercampo servers` / `restart`).

Aquí no se mata nada de verdad: se comprueba que el reconocimiento y el listado son
correctos y que terminar() no revienta ante lo inesperado. Matar procesos reales en
un test sería frágil y, peor, podría cargarse el servidor de quien ejecute la suite.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # tests/

import helpers  # noqa: E402,F401  (imported for its side effects: scrubs the
# environment and opens the per-project opt-in gate, since a test is not a project)
from hipercampo.support import procs                          # noqa: E402


def test_recognizes_only_our_processes():
    assert procs._matches("C:/Python313/python.exe -m hipercampo.server")
    assert procs._matches("/usr/bin/python3 -m hipercampo.server")
    assert procs._matches("python -X utf8 -m hipercampo.server --algo")
    assert procs._matches("hipercampo serve")
    # un proceso ajeno que solo MENCIONA hipercampo no es un servidor
    assert not procs._matches("python -m pytest tests/test_procs.py")
    assert not procs._matches("code d:/projects/hipercampo")
    assert not procs._matches("python -m hipercampo.cli stats")


def test_a_process_that_only_names_the_server_is_not_one():
    """A substring match listed (and `restart` would taskkill /F) any process
    whose command line merely CONTAINED 'hipercampo.server' or 'hipercampo serve'."""
    for cmd in ("notepad hipercampo.server.md",
                "grep.exe -rn hipercampo.server .",
                "python -m pytest -k hipercampo.server",
                r"code e:\projects\hipercampo serve.txt",
                "python -m hipercampo.serverless_experiment",
                "powershell -c \"Start-Sleep 60; 'grep hipercampo.server'\"",
                "python -c \"import time; time.sleep(60)\" hipercampo.server.md"):
        assert not procs._matches(cmd), cmd
    for cmd in ('"C:\\Program Files\\Python313\\python.exe" -m hipercampo.server',
                "C:/Users/x/AppData/Roaming/Python/Scripts/hipercampo.exe serve",
                "/home/x/.local/bin/hipercampo serve",
                "py -3.13 -m hipercampo.server",
                "/usr/bin/python3 /opt/hc/hipercampo/server.py"):
        assert procs._matches(cmd), cmd
    assert procs._matches(["python3", "-m", "hipercampo.server"])     # psutil argv


def _with_output(text, fn):
    """Run fn() with subprocess.run returning `text` as stdout. By hand, not with
    pytest's monkeypatch: CI runs this file as a script, where no fixture exists."""
    import subprocess

    class Out:
        stdout = text

    real = subprocess.run
    subprocess.run = lambda *a, **k: Out()
    try:
        return fn()
    finally:
        subprocess.run = real


def test_without_psutil_ps_output_is_parsed_after_the_start_date():
    """ps -eo pid=,lstart=,args= puts the start DATE before the command. The
    argv matcher was handed the whole line, saw "Tue" as the program, and
    listed no server at all on Linux/macOS without psutil (CI caught it)."""
    found = _with_output(
        "  4242 Tue Dec  2 15:03:40 2026 /usr/bin/python3 -m hipercampo.server\n"
        "  4243 Tue Dec  2 15:03:41 2026 grep hipercampo.server\n", procs._via_posix)
    assert [p["pid"] for p in found] == [4242], found
    assert found[0]["cmd"] == "/usr/bin/python3 -m hipercampo.server"
    assert found[0]["started_at"]


def test_every_listing_path_has_the_same_keys():
    """The viewer reads p.namespace; the Windows and ps paths left it out."""
    keys = {"pid", "started_at", "cmd", "db", "namespace"}
    ps = _with_output("  4242 Tue Dec  2 15:03:40 2026 python3 -m hipercampo.server\n",
                      procs._via_posix)
    win = _with_output("4242|2026-12-02T15:03:40|python.exe -m hipercampo.server\n",
                       procs._via_windows)
    assert set(ps[0]) == keys and set(win[0]) == keys, (ps, win)


def test_listing_does_not_crash_and_returns_expected_shape():
    procesos = procs.list_servers()                          # puede haber 0: es válido
    assert isinstance(procesos, list)
    for p in procesos:
        assert isinstance(p["pid"], int) and p["pid"] > 0
        assert p["started_at"] is None or p["started_at"] > 0
        assert "hipercampo" in p["cmd"]


def test_listing_is_ordered_oldest_to_newest():
    # el más viejo es el más sospechoso de arrastrar código caducado: va primero
    tiempos = [p["started_at"] or 0 for p in procs.list_servers()]
    assert tiempos == sorted(tiempos)


def test_never_includes_itself():
    import os
    assert os.getpid() not in {p["pid"] for p in procs.list_servers()}


def test_terminating_missing_pid_does_not_raise():
    # 2**31-1 no existe; la función debe informar del fallo, nunca propagarlo
    estado = procs.terminate([2**31 - 1], wait=0)
    assert set(estado) == {2**31 - 1}
    assert isinstance(estado[2**31 - 1], str)


def test_terminating_without_pids_does_nothing():
    assert procs.terminate([], wait=0) == {}


if __name__ == "__main__":
    for nombre, fn in sorted(globals().items()):
        if nombre.startswith("test_"):
            fn()
            print("OK", nombre)
