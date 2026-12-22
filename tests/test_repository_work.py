import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import uuid

from fastapi.testclient import TestClient

from company.core import Company
from company.service import create_app
from company import repo_gateway as git


class RepositoryWorkTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        self.src = root / "sources" / "client"
        self.src.mkdir(parents=True)
        env = patch.dict(os.environ, FS_CORP_LOCAL_REPOS_DIR=str(self.src.parent),
                         FS_CORP_REVIEW_DIR=str(root / "private"), FS_CORP_REVIEW_OWNER="founder")
        env.start()
        self.addCleanup(env.stop)
        git.git(self.src, "init", "-q", "-b", "main")
        (self.src / "README.md").write_text("Base\n")
        git.git(self.src, "add", "README.md")
        git.git(self.src, "commit", "-m", "Base")
        self.base = git.git(self.src, "rev-parse", "HEAD").strip()
        self.c = Company()
        self.addCleanup(self.c.db.close)
        self.c.bootstrap_starter_workspace()
        self.c.register_identity(self.c.ceo, "owner", "owner")
        self.c.register_identity("companion-admin-test", "service", "admin", ["project.enroll"])
        for dep in ("engineering", "quality", "product"):
            self.c.appoint_head(self.c.ceo, dep, dep + "-head")
        self.client = TestClient(create_app(self.c))
        self.url = "/api/v1/repository-work"
        self.auth = {"Authorization": "Bearer owner"}
        self.item = {}
        self.args = dict(source="local", key="client", department="engineering", mode="completion",
                         brief="Update the readme", criteria="Explain the build", budget=100)

    def post(self, action, status=200, retry=None, **payload):
        data = {k: self.item[k] for k in ("id", "revision", "head") if k in self.item}
        r = self.client.post(self.url+"/"+action, json={"payload": data | payload},
                             headers=self.auth | {"Idempotency-Key": retry or uuid.uuid4().hex})
        self.assertEqual(r.status_code, status, r.text)
        if status == 200:
            rid = r.json()["result"]["id"]
            response = self.client.get(self.url, params={"rid": rid}, headers=self.auth)
            self.assertEqual(response.status_code, 200, response.text)
            self.detail = response.json()
            self.item = self.detail["item"]
        return r.json()

    def inspect(self):
        with patch("company.repository_work.model", return_value="PASS\nChanged lines document the build."):
            self.post("inspect")

    def prepare(self):
        self.post("assign", **self.args)
        self.post("save", path="README.md", content="Build\n")
        self.inspect()
        self.post("approve")

    def test_delivery_replay_and_exact_diff(self):
        self.prepare()
        self.assertEqual(self.item["lead"], "engineering-head")
        self.assertIn("+Build", self.detail["diff"])
        self.assertEqual(git.git(self.src, "rev-parse", "HEAD").strip(), self.base)
        self.assertFalse(Path(self.detail["repository"]).is_relative_to(self.src))
        previous = self.item
        result = self.post("merge", retry="deliver")
        self.assertEqual(self.item["status"], "merged")
        self.assertEqual((self.src / "README.md").read_text(), "Build\n")
        self.assertEqual(git.git(self.src, "rev-parse", "HEAD").strip(), self.item["head"])
        self.item = previous
        self.assertEqual(self.post("merge", retry="deliver"), result)
        self.assertEqual(len(self.c.list_head_inbox(self.c.ceo)["items"]), 0)

    def test_no_approval_reuse(self):
        self.prepare()
        old = self.item
        self.post("save", path="notes.md", content="New\n")
        self.post("merge", 409, head=old["head"])
        self.post("merge", 403)
        self.post("approve", 403)
        self.inspect()
        self.post("merge", 403)
        self.assertEqual(git.git(self.src, "rev-parse", "HEAD").strip(), self.base)

    def test_dirty_and_moved_main(self):
        self.prepare()
        (self.src / "README.md").write_text("Personal changes")
        self.post("merge", 403)
        git.git(self.src, "commit", "-am", "New work")
        self.post("merge", 409)
        self.assertEqual((self.src / "README.md").read_text(), "Personal changes")

    def test_reject_unsafe_paths_and_source(self):
        self.post("assign", 403, **(self.args | {"key": "../client"}))
        self.post("assign", **self.args)
        for path in ("../other", ".github/workflows/deploy.yml", "/etc/profile", "src/.env"):
            self.post("save", 422, path=path, content="bad")
        self.post("inspect", 422)
        self.post("close")
        self.post("save", 403, path="ok", content="bad")

    def test_proposal_to_completion(self):
        self.post("assign", **(self.args | {"mode": "proposal", "department": "product", "activate": True}))
        with patch("company.repository_work.model", return_value='{"content":"# Plan"}'):
            self.post("draft", context="README.md", instructions="Plan")
        self.assertIn("+# Plan", self.detail["diff"])
        self.inspect()
        self.post("approve")
        prev = self.item
        self.post("assign", **self.args, proposal=prev["id"], project=prev["project_id"])
        self.assertEqual(self.item["proposal_head"], prev["head"])
        self.assertNotEqual(self.item["id"], prev["id"])
        self.assertEqual(self.item["head"], self.base)
        self.post("merge", 403)

    def test_no_shared_admin_or_forged_actor(self):
        for headers in ({"Authorization": "Bearer admin"},
                        self.auth | {"X-FSTech-Demo-Role": "admin", "X-FSTech-Demo-User": "other"}):
            self.assertEqual(self.client.get(self.url, headers=headers).status_code, 403)
            r = self.client.post(self.url + "/assign", json={"payload": self.args | {"actor": self.c.ceo}},
                                 headers=headers | {"Idempotency-Key": "attack"})
            self.assertEqual(r.status_code, 403)
        allowed = self.auth | {"X-FSTech-Demo-Role": "admin", "X-FSTech-Demo-User": "founder"}
        self.assertEqual(self.client.get(self.url, headers=allowed).status_code, 200)

    def test_github_uses_immutable_id_and_only_pushes_approved_head(self):
        real = git.git
        writes = []
        address = "https://github.com/acme/client.git"

        def transport(directory, *args, **kwargs):
            if kwargs.pop("github", False):
                self.assertIn(address, args)
                if args[0] == "push":
                    writes.append(args)
                args = tuple(str(self.src) if a == address else a for a in args)
            return real(directory, *args, **kwargs)

        real(self.src, "config", "receive.denyCurrentBranch", "updateInstead")
        self.args.update(source="github", key="67")
        with patch("company.github_app.github_configured", return_value=True), \
                patch("company.github_app.repo_by_id", return_value={"id": 67, "full_name": "acme/client"}), \
                patch("company.repo_gateway.git", side_effect=transport):
            self.prepare()
            self.assertFalse(writes)
            self.post("merge")
            self.assertEqual(writes, [("push", address, self.item["head"]+":refs/heads/main")])

    def test_protected_branch_delivery_opens_pr_after_approval_only(self):
        real = git.git
        address = "https://github.com/acme/client.git"

        def transport(directory, *args, **kwargs):
            if kwargs.pop("github", False):
                args = tuple(str(self.src) if a == address else a for a in args)
            return real(directory, *args, **kwargs)

        self.args.update(source="github", key="67")
        with patch("company.github_app.github_configured", return_value=True), \
                patch("company.github_app.repo_by_id", return_value={"id": 67, "full_name": "acme/client"}), \
                patch("company.github_app.github_request", return_value=[]), \
                patch("company.github_app.open_pull_request") as create, \
                patch("company.repo_gateway.git", side_effect=transport):
            self.post("assign", **self.args)
            self.post("save", path="README.md", content="Approved later")
            self.inspect()
            self.post("pr", 403)
            create.assert_not_called()
            self.post("approve")
            create.return_value = dict(number=81, state="open", head={"sha": self.item["head"]},
                                       base={"repo": {"id": 67}, "sha": self.base})
            self.post("pr")
            self.assertEqual(self.item["pr"], "https://github.com/acme/client/pull/81")
            self.assertEqual(real(self.src, "rev-parse", "HEAD").strip(), self.base)
            self.assertEqual(real(self.src, "rev-parse", create.call_args.kwargs["head"]).strip(),
                             self.item["head"])

    def test_changed_lead_and_unapproved_intermediate_revisions(self):
        self.post("assign", **self.args)
        self.post("save", path="README.md", content="Discarded draft")
        discarded = self.item["head"]
        self.post("save", path="README.md", content="Replacement")
        history = git.git(self.detail["repository"], "rev-list", self.item["head"])
        self.assertNotIn(discarded, history)
        self.inspect()
        self.post("approve")
        self.c.appoint_head(self.c.ceo, "engineering", "someone-else")
        self.post("merge", 403)

    def test_review_failure_and_invalid_draft(self):
        self.post("assign", **self.args)
        with patch("company.repository_work.model", return_value="incomplete"):
            self.assertTrue(self.post("draft", path="file.py", instructions="Write")["result"]["error"])
        self.assertEqual(self.item["head"], self.base)
        self.post("save", path="file.py", content="pass")
        with patch("company.repository_work.model", return_value="REVISE\\nMissing tests"):
            self.post("inspect")
        self.post("approve", 403)
        self.assertEqual(self.item["status"], "changes requested")

    def test_legacy_upstream_writes_denied(self):
        self.c.enroll_project(self.c.ceo, "client", "Test")
        self.c.enroll_github(self.c.ceo, "client", "1", "2", [], "company/", ["push"])
        for op, repo in (("open_pr", "2"), ("push", "1"), ("merge", "2")):
            with self.assertRaises(PermissionError):
                self.c.authorize_github_effect("client", op, repo, "company/review")
