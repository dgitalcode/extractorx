"""One window for the whole session.

Windows starts the program once per selected file. The first one listens on a
local pipe; the others hand it their files and leave. This is not a network
connection: only programs on this computer can reach the pipe. Both sides prove
that they know a random key kept in the user's own folder, so another account on
the computer cannot pose as the open window and learn the file names.
"""

from __future__ import annotations

import getpass
import hmac
import json
import os
import secrets
import sys
import threading
import time
from multiprocessing.connection import Client, Listener
from pathlib import Path
from typing import Callable, List, Optional

KEY_FILE = Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "ExtractorX" / "window.key"
_PATIENCE = 8  # seconds


def _address() -> str:
    return rf"\\.\pipe\extractorx-{getpass.getuser()}"


def _key() -> bytes:
    """The shared key, made at the first start."""
    if not KEY_FILE.exists():
        KEY_FILE.parent.mkdir(parents=True, exist_ok=True)
        fresh = KEY_FILE.with_name(f"{KEY_FILE.name}.{os.getpid()}")
        fresh.write_bytes(secrets.token_bytes(32))
        try:
            fresh.rename(KEY_FILE)  # whole or not at all; fails when another start was first
        except FileExistsError:
            fresh.unlink()
    key = KEY_FILE.read_bytes()
    if len(key) != 32:
        raise OSError("The window key is damaged")
    return key


def _sign(key: bytes, role: bytes, *parts: bytes) -> bytes:
    """A proof for one role: what the client signs is useless as a server's answer."""
    return hmac.digest(key, role + b"".join(parts), "sha256")


def _receive(pipe, deadline: float, limit: int = 1_000_000) -> bytes:
    if not pipe.poll(max(0.0, deadline - time.monotonic())):
        raise OSError("The other side does not answer")
    return pipe.recv_bytes(limit)


def hand_over(paths: List[str], address: Optional[str] = None) -> bool:
    """Give ``paths`` to the window that is already open. False when there is none."""
    if sys.platform != "win32":
        return False
    taken = threading.Event()
    deadline = time.monotonic() + _PATIENCE

    def send() -> None:
        try:
            key = _key()
            with Client(address or _address()) as pipe:
                mine = secrets.token_bytes(32)
                pipe.send_bytes(mine)
                answer = _receive(pipe, deadline, 64)
                theirs, proof = answer[:32], answer[32:]
                if not hmac.compare_digest(proof, _sign(key, b"server", mine, theirs)):
                    return
                import ctypes  # only now is the other side known to be ours
                ctypes.windll.user32.AllowSetForegroundWindow(-1)
                body = json.dumps(paths).encode()
                pipe.send_bytes(_sign(key, b"client", mine, theirs, body) + body)
                if _receive(pipe, deadline, 16) == b"ok":
                    taken.set()
        except (OSError, EOFError):
            pass

    # In a thread: a pipe that never answers must not keep the program from starting.
    sender = threading.Thread(target=send, daemon=True, name="ExtractorX-HandOver")
    sender.start()
    sender.join(_PATIENCE)
    return taken.is_set()


def listen(on_paths: Callable[[List[str]], None], address: Optional[str] = None) -> bool:
    """Receive files from later starts. False when another window already does."""
    if sys.platform != "win32":
        return True
    try:
        key = _key()
        listener = Listener(address or _address(), backlog=16)
    except OSError:
        return False

    def serve() -> None:
        while True:
            try:
                with listener.accept() as pipe:
                    deadline = time.monotonic() + _PATIENCE
                    theirs, mine = _receive(pipe, deadline, 32), secrets.token_bytes(32)
                    pipe.send_bytes(mine + _sign(key, b"server", theirs, mine))
                    message = _receive(pipe, deadline)
                    proof, body = message[:32], message[32:]
                    if not hmac.compare_digest(proof, _sign(key, b"client", theirs, mine, body)):
                        continue
                    paths = json.loads(body)  # never pickle
                    if isinstance(paths, list):
                        on_paths([p for p in paths if isinstance(p, str)])
                        pipe.send_bytes(b"ok")
            except (OSError, EOFError, ValueError):
                continue

    threading.Thread(target=serve, daemon=True, name="ExtractorX-Pipe").start()
    return True
