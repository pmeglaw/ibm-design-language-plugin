"""Harness tests with synthetic CLI outputs; these do not evaluate model quality."""
from __future__ import annotations
import base64
import copy
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import textwrap
import unittest
from unittest.mock import patch
import evaluate as ev

TEST_ROOT = Path(os.environ.get("IBM_EVAL_TEST_TMP", Path.cwd() / "work" / "eval-tests")).resolve()
PNG = base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+aXioAAAAASUVORK5CYII=")


class HarnessTests(unittest.TestCase):
    def setUp(self):
        TEST_ROOT.mkdir(parents=True, exist_ok=True)
        self.temp = tempfile.TemporaryDirectory(prefix="harness-", dir=TEST_ROOT)
        self.root = Path(self.temp.name).resolve()
        self.assertTrue(self.root.is_relative_to(TEST_ROOT))
        self.skill = self.root / "skill"
        self.skill.mkdir()
        (self.skill / "SKILL.md").write_text("---\nname: fixture\ndescription: test\n---\nUse exact fixture.\n")
        self.suite = {"schema_version": 2, "evals": [
            {"id": 1, "kind": "guidance", "prompt": "Explain a control.", "visual_dimensions": [],
             "assertions": [{"id": "a1", "criterion": "Correct semantics"}]},
            {"id": 2, "kind": "artifact", "prompt": "Create a view.", "visual_dimensions": ["layout"],
             "assertions": [{"id": "a2", "criterion": "Working view"}]}]}
        self.suite_path = self.skill / "evals.json"
        ev.write_json(self.suite_path, self.suite)
        self.results = self.root / "results"
        self.context = self.root / "AGENTS.md"
        self.context.write_text("Fixture context only.")
        self.manifest = ev.prepare(self.skill, self.results, self.suite_path,
                                   "fixture-model", "high", None, [self.context])
        self.failure = None
        self.bad_sha = False
        self.no_artifact = False
        self.declared_artifacts = None

    def tearDown(self):
        # Confirm the managed temporary tree stays under the intended test root.
        self.assertTrue(self.root.is_relative_to(TEST_ROOT))
        self.temp.cleanup()

    @unittest.skipUnless(os.name == "nt", "Windows extended-path regression")
    def test_long_windows_path_remains_in_workspace_fingerprint(self):
        nested = self.root / "workspace" / ".npm-cache" / ("a" * 120)
        source = nested / ("b" * 120)
        self.assertGreater(len(str(source)), 260)
        prefix = "\\\\?\\"
        extended_dir = Path(prefix + str(nested))
        extended_file = Path(prefix + str(source))
        extended_dir.mkdir(parents=True)
        payload = b"cache bytes are still fingerprinted"
        extended_file.write_bytes(payload)
        try:
            hashes = ev.tree_hashes(self.root / "workspace")
            expected = hashlib.sha256(payload).hexdigest()
            self.assertEqual(hashes[source.relative_to(self.root / "workspace").as_posix()], expected)
            extended_file.write_bytes(b"changed cache bytes")
            self.assertNotEqual(ev.file_hash(source), expected)
        finally:
            # Remove only this test's known extended-path file and directory.
            extended_file.unlink()
            extended_dir.rmdir()

    def test_file_hash_preserves_binary_bytes(self):
        source = self.root / "binary.dat"
        payload = b"\x00\r\n\x1a\xff"
        source.write_bytes(payload)
        self.assertEqual(ev.file_hash(source), hashlib.sha256(payload).hexdigest())

    @unittest.skipUnless(os.name == "posix", "POSIX device-file regression")
    def test_file_hash_rejects_device(self):
        with self.assertRaisesRegex(ev.EvaluationError, "not a regular file"):
            ev.file_hash(Path(os.devnull))

    @unittest.skipUnless(os.name == "posix" and hasattr(os, "mkfifo"), "POSIX FIFO regression")
    def test_fifo_hashing_fails_within_external_deadline(self):
        # Bound the whole worker: a regression must fail, never hang the test suite.
        worker = textwrap.dedent("""
            import os
            from pathlib import Path
            import sys
            from unittest.mock import patch
            import evaluate as ev
            from test_evaluate import HarnessTests

            fixture = HarnessTests()
            fixture.setUp()
            try:
                if sys.argv[1] == "generated":
                    assert fixture.run_fixture([1])[0]["status"] == "awaiting_review"
                    def generated(command, **kwargs):
                        result = fixture.fake_cli(command, **kwargs)
                        if command[-1] != "--version":
                            workspace = Path(command[command.index("--cd") + 1])
                            os.mkfifo(workspace / "undeclared.fifo")
                        return result
                    with patch.object(ev.subprocess, "run", side_effect=generated):
                        result = ev.run_cases(fixture.results, "synthetic-codex", 30, [2])[0]
                    assert result["status"] == "execution_failed", result
                    assert "not a regular file" in result["error"], result
                    case_root = fixture.results / "case-02"
                    saved = ev.read_json(case_root / "execution.json")
                    assert saved["status"] == "execution_failed" and saved["finished_at"]
                    assert not (case_root / "review.template.json").exists()
                else:
                    target = fixture.root / "replaced.dat"
                    target.write_bytes(b"ordinary file before open")
                    real_open = os.open
                    def replaced(path, flags, *args, **kwargs):
                        target.unlink()
                        os.mkfifo(target)
                        fd = real_open(path, flags, *args, **kwargs)
                        # Restore the pathname so only descriptor validation detects the FIFO.
                        target.unlink()
                        target.write_bytes(b"ordinary file after open")
                        return fd
                    with patch.object(ev.os, "open", side_effect=replaced):
                        try:
                            ev.file_hash(target)
                        except ev.EvaluationError as exc:
                            assert "not a regular file" in str(exc), exc
                        else:
                            raise AssertionError("Replaced FIFO was accepted")
            finally:
                fixture.tearDown()
        """)
        for scenario in ("generated", "replaced"):
            with self.subTest(scenario=scenario):
                try:
                    result = subprocess.run(
                        [sys.executable, "-B", "-c", worker, scenario],
                        cwd=Path(__file__).resolve().parent,
                        capture_output=True, text=True, timeout=10, check=False)
                except subprocess.TimeoutExpired:
                    self.fail(f"{scenario}: FIFO hashing exceeded the 10-second outer deadline")
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def fake_cli(self, command, **kwargs):
        if command[-1] == "--version":
            return subprocess.CompletedProcess(command, 0, stdout="codex synthetic-fixture")
        if self.failure == "timeout":
            raise subprocess.TimeoutExpired(command, 1)
        kwargs["stdout"].write('{"synthetic_fixture":true}\n')
        kwargs["stderr"].write("")
        if self.failure == "exit":
            return subprocess.CompletedProcess(command, 7)
        response_path = Path(command[command.index("--output-last-message") + 1])
        workspace = Path(command[command.index("--cd") + 1])
        case = ev.read_json(workspace.parent / "case.json")
        artifacts = []
        if case["kind"] == "artifact" and not self.no_artifact:
            (workspace / "view.html").write_text("<p>Synthetic harness fixture</p>")
            artifacts = ["view.html"]
        if self.declared_artifacts is not None:
            (workspace / "evidence").mkdir()
            (workspace / "evidence/checks.json").write_text("{}")
            artifacts = self.declared_artifacts
        ev.write_json(response_path, {
            "skill_sha256": "wrong" if self.bad_sha else self.manifest["identity"]["skill_sha256"],
            "summary": "Synthetic fixture; no model execution or skill-performance claim.",
            "artifacts": artifacts, "checks": []})
        self.assertEqual(command[-1], "-")
        self.assertIn("SKILL ENTRYPOINT:", kwargs["input"])
        self.assertIn("workspace-write", command)
        self.assertNotIn("--dangerously-bypass-approvals-and-sandbox", command)
        return subprocess.CompletedProcess(command, 0)

    def run_fixture(self, ids=None):
        with patch.object(ev.subprocess, "run", side_effect=self.fake_cli):
            return ev.run_cases(self.results, "synthetic-codex", 30, ids)

    def reviewed(self, cid=1):
        case_root = self.results / f"case-{cid:02d}"
        review = ev.read_json(case_root / "review.template.json")
        review["reviewer"] = {"name": "Harness fixture", "kind": "human",
                              "method": "Synthetic data to test scoring logic only"}
        for criterion in review["criteria"]:
            criterion["outcome"] = "pass"
            criterion["evidence"] = [{"path": "response.json", "observation": "Fixture output exists"}]
        if review["visual"]:
            (case_root / "evidence" / "fixture.png").write_bytes(PNG)
            for dim in review["visual"].values():
                dim["score"] = 4
                dim["evidence"] = [{"path": "evidence/fixture.png",
                                   "observation": "Synthetic one-pixel fixture; not a real visual review"}]
        path = case_root / "review.json"
        ev.write_json(path, review)
        return review, path

    def test_snapshot_matches_source(self):
        self.assertEqual(ev.tree_hashes(self.skill), ev.tree_hashes(self.results / "snapshot"))

    def test_no_implicit_cache_reuse(self):
        with self.assertRaisesRegex(ev.EvaluationError, "already exist"):
            ev.prepare(self.skill, self.results, self.suite_path, "fixture-model", "high", None, [])

    def test_output_cannot_be_inside_skill(self):
        with self.assertRaisesRegex(ev.EvaluationError, "separate trees"):
            ev.prepare(self.skill, self.skill / "results", self.suite_path, "fixture-model", "high", None, [])

    def test_unknown_ids_are_rejected(self):
        with self.assertRaisesRegex(ev.EvaluationError, "Unknown"):
            ev.select(self.suite["evals"], [1, 99])

    def test_duplicate_assertions_are_rejected(self):
        suite = copy.deepcopy(self.suite)
        suite["evals"][0]["assertions"] *= 2
        with self.assertRaises(ev.EvaluationError):
            ev.validate_suite(suite)

    def test_missing_visual_dimensions_fails_before_preparing_a_run(self):
        suite = copy.deepcopy(self.suite)
        del suite['evals'][0]['visual_dimensions']
        ev.write_json(self.suite_path, suite)
        results = self.root / 'missing-dimensions'
        with self.assertRaisesRegex(ev.EvaluationError, 'visual dimensions'):
            ev.prepare(self.skill, results, self.suite_path,
                       'fixture-model', 'high', None, [])
        self.assertFalse(results.exists())

    def test_changed_snapshot_is_rejected(self):
        (self.results / "snapshot" / "SKILL.md").write_text("changed")
        with self.assertRaisesRegex(ev.EvaluationError, "snapshot changed"):
            ev.load_manifest(self.results)

    def test_changed_prompt_is_rejected(self):
        (self.results / "case-01" / "prompt.txt").write_text("changed")
        with self.assertRaisesRegex(ev.EvaluationError, "inputs changed"):
            ev.load_manifest(self.results)

    def test_changed_context_prevents_execution(self):
        self.context.write_text("changed context")
        with patch.object(ev.subprocess, "run") as runner:
            with self.assertRaisesRegex(ev.EvaluationError, "context changed"):
                ev.run_cases(self.results, "synthetic-codex", 30)
            runner.assert_not_called()

    def test_unrun_cases_do_not_pass(self):
        report = ev.report(self.results)
        self.assertFalse(report["all_selected_pass"])
        self.assertEqual(report["counts"], {"not_run": 2})

    def test_completed_response_is_ungraded(self):
        runs = self.run_fixture()
        self.assertTrue(all(r["status"] == "awaiting_review" for r in runs))
        self.assertEqual(ev.report(self.results)["counts"], {"ungraded": 2})

    def test_completed_cases_are_not_reexecuted(self):
        self.run_fixture([1])
        with self.assertRaisesRegex(ev.EvaluationError, "already attempted"):
            self.run_fixture([1])

    def test_failed_process_never_counts_as_pass(self):
        self.failure = "exit"
        self.assertEqual(self.run_fixture([1])[0]["status"], "execution_failed")
        self.assertFalse(ev.report(self.results)["all_selected_pass"])

    def test_timeout_is_recorded(self):
        self.failure = "timeout"
        result = self.run_fixture([1])[0]
        self.assertEqual(result["status"], "execution_failed")
        self.assertIn("timed out", result["error"])

    def test_wrong_skill_attestation_is_rejected(self):
        self.bad_sha = True
        self.assertEqual(self.run_fixture([1])[0]["status"], "execution_failed")

    def test_artifact_case_requires_deliverable(self):
        self.no_artifact = True
        result = self.run_fixture([2])[0]
        self.assertEqual(result["status"], "execution_failed")
        self.assertIn("no declared", result["error"])

    def test_complete_review_scores(self):
        self.run_fixture()
        for cid in (1, 2):
            _, path = self.reviewed(cid)
            score = ev.score_case(self.results, cid, path)
            self.assertEqual(score["verdict"], "pass")
            ev.write_json(path.parent / "score.json", score)
        self.assertTrue(ev.report(self.results)["all_selected_pass"])

    def test_individual_nested_artifact_files_are_accepted(self):
        self.declared_artifacts = ["view.html", "evidence/checks.json"]
        self.assertEqual(self.run_fixture([2])[0]["status"], "awaiting_review")

    def test_directory_artifacts_fail_with_accurate_error(self):
        for name in ("evidence", "evidence/", "."):
            with self.subTest(name=name):
                workspace = self.results / "case-02/workspace"
                (workspace / "evidence").mkdir(exist_ok=True)
                response = {"skill_sha256": "fixture", "summary": "Fixture",
                            "artifacts": [name], "checks": []}
                with self.assertRaisesRegex(ev.EvaluationError, "is a directory; list individual files"):
                    ev.validate_response(response, workspace, "fixture")

    def test_directory_response_stays_unscorable(self):
        self.declared_artifacts = ["view.html", "evidence/"]
        result = self.run_fixture([2])[0]
        self.assertEqual(result["status"], "execution_failed")
        self.assertIn("is a directory", result["error"])
        self.assertFalse((self.results / "case-02/review.template.json").exists())
        self.assertFalse(ev.report(self.results)["all_selected_pass"])

    def test_missing_artifact_retains_missing_error(self):
        self.declared_artifacts = ["evidence/missing.json"]
        result = self.run_fixture([2])[0]
        self.assertEqual(result["status"], "execution_failed")
        self.assertEqual(result["error"], "Declared artifact is missing: evidence/missing.json")

    def test_artifact_cannot_escape_workspace(self):
        (self.results / "case-02/outside.txt").write_text("Outside workspace")
        self.declared_artifacts = ["../outside.txt"]
        result = self.run_fixture([2])[0]
        self.assertEqual(result["status"], "execution_failed")
        self.assertIn("escapes evaluation scope", result["error"])

    def test_missing_judgment_is_incomplete(self):
        self.run_fixture([1])
        review, path = self.reviewed()
        review["criteria"][0]["outcome"] = "not_tested"
        ev.write_json(path, review)
        score = ev.score_case(self.results, 1, path)
        self.assertEqual(score["verdict"], "incomplete")
        self.assertEqual(score["assertion_pass_percent"], 0)

    def test_failed_assertion_fails_case(self):
        self.run_fixture([1])
        review, path = self.reviewed()
        review["criteria"][0]["outcome"] = "fail"
        ev.write_json(path, review)
        self.assertEqual(ev.score_case(self.results, 1, path)["verdict"], "fail")

    def test_missing_evidence_is_rejected(self):
        self.run_fixture([1])
        review, path = self.reviewed()
        review["criteria"][0]["evidence"] = []
        ev.write_json(path, review)
        with self.assertRaisesRegex(ev.EvaluationError, "requires evidence"):
            ev.score_case(self.results, 1, path)

    def test_visual_score_cannot_use_only_response(self):
        self.run_fixture([2])
        review, path = self.reviewed(2)
        review["visual"]["layout"]["evidence"] = review["criteria"][0]["evidence"]
        ev.write_json(path, review)
        with self.assertRaisesRegex(ev.EvaluationError, "screenshot"):
            ev.score_case(self.results, 2, path)

    def test_weak_visual_dimension_fails(self):
        self.run_fixture([2])
        review, path = self.reviewed(2)
        review["visual"]["layout"]["score"] = 3
        ev.write_json(path, review)
        self.assertEqual(ev.score_case(self.results, 2, path)["verdict"], "fail")

    def test_invalid_numeric_score_is_rejected(self):
        self.run_fixture([2])
        review, path = self.reviewed(2)
        for value in (0, 6, True, "4"):
            review["visual"]["layout"]["score"] = value
            ev.write_json(path, review)
            with self.assertRaises(ev.EvaluationError):
                ev.score_case(self.results, 2, path)

    def test_critical_finding_fails(self):
        self.run_fixture([1])
        review, path = self.reviewed()
        review["critical_findings"] = [{"path": "response.json", "observation": "Synthetic critical finding"}]
        ev.write_json(path, review)
        self.assertEqual(ev.score_case(self.results, 1, path)["verdict"], "fail")

    def test_edited_output_invalidates_grade(self):
        self.run_fixture([1])
        _, path = self.reviewed()
        (path.parent / "response.json").write_text("{}")
        with self.assertRaisesRegex(ev.EvaluationError, "Outputs changed"):
            ev.score_case(self.results, 1, path)

    def test_wrong_output_binding_is_rejected(self):
        self.run_fixture([1])
        review, path = self.reviewed()
        review["output_sha256"] = "another run"
        ev.write_json(path, review)
        with self.assertRaisesRegex(ev.EvaluationError, "different inputs or outputs"):
            ev.score_case(self.results, 1, path)

    def test_all_assertions_must_be_present(self):
        self.run_fixture([1])
        review, path = self.reviewed()
        review["criteria"] = []
        ev.write_json(path, review)
        with self.assertRaisesRegex(ev.EvaluationError, "each assertion"):
            ev.score_case(self.results, 1, path)

    def test_evidence_path_cannot_escape_case(self):
        for relative in ("../outside.txt", str(self.root / "outside.txt")):
            with self.assertRaises(ev.EvaluationError):
                ev.confined(self.results / "case-01", relative)

    def test_changed_review_invalidates_saved_score(self):
        self.run_fixture([1])
        review, path = self.reviewed()
        ev.write_json(path.parent / "score.json", ev.score_case(self.results, 1, path))
        review["reviewer"]["method"] = "changed method"
        ev.write_json(path, review)
        with self.assertRaisesRegex(ev.EvaluationError, "score/evidence changed"):
            ev.report(self.results)

    def test_changed_screenshot_invalidates_saved_score(self):
        self.run_fixture([2])
        _, path = self.reviewed(2)
        ev.write_json(path.parent / "score.json", ev.score_case(self.results, 2, path))
        (path.parent / "evidence" / "fixture.png").write_bytes(PNG + b"changed")
        with self.assertRaisesRegex(ev.EvaluationError, "score/evidence changed"):
            ev.report(self.results)


    def test_entrypoint_and_snapshot_fingerprints_are_distinct(self):
        identity = self.manifest["identity"]
        self.assertEqual(identity["entrypoint_file_sha256"], ev.file_hash(self.skill / "SKILL.md"))
        self.assertEqual(identity["skill_sha256"], ev.digest(ev.tree_hashes(self.skill)))
        self.assertNotEqual(identity["skill_sha256"], identity["entrypoint_file_sha256"])

    def test_wrong_entrypoint_identity_rejected(self):
        self.manifest["identity"]["entrypoint_file_sha256"] = "wrong"
        self.manifest["run_key"] = ev.digest(self.manifest["identity"])
        ev.write_json(self.results / "manifest.json", self.manifest)
        with self.assertRaisesRegex(ev.EvaluationError, "Entrypoint"):
            ev.load_manifest(self.results)

    def test_entrypoint_hash_is_not_valid_response_attestation(self):
        with self.assertRaisesRegex(ev.EvaluationError, "different skill"):
            ev.validate_response({"skill_sha256": self.manifest["identity"]["entrypoint_file_sha256"],
                                  "summary": "Fixture", "artifacts": [], "checks": []},
                                 self.results / "case-01/workspace", self.manifest["identity"]["skill_sha256"])

    def test_prepared_timeout_is_enforced_before_launch(self):
        target = self.root / "timed"
        ev.prepare(self.skill, target, self.suite_path, "fixture-model", "high", [1], [],
                   timeout_seconds=1200, preview_port=49401)
        with patch.object(ev.subprocess, "run") as runner:
            with self.assertRaisesRegex(ev.EvaluationError, "ceiling"):
                ev.run_cases(target, "synthetic-codex", 600)
            runner.assert_not_called()

    def test_invalid_runtime_options_rejected(self):
        for kwargs in ({"timeout_seconds": 0}, {"timeout_seconds": True}, {"preview_port": 80}, {"preview_port": 65536}):
            with self.assertRaises(ev.EvaluationError):
                ev.prepare(self.skill, self.root / "invalid", self.suite_path, "fixture-model", "high", [1], [], **kwargs)

    def test_rerun_contract_allows_only_scoped_primary_revision(self):
        script_root = Path(__file__).resolve().parent
        frozen = ev.read_json(script_root / "fixtures/evaluation-contracts.json")
        shipped = ev.read_json(script_root.parent / "evals.json")
        self.assertEqual([c["id"] for c in shipped["evals"]], list(range(1, 22)))
        self.assertEqual([c["id"] for c in frozen["cases"]], [1, 5, 10])
        self.assertEqual(shipped.get("rubric_revision"), "scoped-primary-2026-11-05")
        self.assertIn("case-01-a03", shipped["summary"])
        self.assertIn(shipped["rubric_revision"], shipped["summary"])
        for case in frozen["cases"]:
            revised = next(c for c in shipped["evals"] if c["id"] == case["id"])
            expected = copy.deepcopy(case)
            if case["id"] == 1:
                assertion = next(a for a in expected["assertions"] if a["id"] == "case-01-a03")
                self.assertEqual(assertion["criterion"],
                    "Exactly one primary button on the page (the header's 'New key'); "
                    "a create dialog's own Create button is the only other primary allowed, "
                    "and only inside that dialog")
                assertion["criterion"] = (
                    "Exactly one page-level primary button (the header's 'New key'); "
                    "the active creation task may have its own appropriately scoped primary "
                    "in a justified modal, nonmodal panel, or focused task. Do not add "
                    "competing page-level primaries or a primary to every repeated section."
                )
            for key in ("assertions", "expected_output", "visual_dimensions"):
                self.assertEqual(expected[key], revised[key])

    def test_matching_prepared_timeout_reaches_cli(self):
        target = self.root / "matching-timeout"
        ev.prepare(self.skill, target, self.suite_path, "fixture-model", "high", [1], [],
                   timeout_seconds=1200, preview_port=49401)
        with patch.object(ev.subprocess, "run", side_effect=self.fake_cli) as runner:
            executions = ev.run_cases(target, "synthetic-codex", 1200)
        self.assertEqual(executions[0]["status"], "awaiting_review")
        self.assertEqual(executions[0]["timeout_seconds"], 1200)
        self.assertEqual(runner.call_args.kwargs["timeout"], 1200)



class SiblingSnapshotTests(unittest.TestCase):
    def setUp(self):
        TEST_ROOT.mkdir(parents=True, exist_ok=True)
        self.temp = tempfile.TemporaryDirectory(prefix="siblings-", dir=TEST_ROOT)
        self.root = Path(self.temp.name).resolve()
        self.skills = self.root / "skills"
        self.design = self.skills / "design-ui"
        self.review = self.skills / "review-product-experience"
        self.design.mkdir(parents=True)
        self.review.mkdir()
        (self.design / "SKILL.md").write_text("Read [review](../review-product-experience/SKILL.md).\n")
        (self.design / "reference.md").write_text("Design reference.\n")
        (self.review / "SKILL.md").write_text("Read [design](../design-ui/reference.md).\n")
        self.suite = self.design / "evals.json"
        ev.write_json(self.suite, {"schema_version": 2, "evals": [
            {"id": 1, "kind": "guidance", "prompt": "Review a product.", "visual_dimensions": [],
             "assertions": [{"id": "a1", "criterion": "Resolved review workflow"}]}]})

    def tearDown(self):
        self.assertTrue(self.root.is_relative_to(TEST_ROOT))
        self.temp.cleanup()

    def prepare(self, name):
        return ev.prepare(self.design, self.root / name, self.suite,
                          "fixture-model", "high", [1], [])

    def test_review_workflow_links_resolve_in_packet(self):
        manifest = self.prepare("packet")
        snapshot = self.root / "packet/snapshot"
        self.assertEqual((snapshot / "design-ui/SKILL.md").read_bytes(),
                         (self.design / "SKILL.md").read_bytes())
        self.assertEqual((snapshot / "design-ui/../review-product-experience/SKILL.md").read_bytes(),
                         (self.review / "SKILL.md").read_bytes())
        self.assertTrue((snapshot / "review-product-experience/../design-ui/reference.md").is_file())
        self.assertIn(str(snapshot / "design-ui"), (self.root / "packet/case-01/prompt.txt").read_text())
        self.assertEqual(ev.load_manifest(self.root / "packet"), manifest)
        review_packet = self.root / "review-packet"
        review_manifest = ev.prepare(self.review, review_packet, self.suite,
                                     "fixture-model", "high", [1], [])
        self.assertEqual(review_manifest["identity"]["entrypoint_relative_path"],
                         "review-product-experience/SKILL.md")
        self.assertEqual(review_manifest["identity"]["skill_sha256"], manifest["identity"]["skill_sha256"])
        self.assertEqual(ev.load_manifest(review_packet), review_manifest)

    def test_missing_dependency_or_local_reference_fails_clearly(self):
        review_entry = self.review / "SKILL.md"
        saved = review_entry.read_bytes()
        review_entry.unlink()
        with self.assertRaisesRegex(ev.EvaluationError, "Missing skill dependency.*review-product-experience"):
            self.prepare("missing-sibling")
        self.assertFalse((self.root / "missing-sibling").exists())
        review_entry.write_bytes(saved)
        for name, target in (("missing-file", "missing.md"), ("outside-snapshot", "../../outside.md")):
            with self.subTest(target=target):
                (self.root / "outside.md").write_text("Outside the delivered snapshot.\n")
                review_entry.write_text(f"Read [reference]({target}).\n")
                with self.assertRaisesRegex(ev.EvaluationError, "local reference"):
                    self.prepare(name)
                self.assertFalse((self.root / name).exists())

    def test_specialist_entrypoints_require_the_review_companion(self):
        (self.review / "SKILL.md").unlink()
        for name in ("typography-and-color", "seat-planner-ui-ux"):
            with self.subTest(entrypoint=name):
                skill = self.skills / name
                skill.mkdir()
                (skill / "SKILL.md").write_text("Use the companion workflows.\n")
                packet = self.root / ("packet-" + name)
                with self.assertRaisesRegex(ev.EvaluationError, "Missing skill dependency: review-product-experience"):
                    ev.prepare(skill, packet, self.suite, "fixture-model", "high", [1], [])
                self.assertFalse(packet.exists())

    def test_valid_markdown_destinations_remain_supported(self):
        reference = self.review / "reference (one).md"
        reference.write_text("Review reference.\n")
        (self.review / "SKILL.md").write_text(
            '[title](<reference (one).md> "Reference title")\n'
            '[angle](<../design-ui/reference.md>)\n'
            '[bare](../design-ui/reference.md "Design reference")\n'
            '[balanced](reference%20(one).md)\n'
            '[reference][review]\n[review]: <reference (one).md> "Title"\n')
        manifest = self.prepare("markdown-destinations")
        self.assertEqual(ev.load_manifest(self.root / "markdown-destinations"), manifest)

    def test_reference_style_missing_dependencies_are_rejected(self):
        for name, content in (("missing-reference-file", "[reference][ref]\n\n[ref]: missing.md\n"),
                              ("missing-reference-definition", "[reference][missing]\n")):
            with self.subTest(name=name):
                (self.review / "SKILL.md").write_text(content)
                with self.assertRaisesRegex(ev.EvaluationError, "local reference"):
                    self.prepare(name)
                self.assertFalse((self.root / name).exists())

    def test_markdown_code_does_not_create_reference_dependencies(self):
        (self.review / "SKILL.md").write_text(
            'Inline `matrix[0][1]` and ``[literal](missing.md)``.\n'
            '```python\nvalue = matrix[0][1]\n[literal](missing.md)\n```\n'
            '~~~~text\n[literal][missing]\n~~~~~\n')
        manifest = self.prepare("literal-code")
        self.assertEqual(ev.load_manifest(self.root / "literal-code"), manifest)

    def test_escaped_markdown_titles_do_not_backtrack(self):
        for opener, closer, escaped in (('"', '"', '\\!'), ("'", "'", '\\&'), ('(', ')', '\\(')):
            with self.subTest(opener=opener):
                prefix = '[reference](reference.md ' + opener + escaped * 4096
                self.assertEqual(ev.markdown_destinations(prefix), [])
                self.assertEqual(ev.markdown_destinations(prefix + closer + ')'), ['reference.md'])

    def test_escaped_link_openings_are_literals_in_packets(self):
        for count in (1, 3):
            for form in ('[example](missing.md)', '[example][missing]', '[example][]'):
                with self.subTest(backslashes=count, form=form):
                    (self.review / "SKILL.md").write_text('\\' * count + form + '\n')
                    packet = f"escaped-{count}-{len(form)}"
                    manifest = self.prepare(packet)
                    self.assertEqual(ev.load_manifest(self.root / packet), manifest)

    def test_even_backslashes_preserve_real_link_dependencies(self):
        for count in (0, 2, 4):
            for index, form in enumerate(('[example](missing.md)', '[example][missing]', '[example][]')):
                with self.subTest(backslashes=count, form=form):
                    (self.review / "SKILL.md").write_text('\\' * count + form + '\n')
                    packet = f"real-missing-{count}-{index}"
                    with self.assertRaisesRegex(ev.EvaluationError, "local reference"):
                        self.prepare(packet)
                    self.assertFalse((self.root / packet).exists())
            (self.review / "reference.md").write_text("Review reference.\n")
            (self.review / "SKILL.md").write_text(
                '\\' * count + '[example](reference.md)\n' +
                '\\' * count + '[example][ref][literal]\n' +
                '\\' * count + '[example][]\n' +
                '[ref]: reference.md\n[example]: reference.md\n')
            packet = f"real-present-{count}"
            manifest = self.prepare(packet)
            self.assertEqual(ev.load_manifest(self.root / packet), manifest)

    def test_nested_and_escaped_label_brackets_keep_real_links(self):
        for text in ('[outer [inner] label](missing.md)',
                     r'[outer \[literal\] label](missing.md)'):
            with self.subTest(text=text):
                self.assertEqual(ev.markdown_destinations(text), ['missing.md'])

    def test_literal_opening_does_not_hide_a_later_real_reference(self):
        for count in (1, 3):
            for index, form in enumerate(('[real][missing]', '[real][]')):
                with self.subTest(backslashes=count, form=form):
                    prefix = '\\' * count + '[literal '
                    (self.review / "SKILL.md").write_text(prefix + form + '\n')
                    packet = f"later-real-missing-{count}-{index}"
                    with self.assertRaisesRegex(ev.EvaluationError, "local reference"):
                        self.prepare(packet)
                    self.assertFalse((self.root / packet).exists())
                    (self.review / "reference.md").write_text("Review reference.\n")
                    (self.review / "SKILL.md").write_text(
                        prefix + form + '\n[missing]: reference.md\n[real]: reference.md\n')
                    packet = f"later-real-present-{count}-{index}"
                    manifest = self.prepare(packet)
                    self.assertEqual(ev.load_manifest(self.root / packet), manifest)

    def test_nested_parenthesis_reference_is_validated(self):
        (self.review / "SKILL.md").write_text('[reference](reference(one(two)).md)\n')
        with self.assertRaisesRegex(ev.EvaluationError, "local reference"):
            self.prepare("missing-nested-reference")
        self.assertFalse((self.root / "missing-nested-reference").exists())
        (self.review / "reference(one(two)).md").write_text("Nested reference.\n")
        manifest = self.prepare("valid-nested-reference")
        self.assertEqual(ev.load_manifest(self.root / "valid-nested-reference"), manifest)

    def test_each_skill_changes_fingerprint_and_invalidates_tampered_packet(self):
        manifest = self.prepare("original")
        self.assertIn("design-ui/reference.md", manifest["skill_files"])
        self.assertIn("review-product-experience/SKILL.md", manifest["skill_files"])
        for skill in (self.design, self.review):
            with self.subTest(skill=skill.name):
                entry = skill / "SKILL.md"
                original = entry.read_bytes()
                entry.write_bytes(original + b"Changed source.\n")
                revised = self.prepare("changed-" + skill.name)
                self.assertNotEqual(manifest["identity"]["skill_sha256"], revised["identity"]["skill_sha256"])
                entry.write_bytes(original)
                copied = self.root / "original/snapshot" / skill.name / "SKILL.md"
                copied.write_bytes(original + b"Changed snapshot.\n")
                with self.assertRaisesRegex(ev.EvaluationError, "snapshot changed"):
                    ev.load_manifest(self.root / "original")
                copied.write_bytes(original)
        self.assertEqual(ev.load_manifest(self.root / "original"), manifest)


class PackagedEntrypointTests(unittest.TestCase):
    def assert_packet(self, name, references):
        script = Path(ev.__file__).resolve()
        skills = script.parents[2]
        # The packet must live outside the shipped skills, even when tests run from design-ui.
        packet_parent = os.environ.get("IBM_EVAL_TEST_TMP")
        if packet_parent:
            Path(packet_parent).mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(prefix="entry-", dir=packet_parent) as tmp:
            packet = Path(tmp) / "packet"
            prepared = subprocess.run(
                [sys.executable, "-B", "-X", "utf8", str(script), "prepare",
                 "--skill-root", str(skills / name), "--suite", str(skills / "design-ui/evals-intake.json"),
                 "--ids", "24", "--results-root", str(packet), "--model", "fixture-model", "--reasoning", "high"],
                cwd=tmp, capture_output=True, text=True, encoding="utf-8",
            )
            self.assertEqual(prepared.returncode, 0, prepared.stderr)
            manifest = ev.load_manifest(packet)
            snapshot = packet / "snapshot"
            for path in ("design-ui/SKILL.md", "review-product-experience/SKILL.md", *references):
                self.assertIn(path, manifest["skill_files"], f"Missing from {name} packet: {path}")
                self.assertEqual((snapshot / path).read_bytes(), (skills / path).read_bytes())
            self.assertEqual({p.name for p in snapshot.iterdir()}, {name, "design-ui", "review-product-experience"})
            entrypoint = f"{name}/SKILL.md"
            self.assertEqual(manifest["identity"]["entrypoint_relative_path"], entrypoint)
            self.assertEqual((snapshot / entrypoint).read_bytes(), (skills / entrypoint).read_bytes())
            prompt = (packet / "case-24/prompt.txt").read_text(encoding="utf-8")
            self.assertIn(str(snapshot / name), prompt)
            self.assertIn((skills / entrypoint).read_text(encoding="utf-8-sig"), prompt)

    def test_typography_and_color_references(self):
        self.assert_packet("typography-and-color", [
            f"design-ui/references/{ref}.md"
            for ref in ("typography", "typeface", "tokens", "themes", "color-and-brand")
        ])

    def test_seat_planner_contract_and_companion_references(self):
        self.assert_packet("seat-planner-ui-ux", [
            "seat-planner-ui-ux/references/seat-planner-contract.md",
            "design-ui/references/spatial-workspaces.md",
            "design-ui/references/senior-workflow.md",
            "design-ui/references/taste.md",
        ])

    def test_design_and_review_keep_the_paired_layout(self):
        for name in ("design-ui", "review-product-experience"):
            with self.subTest(entrypoint=name):
                self.assert_packet(name, ["design-ui/references/taste.md"])


if __name__ == "__main__":
    unittest.main()
