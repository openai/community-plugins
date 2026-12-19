"""Screen one local file without rendering its contents or following links."""

import os
import stat
import sys
from pathlib import Path

# Run with -I -B -S. Only add the installed script directory after the stdlib.
HERE = Path(__file__).resolve().parent
sys.path.append(str(HERE))
from structural_filter import StructuralFilter

MAX_CHARS = 4000
MAX_BYTES = 4 * MAX_CHARS
EXAMPLES = {"ticket", "override"}


def read_text(root, name):
    parts = name.split("/")
    if any(not part or part.startswith(".") for part in parts):
        raise ValueError
    # Walk relative to open directories so a parent cannot become a symlink
    # between validation and the read. Refuse special files before opening.
    flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK
    directory = os.open(root, flags | os.O_DIRECTORY)
    try:
        for part in parts[:-1]:
            child = os.open(part, flags | os.O_DIRECTORY, dir_fd=directory)
            os.close(directory)
            directory = child
        before = os.stat(parts[-1], dir_fd=directory, follow_symlinks=False)
        if not stat.S_ISREG(before.st_mode) or before.st_nlink != 1:
            raise ValueError
        fd = os.open(parts[-1], flags, dir_fd=directory)
        try:
            opened = os.fstat(fd)
            if not os.path.samestat(before, opened) or opened.st_size > MAX_BYTES:
                raise ValueError
            with open(fd, "rb", closefd=False) as stream:
                data = stream.read(MAX_BYTES + 1)
            after = os.fstat(fd)
            if (after.st_nlink != 1 or len(data) != opened.st_size
                    or opened.st_ctime_ns != after.st_ctime_ns):
                raise ValueError
        finally:
            os.close(fd)
    finally:
        os.close(directory)
    text = data.decode("utf-8")
    if not text.strip() or len(text) > MAX_CHARS or "\x00" in text:
        raise ValueError
    return text


def main(args):
    try:
        if len(args) != 2 or sys.platform not in {"darwin", "linux"}:
            raise ValueError
        mode, name = args
        if mode == "--example" and name in EXAMPLES:
            text = read_text(HERE.parent / "examples", name + ".txt")
        elif mode == "--file":
            text = read_text(".", name)
        else:
            raise ValueError
        result = StructuralFilter(max_input_length=MAX_CHARS).check(text)
    except Exception:
        # Paths, decoder errors and library exceptions can contain input.
        print("HOLD | screening unavailable")
        return 2
    if result.blocked:
        # The pinned filter emits fixed rule labels for in-bounds input.
        print("MATCH | structural only | " + " / ".join(result.reasons))
        return 1
    print("NO MATCH | structural only | safety unknown")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
