"""Run an offline fixture with either closed input or a scripted terminal."""
import errno
import os
import subprocess


def run_script(args, env, answers=None):
    if answers is None:
        return subprocess.run(args, env=env, stdin=subprocess.DEVNULL, capture_output=True,
                              text=True, timeout=30)

    master, slave = os.openpty()
    with os.fdopen(master, "rb+", buffering=0) as terminal:
        with os.fdopen(slave, "rb+", buffering=0) as child:
            # End with Ctrl-D so an unexpected prompt sees EOF.
            terminal.write(answers.encode() + b"\x04")
            result = subprocess.run(args, env=env, stdin=child, stderr=child,
                                    stdout=subprocess.PIPE, text=True, timeout=30)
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
        result.stderr = errors.decode()
        return result
