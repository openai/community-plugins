import base64
import copy
import importlib.util
import json
from pathlib import Path
import subprocess
import unittest
from unittest.mock import patch


path = Path(__file__).resolve().parents[2] / ".github/scripts/cla_sign.py"
spec = importlib.util.spec_from_file_location("cla_sign", path)
sign = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sign)


class SignTests(unittest.TestCase):
    def setUp(self):
        repo = {"id": sign.REPO_ID}
        user = {"id": 7, "login": "author", "type": "User"}
        self.comment = dict(id=88, body=sign.SIGN, user=user, created_at="2026-01-02T00:00:00Z",
                            issue_url=f"https://api.github.com/repos/{sign.REPO}/issues/5",
                            author_association="NONE")
        self.event = dict(repository=repo, action="created", issue={"number": 5, "pull_request": {"id": 33}},
                          sender={"id": 7}, comment=copy.deepcopy(self.comment))
        self.pr = dict(id=33, number=5, state="open", user=user, commits=1,
                       created_at="2026-01-01T00:00:00Z", base=dict(repo=repo, ref="main"),
                       head=dict(repo=dict(id=44, fork=True), ref="topic", label="author:topic", sha="a"*40))
        self.run = dict(event="pull_request", path=sign.WORKFLOW, id=19, workflow_id=9,
                        repository=repo, head_repository={"id": 44}, head_branch="topic",
                        head_sha="a"*40, created_at="2026-01-01T01:00:00Z", pull_requests=[],
                        status="completed", conclusion="failure")
        self.job = dict(id=20, name=sign.JOB, head_sha="a"*40, conclusion="failure")
        self.runs = [self.run]
        self.jobs = [self.job]
        self.owners = [self.pr]
        self.authors = [user]
        self.agreement = {"type": "file", "size": 300}
        self.document = {"signedContributors": [], "other": True}
        self.conflict = False
        self.writes = []
        self.posts = []
        self.blob = "original"
        self.poll = None
        self.patchers = [patch.object(sign, "api", self.request), patch.object(sign.time, "sleep")]
        for p in self.patchers:
            p.start()
            self.addCleanup(p.stop)

    def request(self, path, method="GET", data=None):
        if method == "PUT":
            self.assertEqual((path, data["branch"], data["sha"]),
                             (sign.REGISTER, "cla-signatures", self.blob))
            self.writes.append(data)
            if self.conflict:
                self.conflict = False
                self.document["signedContributors"].append({"comment_id": 42})
                self.blob = "other"
                raise sign.Conflict()
            self.document = json.loads(base64.b64decode(data["content"]))
            return
        if method == "POST":
            self.posts.append(path)
            return
        self.assertEqual(method, "GET")
        if path == "issues/comments/88":
            return self.comment
        if path == "contents/CLA.md?ref=main":
            return self.agreement
        if path == f"{sign.REGISTER}?ref=cla-signatures":
            return dict(sha=self.blob, content=base64.b64encode(json.dumps(self.document).encode()))
        if path == "pulls/5":
            return copy.deepcopy(self.pr)
        if path == "pulls/5/commits?per_page=100":
            return [{"author": author} for author in self.authors]
        if path == "pulls?state=all&head=author%3Atopic&per_page=2":
            return self.owners
        if path == f"actions/runs?event=pull_request&head_sha={'a'*40}&per_page=100":
            if self.poll:
                self.poll()
            return dict(total_count=len(self.runs), workflow_runs=self.runs)
        if path == "actions/runs/19/jobs?filter=latest":
            return dict(total_count=len(self.jobs), jobs=self.jobs)
        raise AssertionError(path)

    def recheck(self):
        self.event["comment"]["body"] = self.comment["body"] = "recheck"
        sign.handle(self.event)

    def test_first_fork_signature_records_only_commenter_and_refreshes(self):
        sign.handle(self.event)
        self.assertEqual(self.document, {"other": True, "signedContributors": [
            dict(name="author", id=7, comment_id=88, created_at=self.comment["created_at"],
                 repoId=sign.REPO_ID, pullRequestNo=5)
        ]})
        self.assertEqual(self.posts, ["actions/jobs/20/rerun"])

    def test_replay_is_idempotent_and_preserves_older_evidence(self):
        self.document["signedContributors"].append({"id": 7, "comment_id": 15})
        sign.handle(self.event)
        sign.handle(self.event)
        self.assertEqual(len(self.writes), 1)
        self.assertEqual(len(self.document["signedContributors"]), 2)

    def test_parallel_signature_is_preserved_after_conflict(self):
        self.conflict = True
        sign.handle(self.event)
        self.assertEqual([w["sha"] for w in self.writes], ["original", "other"])
        self.assertEqual([r["comment_id"] for r in self.document["signedContributors"]], [42, 88])

    def test_invalid_signature_events_never_write(self):
        for change in ("edited", "sender", "other_issue", "wrong_repo", "not_author", "no_agreement",
                       "closed", "wrong_base", "not_exact"):
            with self.subTest(change=change):
                original = copy.deepcopy((self.event, self.comment, self.authors, self.pr, self.agreement))
                if change == "edited":
                    self.comment["body"] = "recheck"
                elif change == "sender":
                    self.event["sender"]["id"] = 99
                elif change == "other_issue":
                    self.comment["issue_url"] += "1"
                elif change == "wrong_repo":
                    self.event["repository"]["id"] = 42
                elif change == "not_author":
                    self.authors = [{"id": 4}]
                elif change == "no_agreement":
                    self.agreement["size"] = 0
                elif change == "closed":
                    self.pr["state"] = "closed"
                elif change == "wrong_base":
                    self.pr["base"]["ref"] = "other"
                else:
                    self.comment["body"] = self.event["comment"]["body"] = sign.SIGN + "!"
                with self.assertRaises(ValueError):
                    sign.handle(self.event)
                self.assertEqual(self.writes + self.posts, [])
                self.event, self.comment, self.authors, self.pr, self.agreement = original

    def test_recheck_does_not_sign_and_uses_latest_matching_run(self):
        self.run["pull_requests"] = [{"id": 33}]
        self.runs.extend([dict(self.run, id=10), dict(self.run, id=21, path="unrelated.yml")])
        self.recheck()
        self.assertEqual(self.writes, [])
        self.assertEqual(self.posts, ["actions/jobs/20/rerun"])

    def test_no_retry_when_already_green(self):
        self.run["conclusion"] = "success"
        self.recheck()
        self.assertEqual(self.writes + self.posts, [])

    def test_outsider_cannot_request_retry_but_maintainer_can(self):
        self.authors = [{"id": 8}]
        self.pr["user"] = {"id": 8}
        with self.assertRaisesRegex(ValueError, "contributors or maintainers"):
            self.recheck()
        self.assertEqual(self.writes + self.posts, [])
        self.comment["author_association"] = "COLLABORATOR"
        self.recheck()
        self.assertEqual(self.posts, ["actions/jobs/20/rerun"])

    def test_ambiguous_fork_keeps_signature_but_refuses_retry(self):
        self.owners.append({"id": 81})
        with self.assertRaisesRegex(RuntimeError, "maintainer"):
            sign.handle(self.event)
        self.assertEqual(len(self.writes), 1)
        self.assertEqual(self.posts, [])

    def test_same_branch_name_or_sha_cannot_redirect_retry(self):
        for mutation in (dict(head_repository={"id": 8}), dict(head_branch="other"), dict(head_sha="b"*40),
                         dict(event="push"), dict(path="other.yml"), dict(pull_requests=[{"id": 55}]),
                         dict(created_at="2025-01-01T00:00:00Z")):
            with self.subTest(mutation=mutation):
                self.runs = [dict(self.run, **mutation)]
                with self.assertRaisesRegex(RuntimeError, "maintainer"):
                    self.recheck()
                self.assertFalse(self.posts)

    def test_does_not_retry_unrelated_or_dependent_jobs(self):
        for jobs in ([dict(self.job, name="other")], [self.job, self.job],
                     [dict(self.job, head_sha="b"*40)]):
            self.jobs = jobs
            with self.assertRaisesRegex(ValueError, "maintainer"):
                self.recheck()
            self.assertFalse(self.posts)

    def test_refuses_moved_head(self):
        self.poll = lambda: self.pr["head"].update(sha="b"*40)
        with self.assertRaisesRegex(ValueError, "maintainer"):
            self.recheck()
        self.assertFalse(self.posts)

    def test_approval_required_is_never_retried(self):
        self.run["conclusion"] = "action_required"
        with self.assertRaisesRegex(ValueError, "maintainer"):
            self.recheck()
        self.assertFalse(self.posts)

    def test_waits_for_inflight_verifier(self):
        states = iter(["in_progress", "completed"])
        self.poll = lambda: self.run.update(status=next(states))
        self.recheck()
        self.assertEqual(self.posts, ["actions/jobs/20/rerun"])

    def test_api_conflict_detection_and_no_shell(self):
        conflict = subprocess.CompletedProcess([], 1, "", "gh: conflict (HTTP 409)")
        # Exercise the real adapter rather than the in-memory API used above.
        self.patchers[0].stop()
        with patch.object(sign.subprocess, "run", return_value=conflict) as run:
            with self.assertRaises(sign.Conflict):
                sign.api(sign.REGISTER, "PUT", {"message": "$(false)"})
            args, kwargs = run.call_args
            self.assertNotIn("$(false)", args[0])
            self.assertFalse(kwargs.get("shell"))
            self.assertIn("$(false)", kwargs["input"])
