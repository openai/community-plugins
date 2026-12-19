"""Exercise the verifier that the organization workflow rule pins, without network access."""
import base64
from contextlib import redirect_stdout
from copy import deepcopy
from io import StringIO
import json
from pathlib import Path
import subprocess
import textwrap
import types
import unittest
from unittest.mock import patch


FILE = Path(__file__).resolve().parents[2] / ".github/workflows/cla-verify.yml"
WORKFLOW = FILE.read_text(encoding="utf-8")
# The only step is a Python block. Running its source avoids maintaining a second verifier.
SOURCE = textwrap.dedent(WORKFLOW.split("        run: |\n", 1)[1])


class Verification(unittest.TestCase):
    def setUp(self):
        self.v = types.ModuleType("cla")
        exec(compile(SOURCE, str(FILE), "exec"), self.v.__dict__)
        self.head = "a" * 40
        self.user = {"id": 42, "type": "User", "login": "author"}
        self.pr = {
            "number": 1, "state": "open", "user": self.user,
            "base": {"repo": {"id": 1342175101}, "ref": "main", "sha": "b" * 40},
            "head": {"sha": self.head}, "commits": 1,
        }
        self.env = {
            "REPOSITORY_ID": "1342175101", "GITHUB_REF": "refs/pull/1/merge",
            "PR_NUMBER": "1", "PR_HEAD": self.head, "GITHUB_SHA": "c" * 40,
        }
        self.rows = [{"repoId": 1342175101, "id": 42, "comment_id": 80, "pullRequestNo": 5}]
        self.comment = {
            "id": 80, "user": self.user, "body": "I have read the CLA Document and I hereby sign the CLA",
            "issue_url": "https://api.github.com/repos/openai/community-plugins/issues/5",
        }
        self.commits = [{"sha": self.head, "author": self.user, "commit": {"message": "example"}}]
        self.agreement = {"type": "file", "size": 123}
        self.parents = [{"sha": "b" * 40}, {"sha": self.head}]
        self.pr_reads = self.registry_reads = 0
        self.move_head = self.move_registry = False

    def read(self, path):
        if path == "pulls/1":
            self.pr_reads += 1
            result = deepcopy(self.pr)
            if self.move_head and self.pr_reads > 1:
                result["head"]["sha"] = "d" * 40
            return result
        if path == "pulls/1/commits?per_page=100":
            return self.commits
        if path == "contents/CLA.md?ref=" + "b" * 40:
            return self.agreement
        if path == "contents/signatures/cla.json?ref=cla-signatures":
            self.registry_reads += 1
            data = json.dumps({"signedContributors": self.rows}).encode()
            changed = self.move_registry and self.registry_reads > 1
            return {"sha": "new" if changed else "old", "content": base64.b64encode(data)}
        if path == "issues/comments/80":
            return self.comment
        if path == "issues/comments/81":
            raise self.v.Invalid("deleted")
        if path == "pulls/5":
            return {"number": 5}
        if path == "commits/" + "c" * 40:
            return {"parents": self.parents}
        raise AssertionError(f"Unexpected request {path}")

    def check(self):
        with patch.object(self.v, "read", self.read), redirect_stdout(StringIO()) as out:
            self.v.verify(*self.v.event(self.env))
        return out.getvalue()

    def reject(self, reason):
        with self.assertRaisesRegex(self.v.Invalid, reason):
            self.check()

    def test_read_only(self):
        self.assertNotIn("uses:", WORKFLOW)
        self.assertNotIn(": write", WORKFLOW)
        failed = subprocess.CalledProcessError(1, "gh")
        success = subprocess.CompletedProcess([], 0, b'{"value":1}')
        with patch.object(subprocess, "run", side_effect=[failed, success]) as run, patch("time.sleep"):
            self.assertEqual(self.v.read("pulls/1"), {"value": 1})
        self.assertEqual(run.call_count, 2)
        self.assertEqual(run.call_args.args[0],
                         ["gh", "api", "--method", "GET", "repos/openai/community-plugins/pulls/1"])

    def test_signed_with_renamed_account_and_coauthor(self):
        self.comment["user"] = dict(self.user, login="older-name")
        self.commits[0]["commit"]["message"] = "untrusted\n\nCo-authored-by: another person"
        output = self.check()
        self.assertIn("coauthor trailers: 1", output)
        self.assertNotIn("untrusted", output)

    def test_sign_then_check(self):
        row = self.rows.pop()
        self.reject("I have read the CLA Document and I hereby sign the CLA")
        self.rows.append(row)
        self.check()

    def test_duplicate_with_deleted_comment_and_older_valid_evidence(self):
        self.rows.append(dict(self.rows[0], comment_id=81))
        self.check()
        self.rows.pop(0)
        self.reject("No verified signature")

    def test_wrong_comment(self):
        for change in ({"body": "recheck"}, {"user": {"id": 43}}, {"issue_url": "https://example.org"},
                       {"id": 81}):
            with self.subTest(change=change), patch.dict(self.comment, change):
                self.reject("No verified signature")

    def test_wrong_repository(self):
        self.rows[0]["repoId"] += 1
        self.reject("No verified signature")
        self.pr["base"]["repo"]["id"] += 1
        self.reject("revision changed")

    def test_missing_agreement_or_invalid_register(self):
        self.agreement["size"] = 0
        self.reject("Missing CLA")
        self.agreement["size"] = 123
        self.rows = {}
        self.reject("Invalid signature register")

    def test_unmapped_author_and_unrelated_opener(self):
        self.commits[0]["author"] = None
        self.reject("linked GitHub account")
        self.commits[0]["author"] = self.user
        self.pr["user"] = {"id": 91}
        self.reject("opener")

    def test_second_unsigned_author(self):
        self.pr["commits"] = 2
        self.commits.append({"sha": "d" * 40, "author": dict(self.user, id=55)})
        self.reject("No verified signature for GitHub account ID 55")

    def test_partial_or_oversized_history(self):
        self.pr["commits"] = 2
        self.reject("Incomplete PR history")
        self.pr["commits"] = 101
        self.reject("100 commits")
        self.pr["commits"] = 1
        self.commits[0]["sha"] = "d" * 40
        self.reject("Incomplete PR history")

    def test_changed_inputs(self):
        self.move_registry = True
        self.reject("Signatures changed")
        self.move_registry = False
        self.move_head = True
        self.pr_reads = 0
        self.reject("PR changed")

    def test_missing_fork_payload_uses_event_revision(self):
        self.env.update(PR_NUMBER="", PR_HEAD="")
        self.check()
        self.parents[1]["sha"] = "d" * 40
        self.reject("revision changed")
        self.parents.pop()
        self.reject("merge commit")
        self.env["GITHUB_REF"] = "refs/heads/main"
        self.reject("identify the PR")

    def test_mismatched_event(self):
        self.env["PR_NUMBER"] = "2"
        self.reject("identify the PR")
        self.env["REPOSITORY_ID"] = "123"
        self.reject("Unexpected repository")

    def test_only_known_bot_accounts_are_exempt(self):
        self.rows = []
        self.user.update(login="dependabot[bot]", type="Bot")
        self.reject("No verified signature")
        self.user.update(id=49699333)
        self.check()
        self.user.update(id=41898282, login="github-actions[bot]")
        self.check()
        self.user["type"] = "User"
        self.reject("No verified signature")


if __name__ == "__main__":
    unittest.main()
