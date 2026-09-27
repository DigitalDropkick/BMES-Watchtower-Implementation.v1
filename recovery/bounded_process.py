"""Bound child lifetime and output before decoding; never log child diagnostics."""
import os
import selectors
import signal
import subprocess
import time


def lines(argv, payload, timeout, on_line, limit=16384):
    if timeout <= 0:
        raise TimeoutError("expired transport")
    process = subprocess.Popen(argv, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                               stderr=subprocess.DEVNULL, start_new_session=True)
    deadline = time.monotonic() + timeout
    selector = selectors.DefaultSelector()
    try:
        data = payload.encode()
        if len(data) > 8192:
            raise ValueError("request too large")
        # A child that never reads stdin must still honor the transport deadline.
        os.set_blocking(process.stdin.fileno(), False)
        selector.register(process.stdin, selectors.EVENT_WRITE)
        selector.register(process.stdout, selectors.EVENT_READ)
        pending, total, written = b"", 0, 0
        while selector.get_map():
            left = deadline - time.monotonic()
            if left <= 0:
                raise TimeoutError("transport timeout")
            for key, _ in selector.select(min(left, 0.2)):
                if key.fileobj is process.stdin:
                    written += os.write(process.stdin.fileno(), data[written:])
                    if written == len(data):
                        selector.unregister(process.stdin)
                        process.stdin.close()
                    continue
                chunk = os.read(key.fileobj.fileno(), 4096)
                if not chunk:
                    selector.unregister(key.fileobj)
                    continue
                total += len(chunk)
                if total > limit:
                    raise ValueError("transport output limit")
                pending += chunk
                while b"\n" in pending:
                    line, pending = pending.split(b"\n", 1)
                    on_line(line.decode("utf-8"))
        if pending:
            raise ValueError("incomplete transport record")
        try:
            return process.wait(timeout=max(0.01, deadline - time.monotonic()))
        except subprocess.TimeoutExpired as error:
            raise TimeoutError("transport timeout") from error
    finally:
        selector.close()
        if process.poll() is None:
            os.killpg(process.pid, signal.SIGTERM)
            try:
                process.wait(timeout=0.5)
            except subprocess.TimeoutExpired:
                os.killpg(process.pid, signal.SIGKILL)
                process.wait(timeout=1)
        process.stdout.close()
        if not process.stdin.closed:
            process.stdin.close()
