"""Non-blocking, process-scoped file locks for local singleton services."""

from contextlib import contextmanager
from pathlib import Path

from .process_tree import IS_WINDOWS


@contextmanager
def try_lock(path: Path):
    """The OS releases the lock even after a crash. The PID is for display only."""
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    with path.open("a+b") as lock:
        lock.seek(0)
        try:
            if IS_WINDOWS:
                import msvcrt
                msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except (PermissionError, BlockingIOError):
            yield False
        else:
            yield True
