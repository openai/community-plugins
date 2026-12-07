"""Exercise the actual merge lock step without GitHub credentials or network."""
import json
import os
from pathlib import Path
import subprocess
import textwrap
import unittest


WORKFLOW = Path(__file__).resolve().parents[2] / ".github/workflows/cla.yml"
STEP = textwrap.dedent(WORKFLOW.read_text().split("\n  lock:\n")[1].split("run: |\n", 1)[1])
BASE = {"repo": {"id": 1342175101}, "ref": "main"}
MERGED = dict(number=42, base=BASE, merged_at="2026-01-01", merge_commit_sha="abc", locked=False)
STUB = """
sleep() { :; }
gh() {
  if [[ "$*" == "api --paginate repos/openai/community-plugins/commits/abc/pulls?per_page=100" ]]; then
    echo lookup >&2
    if [[ $delay == 0 ]]; then echo '[]'; else printf '%s\\n' "$PAGES"; fi
  else
    printf '%s\\n' "$*"
  fi
}
"""


class LockTest(unittest.TestCase):
    def run_step(self, *pages):
        return subprocess.run(
            ["bash", "-c", STUB + STEP], text=True, capture_output=True,
            env={"PATH": os.environ["PATH"], "GITHUB_SHA": "abc",
                 "PAGES": "\n".join(map(json.dumps, pages))},
        )

    def test_retries_then_locks_only_exact_merge_across_pages(self):
        others = [dict(MERGED, **change) for change in (
            dict(base=dict(BASE, ref="release")), dict(base=dict(BASE, repo={"id": 2})),
            dict(merged_at=None), dict(merge_commit_sha="def"), dict(locked=True),
        )]
        result = self.run_step(others, [MERGED])
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stderr.count("lookup"), 2)
        self.assertEqual(result.stdout.strip(),
                         "api --method PUT repos/openai/community-plugins/issues/42/lock")

    def test_direct_push_stops_after_bounded_lookups(self):
        result = self.run_step([])
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stderr.count("lookup"), 3)
        self.assertNotIn("PUT", result.stdout)

    def test_invalid_number_cannot_change_request_path(self):
        result = self.run_step([dict(MERGED, number="../1")])
        self.assertNotEqual(result.returncode, 0)
        self.assertNotIn("PUT", result.stdout)
