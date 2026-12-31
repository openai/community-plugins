"""Check permissions and path boundaries in a fresh Codex home."""

import os
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(sys.argv[1]).parent))
import watch

home = pathlib.Path(os.environ["CODEX_HOME"])
state = home / "la-watch"
state.mkdir(parents=True)
state.chmod(0o755)  # Make the negative case independent of the runner's umask.


def expect_rejection():
    try:
        store = watch.Store(home)
    except ValueError:
        return
    store.close()
    raise AssertionError("Watch accepted an unsafe state directory")


expect_rejection()
state.chmod(0o700)
target = home / "unrelated"
target.mkdir()
(state / "watchers").symlink_to(target, target_is_directory=True)
expect_rejection()
assert not list(target.iterdir())
