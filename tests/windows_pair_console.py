"""Manual Windows regression. Never write input to an inherited console."""
import ast
import os
from pathlib import Path
import subprocess
import sys
import threading
import time

ROOT = Path(__file__).resolve().parents[1]


def definitions(issue):
    # Load just the console definitions, never import the application.
    tree = ast.parse((ROOT / "app.py").read_bytes())
    tree.body = [n for n in tree.body if getattr(n, "name", "") in
                 ("_ConsolePort", "_console_pair_reader", "start_pair_console")]
    ns = dict(os=os, threading=threading, _closing=False, _issue_pair=issue,
              _pair_lock=threading.Lock(), _pair_pending=None)
    exec(compile(tree, "app.py", "exec"), ns)
    return ns


def fixture():
    import ctypes as c
    import msvcrt
    import struct
    k = c.WinDLL("kernel32")
    # AllocConsole fails if already attached, including direct invocation in CMD.
    if not k.AllocConsole():
        return 10
    with open("CONIN$", "r") as reader, open("CONOUT$", "w") as writer:
        h = c.c_void_p(msvcrt.get_osfhandle(reader.fileno()))
        out = c.c_void_p(msvcrt.get_osfhandle(writer.fileno()))

        def send(keys):
            pid = c.c_ulong()
            if k.GetConsoleProcessList(c.byref(pid), 1) != 1 or pid.value != os.getpid():
                raise RuntimeError
            # INPUT_RECORD / KEY_EVENT_RECORD, down and up for each synthetic key.
            data = b"".join(struct.pack("<H2xiHHHHI", 1, down, 1, ord(key.upper()),
                                        0, ord(key), 0)
                            for key in keys for down in (1, 0))
            count = c.c_ulong()
            if not k.WriteConsoleInputW(h, data, len(data)//20, c.byref(count)) or count.value*20 != len(data):
                raise RuntimeError

        def cursor():
            info = (c.c_short * 11)()
            if not k.GetConsoleScreenBufferInfo(out, c.byref(info)):
                raise RuntimeError
            return info[2], info[3]

        issued = threading.Event()
        def issue():
            ns["_pair_pending"] = ("dummy",)
            issued.set()
            return "dummy"
        ns = definitions(issue)
        send("ok\r")
        if reader.readline() != "ok\n":
            return 11
        port = ns["_ConsolePort"](reader, writer)
        if not port.interactive() or port.read() is not None:
            return 12
        pos = cursor()
        send("pair\r")
        for expected in b"pair\n":
            if port.read() != bytes([expected]):
                return 13
        if pos != cursor():
            return 14

        def visible(prefix):
            # Only inspect fixed feedback in this newly allocated synthetic buffer.
            buf = c.create_unicode_buffer(len(prefix)+1)
            count = c.c_ulong()
            for row in range(cursor()[1]+1):
                if not k.ReadConsoleOutputCharacterW(out, buf, len(prefix), row << 16, c.byref(count)):
                    raise RuntimeError
                if buf.value == prefix:
                    return True
            return False

        done = threading.Event()
        if not ns["start_pair_console"](reader, writer, done):
            return 15
        if not visible("Asociere: tasteaza pair apoi Enter"):
            return 18
        before = cursor()
        send("pair\r")
        if not issued.wait(2):
            return 16
        for _ in range(100):
            if cursor()[1] > before[1]:
                break
            time.sleep(.01)
        else:
            return 17
        if not visible("Pairing code (120s, single use): dummy"):
            return 19
        reader.close()
        for _ in range(100):
            if visible("HOLD: consola de asociere indisponibila"):
                return 0 if ns["_pair_pending"] is None else 20
            time.sleep(.01)
        return 21


if __name__ == "__main__":
    if sys.argv[1:] == ["--child"]:
        sys.exit(fixture())
    startup = subprocess.STARTUPINFO()
    startup.dwFlags |= subprocess.STARTF_USESHOWWINDOW
    startup.wShowWindow = subprocess.SW_HIDE
    result = subprocess.run([sys.executable, "-I", __file__, "--child"],
                            creationflags=subprocess.DETACHED_PROCESS,
                            startupinfo=startup, timeout=10)
    print("Isolated Windows console fixture exit", result.returncode)
    sys.exit(result.returncode)
