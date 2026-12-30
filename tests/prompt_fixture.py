"""Run an offline fixture with either closed input or a scripted terminal."""
from concurrent.futures import ThreadPoolExecutor
import errno
import os
import subprocess
import termios


def read_terminal(terminal):
    errors = bytearray()
    while True:
        try:
            chunk = terminal.read(65536)
        except OSError as exc:
            if exc.errno != errno.EIO:  # Linux reports EIO when the slave closes.
                raise
            break
        if not chunk:
            break
        errors.extend(chunk)
    return errors.decode()


def run_script(args, env, answers=None):
    if answers is None:
        return subprocess.run(args, env=env, stdin=subprocess.DEVNULL, capture_output=True,
                              text=True, timeout=30)

    master, slave = os.openpty()
    with os.fdopen(master, "rb+", buffering=0) as terminal, ThreadPoolExecutor(1) as pool:
        with os.fdopen(slave, "rb+", buffering=0) as child:
            attrs = termios.tcgetattr(slave)
            attrs[3] &= ~(termios.ECHO | termios.ECHONL)
            termios.tcsetattr(slave, termios.TCSANOW, attrs)
            # Drain stderr while subprocess.run reads stdout so neither buffer fills.
            errors = pool.submit(read_terminal, terminal)
            # End with Ctrl-D so an unexpected prompt sees EOF.
            terminal.write(answers.encode() + b"\x04")
            result = subprocess.run(args, env=env, stdin=child, stderr=child,
                                    stdout=subprocess.PIPE, text=True, timeout=30)
        result.stderr = errors.result()
        return result
