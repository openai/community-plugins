"""Handle a signature or recheck from a trusted default-branch issue_comment job."""
import base64
import json
import os
from pathlib import Path
import subprocess
import time
from urllib.parse import urlencode

REPO = "openai/community-plugins"
REPO_ID = 1342175101
SIGN = "I have read the CLA Document and I hereby sign the CLA"
REGISTER = "contents/signatures/cla.json"
BRANCH = "cla-signatures"
WORKFLOW = ".github/workflows/cla-verify.yml"
JOB = "Verify CLA signatures"
FALLBACK = ("Could not safely refresh the verifier. Check the current PR head. "
            "Ask a maintainer to approve a pending fork run or rerun its failed "
            "CLA job. If unavailable, reopen the PR or push a new revision.")


class Conflict(Exception):
    pass


def api(path, method="GET", data=None):
    command = ["gh", "api", "--method", method, f"repos/{REPO}/{path}"]
    if data is not None:
        command.extend(["--input", "-"])
    result = subprocess.run(command, input=json.dumps(data) if data is not None else None,
                            text=True, capture_output=True, timeout=30)
    if result.returncode:
        if "(HTTP 409)" in result.stderr:
            raise Conflict("Concurrent GitHub update. Retry the request.")
        raise RuntimeError(f"GitHub {method} failed for {path.split('?')[0]}")
    return json.loads(result.stdout) if result.stdout.strip() else None


def require(condition, message):
    if not condition:
        raise ValueError(message)


def identity(value):
    require(type(value) is int and value > 0, "Missing GitHub ID")
    return value


def live_comment(event, number):
    original = event["comment"]
    cid = identity(original["id"])
    uid = identity(event["sender"]["id"])
    comment = api(f"issues/comments/{cid}")
    require(comment["id"] == cid and comment["user"]["id"] == original["user"]["id"] == uid
            and comment["user"]["type"] == "User"
            and comment["issue_url"] == f"https://api.github.com/repos/{REPO}/issues/{number}"
            and comment["body"] == original["body"] and comment["body"] in (SIGN, "recheck"),
            "The original comment, author or pull request no longer matches")
    return comment


def record(event, number):
    # Compare-and-swap the blob. On contention, merge into the newest version.
    for _ in range(4):
        comment = live_comment(event, number)
        require(comment["body"] == SIGN, "Only the exact signing phrase can add a signature")
        user = comment["user"]
        entry = dict(name=user["login"], id=user["id"], comment_id=comment["id"],
                     created_at=comment["created_at"], repoId=REPO_ID, pullRequestNo=number)
        blob = api(f"{REGISTER}?ref={BRANCH}")
        document = json.loads(base64.b64decode(blob["content"]))
        rows = document["signedContributors"]
        require(isinstance(rows, list), "Invalid signature register")
        for row in rows:
            if row["comment_id"] == comment["id"]:
                require(all(row[key] == entry[key] for key in ("id", "repoId", "pullRequestNo")),
                        "Conflicting existing signature")
                return
        rows.append(entry)
        content = (json.dumps(document, indent=2, ensure_ascii=False) + "\n").encode()
        try:
            api(REGISTER, "PUT", dict(branch=BRANCH, sha=blob["sha"],
                                      message=f"Record contributor signature on #{number}",
                                      content=base64.b64encode(content).decode()))
            return
        except Conflict:
            continue
    raise Conflict("Signature register kept changing. Submit the signing phrase again.")


def matches(run, pr):
    head = pr["head"]
    if (run["event"] != "pull_request" or run["path"] != WORKFLOW
            or run["repository"]["id"] != REPO_ID
            or (run["head_repository"] or {}).get("id") != head["repo"]["id"]
            or run["head_branch"] != head["ref"] or run["head_sha"] != head["sha"]):
        return False
    if run["pull_requests"]:
        return any(p["id"] == pr["id"] for p in run["pull_requests"])
    # GitHub omits associations for forks. Ref names alone are not unique.
    if not head["repo"]["fork"] or run["created_at"] < pr["created_at"]:
        return False
    query = urlencode(dict(state="all", head=head["label"], per_page=2))
    candidates = api(f"pulls?{query}")
    return len(candidates) == 1 and candidates[0]["id"] == pr["id"]


def refresh(pr):
    head = pr["head"]["sha"]
    for attempt in range(4):
        runs = api(f"actions/runs?event=pull_request&head_sha={head}&per_page=100")
        require(runs["total_count"] == len(runs["workflow_runs"]), FALLBACK)
        # A local workflow and an organization rule can both run on one commit.
        latest = {}
        for run in sorted(runs["workflow_runs"], key=lambda r: r["id"], reverse=True):
            if matches(run, pr):
                latest.setdefault(run["workflow_id"], run)
        if latest and all(r["status"] == "completed" for r in latest.values()):
            break
        if attempt < 3:
            time.sleep(4)
    else:
        raise RuntimeError(FALLBACK)

    for run in latest.values():
        if run["conclusion"] == "success":
            continue
        require(run["conclusion"] == "failure", FALLBACK)
        jobs = api(f"actions/runs/{identity(run['id'])}/jobs?filter=latest")
        # GitHub also retries dependent jobs. Accept only a single-job verifier.
        require(jobs["total_count"] == len(jobs["jobs"]) == 1, FALLBACK)
        job = jobs["jobs"][0]
        require(job["name"] == JOB and job["head_sha"] == head
                and job["conclusion"] == "failure", FALLBACK)
        current = api(f"pulls/{pr['number']}")
        require(current["id"] == pr["id"] and current["state"] == "open"
                and current["base"]["ref"] == "main" and current["head"]["sha"] == head
                and current["head"]["ref"] == pr["head"]["ref"]
                and (current["head"]["repo"] or {}).get("id") == pr["head"]["repo"]["id"], FALLBACK)
        api(f"actions/jobs/{identity(job['id'])}/rerun", "POST")


def handle(event):
    require(event["action"] == "created" and event["repository"]["id"] == REPO_ID
            and event["issue"].get("pull_request"), "Expected a PR comment in community-plugins")
    number = identity(event["issue"]["number"])
    pr = api(f"pulls/{number}")
    require(pr["number"] == number and pr["state"] == "open" and pr["base"]["ref"] == "main"
            and pr["base"]["repo"]["id"] == REPO_ID and pr["head"]["repo"],
            "Expected an open PR targeting community-plugins main")
    comment = live_comment(event, number)
    uid = comment["user"]["id"]
    agreement = api("contents/CLA.md?ref=main")
    require(agreement["type"] == "file" and agreement["size"] > 0, "Missing agreement")
    require(1 <= pr["commits"] <= 100, "Expected 1 to 100 commits")
    commits = api(f"pulls/{number}/commits?per_page=100")
    require(len(commits) == pr["commits"], "Incomplete commit list")
    author = any((c["author"] or {}).get("id") == uid for c in commits)
    if comment["body"] == SIGN:
        require(author, "Only a commit author may sign for themselves here")
        record(event, number)
        print("Signature recorded or already on file.")
    else:
        require(author or uid == pr["user"]["id"] or
                comment["author_association"] in ("OWNER", "MEMBER", "COLLABORATOR"),
                "Only contributors or maintainers can request a recheck")
    try:
        refresh(pr)
    except (RuntimeError, Conflict, subprocess.TimeoutExpired) as exc:
        raise RuntimeError(FALLBACK) from exc


if __name__ == "__main__":
    require(os.environ["GITHUB_EVENT_NAME"] == "issue_comment"
            and os.environ["GITHUB_REPOSITORY"] == REPO
            and os.environ["GITHUB_REF"] == "refs/heads/main", "Expected the trusted comment workflow")
    handle(json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_text()))
