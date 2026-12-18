import os
import pathlib
import stat
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

from _setup import SCRIPTS  # noqa: F401
from uus_projekt_lib import harness, permissions

REAL = harness.harness_root()
SECRET_LINE = "API_TOKEN=do-not-print-this-value-123"


def kinds(actions):
    return {a.path: a.kind for a in actions}


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.folder = os.path.join(self.tmp.name, "project")
        self.target = os.path.join(self.folder, "repo")
        os.makedirs(self.target)
        self.ctx = harness.Context("demo", os.path.join(self.folder, ".minu_teadmised"), self.folder)

    def path(self, *parts):
        return os.path.join(self.target, *parts)

    def write(self, rel, text, base=None):
        path = os.path.join(base or self.target, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(text)
        return path

    def read(self, rel, base=None):
        with open(os.path.join(base or self.target, rel), encoding="utf-8") as handle:
            return handle.read()

    def run_harness(self, source=REAL, apply=True, ctx=None):
        return harness.run(source, self.target, ctx or self.ctx, apply=apply)


class FreshTargetTest(Base):
    def test_everything_in_the_manifest_exists_in_the_source(self):
        found = set(harness.source_files(REAL))
        self.assertFalse(set(harness.FILES) - found)
        self.assertIn("docs/harness/16-uus-projekt.md", found)

    def test_launcher_and_project_specific_test_setup_are_not_copied(self):
        copied = set(harness.source_files(REAL))
        self.assertFalse([p for p in copied if "uus_projekt" in p or p in ("scripts/run-python-tests.sh", ".coveragerc")])

    def test_apply_creates_the_files_the_agent_needs(self):
        actions = self.run_harness()
        self.assertEqual({a.kind for a in actions}, {"uus"})
        for rel in ("AGENTS.md", "CLAUDE.md", "Makefile", "docs/harness/04-turvalisus.md", ".github/workflows/ci.yml", ".gitignore",
                    "wip/_mall.md"):
            self.assertTrue(os.path.isfile(self.path(rel)), rel)
        self.assertFalse(os.path.exists(self.path("AGENTS.harness.md")))
        self.assertTrue(os.stat(self.path("scripts/test-ci.sh")).st_mode & stat.S_IXUSR)
        self.assertFalse(os.stat(self.path("Makefile")).st_mode & stat.S_IXUSR)

    def test_a_new_agents_file_carries_the_access_block(self):
        self.run_harness()
        text = self.read("AGENTS.md")
        self.assertIn(harness.BEGIN, text)
        self.assertIn("`../.minu_teadmised`", text)
        self.assertIn("~/.minu_teadmised/demo/tokenid", text)
        self.assertNotIn("AGENTS.harness.md", text)

    def test_the_copied_harness_passes_its_own_documentation_check(self):
        self.run_harness()
        result = subprocess.run([sys.executable, "scripts/check-docs.py"], cwd=self.target, capture_output=True, text=True, check=False)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_dry_run_changes_nothing(self):
        before = sorted(os.listdir(self.target))
        actions = self.run_harness(apply=False)
        self.assertTrue(actions)
        self.assertEqual(sorted(os.listdir(self.target)), before)

    def test_a_second_run_changes_nothing(self):
        self.run_harness()
        snapshot = {rel: self.read(rel) for rel in ("AGENTS.md", ".gitignore", "Makefile")}
        again = self.run_harness()
        self.assertEqual({a.kind for a in again}, {"sama"}, [a for a in again if a.kind != "sama"])
        self.assertEqual(snapshot, {rel: self.read(rel) for rel in snapshot})

    def test_apply_refuses_a_missing_working_tree(self):
        actions = harness.run(REAL, os.path.join(self.folder, "missing"), self.ctx, apply=True)
        self.assertEqual([a.kind for a in actions], ["viga"])
        self.assertFalse(os.path.exists(os.path.join(self.folder, "missing")))

    def test_a_symlinked_working_tree_is_refused(self):
        link = os.path.join(self.tmp.name, "link")
        os.symlink(self.target, link)
        self.assertEqual(kinds(harness.run(REAL, link, self.ctx, apply=True)), {".": "viga"})


class DryRunTest(Base):
    def test_a_dry_run_over_conflicting_files_writes_nothing_and_matches_the_real_run(self):
        self.write("AGENTS.md", "# Mine\n")
        self.write("Makefile", "x\n")
        self.write(".gitignore", "a\n")
        self.write(".env.local", f"{SECRET_LINE}\n")

        def snapshot():
            return {os.path.relpath(os.path.join(d, f), self.target): pathlib.Path(d, f).read_bytes()
                    for d, _, files in os.walk(self.target) for f in files}

        before = snapshot()
        planned = self.run_harness(apply=False)
        self.assertEqual(snapshot(), before)
        self.assertEqual(planned, self.run_harness(apply=True))
        self.assertEqual({"plokk", "liida", "lõppu", "alles", "uus"} - {a.kind for a in planned}, set())

    def test_a_source_without_agents_md_adds_no_agents_actions(self):
        with tempfile.TemporaryDirectory() as source:
            open(os.path.join(source, "CLAUDE.md"), "w", encoding="utf-8").close()
            actions = harness.run(source, self.target, self.ctx, apply=True)
        self.assertEqual(kinds(actions), {"CLAUDE.md": "uus"})


class ExistingFilesTest(Base):
    def test_a_different_existing_file_is_kept_and_listed(self):
        self.write("Makefile", "my: target\n")
        self.write("CLAUDE.md", "mine\n")
        actions = self.run_harness()
        self.assertEqual(kinds(actions)["Makefile"], "alles")
        self.assertEqual(self.read("Makefile"), "my: target\n")
        self.assertEqual(self.read("CLAUDE.md"), "mine\n")
        custom = self.read("docs/harness/KOHANDUSED.md")
        self.assertIn("`Makefile`", custom)
        self.assertIn("`CLAUDE.md`", custom)
        self.assertIn("ei nõrgenda", custom)

    def test_an_identical_existing_file_is_not_an_exception(self):
        self.run_harness()
        self.assertFalse(os.path.exists(self.path("docs/harness/KOHANDUSED.md")))

    def test_an_existing_custom_file_is_never_touched(self):
        self.write("Makefile", "x\n")
        self.write("docs/harness/KOHANDUSED.md", "my own text\n")
        self.run_harness()
        self.assertEqual(self.read("docs/harness/KOHANDUSED.md"), "my own text\n")

    def test_a_directory_or_symlink_in_the_way_is_an_error_and_untouched(self):
        os.makedirs(self.path("Makefile"))
        outside = os.path.join(self.tmp.name, "outside.txt")
        with open(outside, "w", encoding="utf-8") as handle:
            handle.write("outside")
        os.symlink(outside, self.path("CLAUDE.md"))
        os.symlink(self.tmp.name, self.path("docs"))
        result = kinds(self.run_harness())
        self.assertEqual((result["Makefile"], result["CLAUDE.md"], result["docs/harness/04-turvalisus.md"]), ("viga", "viga", "viga"))
        with open(outside, encoding="utf-8") as handle:
            self.assertEqual(handle.read(), "outside")
        self.assertFalse(os.path.exists(os.path.join(self.tmp.name, "harness")))


class AgentsHybridTest(Base):
    ORIGINAL = "# Minu projekt\n\nMinu reeglid.\n"

    def test_an_existing_agents_file_gets_a_separate_entry_and_a_block_after_a_backup(self):
        self.write("AGENTS.md", self.ORIGINAL)
        result = kinds(self.run_harness())
        self.assertEqual((result["AGENTS.md"], result["AGENTS.harness.md"]), ("plokk", "uus"))
        text = self.read("AGENTS.md")
        self.assertTrue(text.startswith(self.ORIGINAL))
        self.assertIn("[AGENTS.harness.md](AGENTS.harness.md)", text)
        self.assertEqual(self.read("AGENTS.md.huxley-bak"), self.ORIGINAL)
        with open(os.path.join(REAL, "AGENTS.md"), encoding="utf-8") as handle:
            self.assertEqual(self.read("AGENTS.harness.md"), handle.read())

    def test_a_rerun_is_quiet_and_an_update_keeps_the_first_backup(self):
        self.write("AGENTS.md", self.ORIGINAL)
        self.run_harness()
        self.assertEqual({a.kind for a in self.run_harness() if a.path == "AGENTS.md"}, {"sama"})
        renamed = harness.Context("other", self.ctx.metadata_file, self.folder)
        actions = self.run_harness(ctx=renamed)
        self.assertEqual(kinds(actions)["AGENTS.md"], "plokk")
        self.assertIn("uuendan", [a for a in actions if a.path == "AGENTS.md"][0].note)
        text = self.read("AGENTS.md")
        self.assertEqual(text.count(harness.BEGIN), 1)
        self.assertIn("other/tokenid", text)
        self.assertNotIn("demo/tokenid", text)
        self.assertEqual(self.read("AGENTS.md.huxley-bak"), self.ORIGINAL)

    def test_text_around_the_block_survives_an_update(self):
        self.write("AGENTS.md", self.ORIGINAL)
        self.run_harness()
        with open(self.path("AGENTS.md"), "a", encoding="utf-8") as handle:
            handle.write("\n## Minu lisa\nSee jääb.\n")
        self.run_harness(ctx=harness.Context("other", self.ctx.metadata_file, self.folder))
        text = self.read("AGENTS.md")
        self.assertIn("## Minu lisa\nSee jääb.", text)
        self.assertTrue(text.startswith(self.ORIGINAL))

    def test_damaged_markers_stop_before_any_change(self):
        broken = f"{self.ORIGINAL}\n{harness.BEGIN}\nhalf a block\n"
        self.write("AGENTS.md", broken)
        result = [a for a in self.run_harness() if a.path == "AGENTS.md"]
        self.assertEqual([a.kind for a in result], ["viga"])
        self.assertEqual(self.read("AGENTS.md"), broken)
        self.assertFalse(os.path.exists(self.path("AGENTS.md.huxley-bak")))

    def test_a_file_that_is_not_utf8_is_an_error(self):
        with open(self.path("AGENTS.md"), "wb") as handle:
            handle.write(b"\xff\xfe\x00bad")
        self.assertEqual([a.kind for a in self.run_harness() if a.path == "AGENTS.md"], ["viga"])

    def test_agents_that_is_a_directory_or_symlink_is_an_error(self):
        os.makedirs(self.path("AGENTS.md"))
        self.assertEqual([a.kind for a in self.run_harness() if a.path == "AGENTS.md"], ["viga"])

    def test_agents_behind_a_symlinked_directory_is_an_error(self):
        # AGENTS.md is looked up inside a symlinked working tree path component
        other = os.path.join(self.tmp.name, "other")
        os.makedirs(other)
        os.symlink(other, self.path("AGENTS.md"))
        self.assertEqual([a.kind for a in self.run_harness() if a.path == "AGENTS.md"], ["viga"])

    def test_editing_the_first_line_of_our_own_copy_does_not_switch_to_the_hybrid(self):
        self.run_harness()
        text = self.read("AGENTS.md").replace("# AGENTS.md", "# Minu AGENTS", 1)
        self.write("AGENTS.md", text)
        actions = self.run_harness()
        self.assertEqual(kinds(actions)["AGENTS.md"], "sama")
        self.assertNotIn("AGENTS.harness.md", kinds(actions))
        self.assertEqual(self.read("AGENTS.md"), text)

    def test_the_hybrid_variant_stays_when_the_harness_text_changes(self):
        self.write("AGENTS.md", self.ORIGINAL)
        self.run_harness()
        with tempfile.TemporaryDirectory() as newer:
            for rel in harness.source_files(REAL):
                os.makedirs(os.path.dirname(os.path.join(newer, rel)), exist_ok=True)
            pathlib.Path(newer, "AGENTS.md").write_text("# Uus harness\n", encoding="utf-8")
            actions = harness.run(newer, self.target, self.ctx, apply=False)
        self.assertEqual(kinds(actions)["AGENTS.md"], "sama")

    def test_the_separate_entry_is_not_overwritten_when_it_differs(self):
        self.write("AGENTS.md", self.ORIGINAL)
        self.write("AGENTS.harness.md", "mine\n")
        self.assertEqual(kinds(self.run_harness())["AGENTS.harness.md"], "alles")
        self.assertEqual(self.read("AGENTS.harness.md"), "mine\n")

    def test_the_block_names_the_token_commands_with_the_project_folder(self):
        block = harness.agents_block(self.ctx, self.target, separate=False)
        self.assertIn("ligipaas run NIMI --kaust", block)
        self.assertIn("ligipaas kontrolli --kaust", block)
        self.assertIn("Ära loe seda faili", block)

    def test_the_block_points_at_the_folder_that_holds_the_metadata(self):
        inside = harness.Context("demo", os.path.join(self.target, ".minu_teadmised"), self.target)
        self.assertIn("run NIMI --kaust . -- KÄSK", harness.agents_block(inside, self.target, separate=False))
        above = harness.Context("demo", os.path.join(os.path.dirname(self.target), ".minu_teadmised"), os.path.dirname(self.target))
        self.assertIn("run NIMI --kaust .. -- KÄSK", harness.agents_block(above, self.target, separate=False))
        self.assertNotIn(os.path.dirname(self.target), harness.agents_block(above, self.target, separate=False))
        sibling = harness.Context("demo", os.path.join(os.path.dirname(self.target), "other", ".minu_teadmised"),
                                  os.path.join(os.path.dirname(self.target), "other"))
        self.assertIn("run NIMI --kaust ../other -- KÄSK", harness.agents_block(sibling, self.target, separate=False))

    def test_the_block_tells_the_agent_to_ask_for_the_harness_location(self):
        block = harness.agents_block(self.ctx, self.target, separate=False)
        self.assertIn("küsi selle asukohta kasutajalt, ära arva", block)
        lines = block.split("\n")
        self.assertTrue(any(line.startswith("- Token käsule:") and "ligipaas run NIMI" in line for line in lines))
        self.assertTrue(any("Kontroll:" in line and "ligipaas kontrolli" in line for line in lines))

    def test_upsert_block_cases(self):
        block = f"{harness.BEGIN}\nx\n{harness.END}\n"
        self.assertEqual(harness.upsert_block("", block), block)
        self.assertEqual(harness.upsert_block("a", block), f"a\n\n{block}")
        self.assertEqual(harness.upsert_block("a\n", block), f"a\n\n{block}")
        old = f"top\n{harness.BEGIN}\nold\n{harness.END}\nbottom\n"
        self.assertEqual(harness.upsert_block(old, block), f"top\n{block}bottom\n")
        self.assertEqual(harness.upsert_block(f"top\n{harness.BEGIN}\nold\n{harness.END}", block), f"top\n{block}")
        for bad in (f"{harness.END}\n{harness.BEGIN}\n", f"{harness.BEGIN}\n", f"{harness.BEGIN}{harness.END}{harness.BEGIN}{harness.END}"):
            with self.assertRaises(ValueError):
                harness.upsert_block(bad, block)


class GitignoreTest(Base):
    def test_missing_lines_are_appended_and_nothing_is_removed(self):
        self.write(".gitignore", "node_modules/\nwip/*")
        actions = self.run_harness()
        self.assertEqual(kinds(actions)[".gitignore"], "liida")
        text = self.read(".gitignore")
        self.assertTrue(text.startswith("node_modules/\nwip/*\n# Huxley harness\n"))
        self.assertEqual(text.count("wip/*"), 1)
        self.assertIn(".venv/", text)
        self.assertEqual(kinds(self.run_harness())[".gitignore"], "sama")

    def test_a_directory_in_place_of_gitignore_is_an_error(self):
        os.makedirs(self.path(".gitignore"))
        self.assertEqual(kinds(self.run_harness())[".gitignore"], "viga")

    def test_a_symlinked_gitignore_is_an_error_and_untouched(self):
        outside = os.path.join(self.tmp.name, "ig")
        with open(outside, "w", encoding="utf-8") as handle:
            handle.write("keep\n")
        os.symlink(outside, self.path(".gitignore"))
        self.assertEqual(kinds(self.run_harness())[".gitignore"], "viga")
        with open(outside, encoding="utf-8") as handle:
            self.assertEqual(handle.read(), "keep\n")

    def test_a_source_without_gitignore_adds_no_action(self):
        source = os.path.join(self.tmp.name, "src")
        os.makedirs(source)
        with open(os.path.join(source, "AGENTS.md"), "w", encoding="utf-8") as handle:
            handle.write("# A\n")
        self.assertNotIn(".gitignore", kinds(harness.run(source, self.target, self.ctx, apply=True)))


class EnvLocalTest(Base):
    ORIGINAL = f"# my local settings\n{SECRET_LINE}\nOTHER=1\n"

    def test_a_missing_env_local_is_never_created(self):
        self.run_harness()
        self.assertFalse(os.path.exists(self.path(".env.local")))
        self.assertFalse(os.path.exists(os.path.join(self.folder, ".env.local")))

    def test_an_existing_file_keeps_its_content_and_gets_a_block_at_the_end_once(self):
        self.write(".env.local", self.ORIGINAL)
        actions = self.run_harness()
        action = [a for a in actions if a.path == ".env.local" and a.kind != "hoiatus"][0]
        self.assertEqual(action.kind, "lõppu")
        text = self.read(".env.local")
        self.assertTrue(text.startswith(self.ORIGINAL))
        self.assertIn(f'HUXLEY_METADATA="{self.ctx.metadata_file}"', text)
        self.assertIn('HUXLEY_PROJECT="demo"', text)
        again = [a for a in self.run_harness() if a.path == ".env.local" and a.kind != "hoiatus"]
        self.assertEqual([a.kind for a in again], ["sama"])
        self.assertEqual(self.read(".env.local"), text)

    def test_a_look_alike_marker_is_not_taken_for_ours(self):
        self.write(".env.local", "# HUXLEY:BEGINNING my own\nX=1\n")
        actions = [a for a in self.run_harness() if a.path == ".env.local" and a.kind != "hoiatus"]
        self.assertEqual([a.kind for a in actions], ["lõppu"])
        self.assertTrue(self.read(".env.local").endswith(f"{harness.ENV_END}\n"))

    def test_a_kept_project_folder_env_local_is_not_listed_as_a_harness_exception(self):
        self.write(".env.local", "P=1\n", base=self.folder)
        ctx = harness.Context("demo", '/tmp/a"b/.minu_teadmised', self.folder)
        result = self.run_harness(ctx=ctx)
        self.assertEqual(kinds(result)["../.env.local"], "alles")
        self.assertFalse(os.path.exists(self.path("docs/harness/KOHANDUSED.md")))

    def test_a_file_without_a_final_newline_is_not_glued_to_the_block(self):
        self.write(".env.local", "A=1")
        self.run_harness()
        self.assertTrue(self.read(".env.local").startswith("A=1\n# HUXLEY:BEGIN\n"))

    def test_the_content_is_never_part_of_the_reported_actions(self):
        self.write(".env.local", self.ORIGINAL)
        text = repr(self.run_harness())
        self.assertNotIn("do-not-print-this-value", text)

    def test_the_file_mode_is_unchanged(self):
        path = self.write(".env.local", self.ORIGINAL)
        os.chmod(path, 0o640)
        self.run_harness()
        self.assertEqual(stat.S_IMODE(os.stat(path).st_mode), 0o640)

    def test_a_file_in_the_project_folder_is_handled_too(self):
        self.write(".env.local", "P=1\n", base=self.folder)
        actions = self.run_harness()
        self.assertIn("../.env.local", kinds(actions))
        self.assertIn("# HUXLEY:BEGIN", self.read(".env.local", base=self.folder))

    def test_a_symlink_or_directory_is_left_alone(self):
        outside = os.path.join(self.tmp.name, "real.env")
        with open(outside, "w", encoding="utf-8") as handle:
            handle.write("X=1\n")
        os.symlink(outside, self.path(".env.local"))
        os.makedirs(os.path.join(self.folder, ".env.local"))
        result = [a for a in self.run_harness() if ".env.local" in a.path]
        self.assertEqual({a.kind for a in result}, {"viga"})
        with open(outside, encoding="utf-8") as handle:
            self.assertEqual(handle.read(), "X=1\n")

    def test_a_path_with_shell_special_characters_is_not_written(self):
        self.write(".env.local", self.ORIGINAL)
        ctx = harness.Context("demo", '/tmp/a"b/.minu_teadmised', self.folder)
        result = [a for a in self.run_harness(ctx=ctx) if a.path == ".env.local"]
        self.assertEqual([a.kind for a in result], ["alles"])
        self.assertEqual(self.read(".env.local"), self.ORIGINAL)

    def test_kept_env_local_is_not_listed_as_a_harness_exception(self):
        self.write(".env.local", self.ORIGINAL)
        ctx = harness.Context("demo", '/tmp/a"b/.minu_teadmised', self.folder)
        self.run_harness(ctx=ctx)
        self.assertFalse(os.path.exists(self.path("docs/harness/KOHANDUSED.md")))

    def test_a_tracked_looking_env_local_outside_gitignore_gets_a_warning(self):
        self.write(".env.local", self.ORIGINAL)
        subprocess.run(["git", "init", "-q", self.target], check=True)
        warnings = [a for a in self.run_harness() if a.kind == "hoiatus"]
        self.assertEqual(len(warnings), 1)
        self.assertIn(".gitignore", warnings[0].note)

    def test_no_warning_when_it_is_ignored(self):
        self.write(".env.local", self.ORIGINAL)
        subprocess.run(["git", "init", "-q", self.target], check=True)
        self.write(".gitignore", ".env.local\n")
        self.assertFalse([a for a in self.run_harness() if a.kind == "hoiatus"])

    def test_a_git_failure_is_a_warning_not_a_crash(self):
        self.write(".env.local", self.ORIGINAL)
        with mock.patch.object(harness.permissions, "git_repo_state", side_effect=permissions.SecurityError("git katki")):
            warnings = [a for a in self.run_harness() if a.kind == "hoiatus"]
        self.assertIn("git katki", warnings[0].note)


class SourceFilesTest(unittest.TestCase):
    def test_only_existing_manifest_files_and_matching_suffixes_are_listed(self):
        with tempfile.TemporaryDirectory() as source:
            for rel in ("CLAUDE.md", "docs/harness/01.md", "docs/harness/notes.txt", "docs/harness/KOHANDUSED.md", "scripts/skriptid_lib/a.py",
                        "scripts/skriptid_lib/b.pyc", "Makefile"):
                os.makedirs(os.path.dirname(os.path.join(source, rel)), exist_ok=True)
                open(os.path.join(source, rel), "w", encoding="utf-8").close()
            os.makedirs(os.path.join(source, "docs/harness/dir.md"))
            self.assertEqual(harness.source_files(source), ["CLAUDE.md", "Makefile", "docs/harness/01.md", "scripts/skriptid_lib/a.py"])

    def test_harness_root_is_the_repository_root(self):
        self.assertTrue(os.path.isfile(os.path.join(harness.harness_root(), "AGENTS.md")))


class AtomicWriteTest(Base):
    def test_a_failed_replace_leaves_no_temp_file_and_the_original(self):
        path = self.write("AGENTS.md", "orig\n")
        with mock.patch.object(harness.os, "replace", side_effect=OSError("disk")):
            with self.assertRaises(OSError):
                harness._replace_text(path, "new\n")
        self.assertEqual(sorted(os.listdir(self.target)), ["AGENTS.md"])
        self.assertEqual(self.read("AGENTS.md"), "orig\n")


if __name__ == "__main__":
    unittest.main()
