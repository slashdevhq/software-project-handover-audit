"""python3 -m unittest discover tests

Each test builds a small made-up project in a new folder in your computer's
temporary files. Nothing is deleted afterwards, so you can look at them.
"""
import contextlib
import hashlib
import io
import os
import re
import stat
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
from demo import A, B, BOT, C, REPO, branch, build_sample, git, handover, large_file_in_the_past, save  # noqa: E402

TEMP = Path(tempfile.mkdtemp(prefix="handover-tests-")).resolve()


def new_folder(files=None, history=False):
    folder = Path(tempfile.mkdtemp(dir=TEMP))
    write(folder, files or {})
    if history:
        git(folder, "init", "-q", "-b", "main")
    return folder


def write(folder, files):
    for name, text in files.items():
        path = folder / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(text if isinstance(text, bytes) else text.encode())


def run(folder):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = handover.main([str(folder)])
    return code, out.getvalue(), err.getvalue()


def rows(folder, title):
    return [r for r in handover.audit(folder)[1] if r.title.startswith(title)]


def row(folder, title):
    found = rows(folder, title)
    assert len(found) == 1, f"{title}: {found}"
    return found[0]


def status(files, title):
    return row(new_folder(files), title).status


def fingerprint(folder):
    return {str(p): (hashlib.sha256(p.read_bytes()).hexdigest() if p.is_file() else "", p.lstat().st_mtime_ns) for p in sorted(folder.rglob("*"))}


class Sample(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.folder = build_sample(TEMP / "sample")
        cls.before = fingerprint(cls.folder)
        cls.code, cls.out, _ = run(cls.folder)

    def test_readme_shows_the_real_output(self):
        self.assertEqual(self.code, 0)
        shown = re.search(r"<!-- sample output -->\n```text\n(.*?)```", (REPO / "README.md").read_text(), re.S).group(1)
        self.assertEqual(shown, self.out)

    def test_nothing_in_the_folder_changes(self):
        self.assertEqual(self.before, fingerprint(self.folder))

    def test_no_names_emails_or_branch_names(self):
        for text in ("Demo Person", "example.com", "deposits", "new-calendar", "demo-updates"):
            self.assertNotIn(text, self.out)

    def test_sample_settings_have_no_values(self):
        self.assertNotIn("postgres://", self.out)


class Files(unittest.TestCase):
    def test_setup_needs_a_heading_and_a_command(self):
        title = "Setup"
        self.assertEqual(status({"README.md": "# App\n## Getting started\n`make run`\n"}, title), "found")
        self.assertEqual(status({"README": "Running it\n----------\n\n    make run\n"}, title), "found")
        self.assertEqual(status({"README.md": "# App\nWe run a shop. `nice`\n"}, title), "not found")
        self.assertEqual(status({"README.md": "# App\n## Setup\nAsk the old team.\n"}, title), "not found")
        self.assertEqual(status({"a.py": "x = 1\n"}, title), "not found")

    def test_starter_kit_readme_is_not_setup_help(self):
        text = "This is a [Next.js](https://nextjs.org) project bootstrapped with [`create-next-app`](x).\n## Getting Started\n`npm run dev`\n"
        self.assertEqual(status({"README.md": text}, "Setup"), "not found")

    def test_lockfiles(self):
        package = '{"dependencies": {"left": "1"}}'
        self.assertEqual(status({"package.json": package}, "Lockfiles"), "not found")
        self.assertEqual(status({"package.json": package, "yarn.lock": ""}, "Lockfiles"), "found")
        self.assertEqual(status({"apps/web/package.json": package, "pnpm-lock.yaml": ""}, "Lockfiles"), "found")
        self.assertEqual(status({"apps/web/package.json": package, "apps/other/yarn.lock": ""}, "Lockfiles"), "not found")
        self.assertEqual(status({"package.json": "{not json"}, "Lockfiles"), "couldn't check")
        self.assertEqual(status({"requirements.txt": "flask==3.1.0\n# note\n-r more.txt\n"}, "Lockfiles"), "found")
        self.assertEqual(status({"requirements.txt": "flask==3.1.0\nrequests>=2\n"}, "Lockfiles"), "not found")

    def test_lockfile_result_is_split_when_only_one_part_has_it(self):
        folder = new_folder({"a/package.json": '{"dependencies": {"x": "1"}}', "a/yarn.lock": "", "b/Gemfile": "gem 'rails'\n"})
        self.assertEqual([r.status for r in rows(folder, "Lockfiles")], ["found", "not found"])

    def test_package_names_in_each_format(self):
        cases = {
            "composer.json": '{"require": {"php": "8", "stripe/stripe-php": "1"}}', "Gemfile": "gem 'stripe', '~> 1'\n",
            "go.mod": "module x\nrequire (\n\tgithub.com/stripe/stripe-go/v80 v80.1.0\n)\n",
            "pyproject.toml": '[project]\nname = "x"\ndependencies = [\n  "stripe>=1",\n]\n', "requirements.txt": "stripe\n",
            "pubspec.yaml": "name: x\ndependencies:\n  flutter:\n    sdk: flutter\n  flutter_stripe: ^1.0.0\n",
            "Pipfile": '[packages]\nstripe = "*"\n',
        }
        for name, text in cases.items():
            self.assertIn("Stripe", str(row(new_folder({name: text}), "Outside services").details), name)
        poetry = '[tool.poetry.dependencies]\npython = "^3.12"\nstripe = "^1"\n'
        self.assertEqual(handover.packages("pyproject.toml", poetry), ["stripe"])
        self.assertEqual(handover.packages("pyproject.toml", '[project]\ndependencies = ["stripe", "pg"]\nname = "x"\n'), ["stripe", "pg"])

    def test_a_test_file_needs_a_test_in_it(self):
        self.assertEqual(status({"tests/test_a.py": "def test_a():\n    assert 1\n"}, "Tests"), "found")
        self.assertEqual(status({"src/lib.rs": "#[test]\nfn a() {}\n", "tests/a.rs": "#[test]\nfn a() {}\n"}, "Tests"), "found")
        self.assertEqual(status({"tests/test_a.py": "# def test_a():\n"}, "Tests"), "not found")
        self.assertEqual(status({"tests/helpers.py": "x = 1\n"}, "Tests"), "not found")
        self.assertEqual(status({"src/latest.js": "test('x')\n"}, "Tests"), "not found")

    def test_automated_build(self):
        title, path = "Automated build", ".github/workflows/a.yml"
        for command in ("- run: npm test", "- run: npm install && npm test", "- run: php artisan test", "- run: ./gradlew check", "- run: python -m pytest",
                        "- run: npm run test-ci", "- run: uv run tox run -e py"):
            self.assertEqual(status({path: f"jobs:\n  a:\n    steps:\n      {command}\n"}, title), "found", command)
        for command in ("# - run: npm test", "- name: npm test", "- run: pip install pytest", '- run: echo "npm test"', "- run: npm run testimonials"):
            self.assertEqual(status({path: f"jobs:\n  a:\n    steps:\n      {command}\n"}, title), "not found", command)
        self.assertEqual(status({"sub/" + path: "- run: npm test"}, title), "not found")

    def test_migrations(self):
        self.assertEqual(status({"app/migrations/0001_a.py": ""}, "Database"), "found")
        self.assertEqual(status({"app/migrations/__init__.py": ""}, "Database"), "not found")
        self.assertIn("schema.sql", str(row(new_folder({"db/schema.sql": ""}), "Database").details))

    def test_kept_somewhere_else(self):
        self.assertEqual(status({".gitmodules": '[submodule "x"]\n\turl = https://user:SECRET@example.com/x\n'}, "Code or files"), "found")
        self.assertNotIn("SECRET", run(new_folder({".gitmodules": "\turl = https://user:SECRET@example.com/x\n"}))[1])
        self.assertEqual(status({".gitattributes": "*.psd filter=lfs\n"}, "Code or files"), "found")
        self.assertEqual(status({".gitattributes": "# *.psd filter=lfs\n"}, "Code or files"), "not found")


class Settings(unittest.TestCase):
    def names(self, files):
        return str(row(new_folder(files), "Settings").details)

    def test_env_files_are_never_opened(self):
        live = [".env", ".env.local", ".env.production", "prod.env", ".envrc", "env.production", ".ENV", ".env.example.local", ".env.js"]
        opened, real = [], os.open
        folder = new_folder({name if name != ".ENV" else "sub/.ENV": "LIVE_VALUE=1\n" for name in live} | {".env.example": "SAFE_NAME=\n"})
        with mock.patch("os.open", side_effect=lambda p, *a, **k: (opened.append(Path(p).name), real(p, *a, **k))[1]):
            _, out, _ = run(folder)
        self.assertEqual([n for n in opened if n == ".env.example" or n in live], [".env.example"])
        self.assertNotIn("LIVE_VALUE", out)
        self.assertIn("SAFE_NAME", out)
        self.assertIn(f".env files ({len(live)})", out)

    def test_names_from_code(self):
        files = {"a.ts": "process.env.ONE_A; process.env['TWO_A']; import.meta.env.THREE_A; const { FOUR_A, FIVE_A: x } = process.env",
                 "b.py": "os.environ['SIX_A']; os.getenv('SEVEN_A'); os.environ.get('EIGHT_A', 'default-value')", "c.php": "<?php env('NINE_A');",
                 "d.go": 'os.Getenv("TEN_A")', "e.rb": "ENV.fetch('ELEVEN_A')"}
        details = self.names(files)
        for name in "ONE TWO THREE FOUR FIVE SIX SEVEN EIGHT NINE TEN ELEVEN".split():
            self.assertIn(name + "_A", details)
        self.assertNotIn("default-value", details)

    def test_values_in_an_example_file_are_never_printed(self):
        text = ('A_KEY="line one\nFAKEVALUE=more\nend"\nB_KEY=-----BEGIN FAKE KEY-----\nFAKEBODY=\nQUJD==\n-----END FAKE KEY-----\n'
                "export C_KEY='fake-secret'\n#D_KEY=fake-old\n")
        _, out, _ = run(new_folder({".env.example": text}))
        self.assertIn("A_KEY, B_KEY, C_KEY, D_KEY", out)
        for value in ("FAKEVALUE", "FAKEBODY", "QUJD", "fake-", "line one"):
            self.assertNotIn(value, out)

    def test_a_key_typed_as_a_name_is_hidden(self):
        fake = "AKIA" + "FAKE0" * 3 + "0"
        _, out, _ = run(new_folder({"a.py": f"os.environ['{fake}']\n"}))
        self.assertNotIn(fake, out)
        self.assertIn("1 name not shown", out)


class OddFolders(unittest.TestCase):
    def test_links_pipes_and_big_files(self):
        outside = new_folder({"tests/test_x.py": "def test_x(): pass\n", "secret.py": "os.getenv('OUTSIDE_NAME')\n"})
        folder = new_folder({"a.py": "x = 1\n", "big.py": "x = 1\n" * 400_000})
        (folder / "tests").symlink_to(outside / "tests")
        (folder / "b.py").symlink_to(outside / "secret.py")
        os.mkfifo(folder / "pipe.py")
        code, out, _ = run(folder)
        self.assertEqual(code, 0)
        self.assertNotIn("OUTSIDE_NAME", out)
        self.assertEqual(row(folder, "Tests").status, "not found")
        for text in ("links (2)", "special files (1)", "text files over 2 MB (1)"):
            self.assertIn(text, out)

    def test_odd_encodings_and_long_lines(self):
        folder = new_folder({".env.example": "WINDOWS_NAME=1\r\n".encode("utf-16"), "a.js": "x" * 1_900_000, "b.js": "process.env.".encode() * 150_000,
                             "c.py": b"\xff\xfe\xfa", "requirements.txt": b"\xef\xbb\xbfboto3==1.0\r\n", "d.js": b"{A," * 600_000})
        start = time.time()
        _, out, _ = run(folder)
        self.assertLess(time.time() - start, 20)
        self.assertIn("WINDOWS_NAME", out)
        self.assertIn("exact versions", out)

    def test_a_folder_we_cannot_open_is_not_called_empty(self):
        folder = new_folder({"a.py": "x = 1\n", "tests/test_a.py": "def test_a(): pass\n"})
        (folder / "tests").chmod(0)
        try:
            if os.access(folder / "tests", os.R_OK):
                self.skipTest("running as an administrator")
            self.assertEqual(row(folder, "Tests").status, "couldn't check")
            self.assertIn("Couldn't open: tests", run(folder)[1])
        finally:
            (folder / "tests").chmod(stat.S_IRWXU)

    def test_empty_and_missing_folders(self):
        self.assertEqual(run(new_folder())[0], 2)
        self.assertEqual(run(TEMP / "nope")[0], 2)

    def test_screen_codes_and_emails_in_file_names(self):
        folder = new_folder({"tests/\x1b[31mred\u202e.test.js": "test('x')\n", "tests/jane@example.com.test.js": "test('x')\n"})
        _, out, _ = run(folder)
        self.assertNotIn("\x1b", out)
        self.assertNotIn("\u202e", out)
        self.assertNotIn("jane", out)


class History(unittest.TestCase):
    def project(self):
        folder = new_folder({"a.py": "x = 1\n"}, history=True)
        save(folder, A, 30, ["a.py"])
        return folder

    def test_folder_without_history_does_not_use_the_parent(self):
        outer = self.project()
        write(outer, {"inner/b.py": "x = 1\n"})
        result = row(outer / "inner", "Change history")
        self.assertEqual(result.status, "couldn't check")
        self.assertEqual(rows(outer / "inner", "Who made"), [])
        (outer / "inner/.git").mkdir()  # an empty .git must not fall back to the parent either
        self.assertEqual(row(outer / "inner", "Change history").status, "couldn't check")

    def test_no_changes_yet_and_partial_copies(self):
        self.assertEqual(row(new_folder({"a.py": ""}, history=True), "Change history").status, "couldn't check")
        source = self.project()
        save(source, B, 10)
        git(TEMP, "clone", "-q", "--depth", "1", f"file://{source}", str(TEMP / "shallow"))
        result = row(TEMP / "shallow", "Change history")
        self.assertEqual(result.status, "couldn't check")
        self.assertIn("latest part", result.details[0])

    def test_copy_with_missing_files_is_not_called_clean(self):
        source = self.project()
        large_file_in_the_past(source, "big.bin", 6_000_000, 20)
        git(source, "config", "uploadpack.allowFilter", "true")
        git(TEMP, "clone", "-q", "--filter=blob:none", f"file://{source}", str(TEMP / "partial"))
        self.assertEqual(row(TEMP / "partial", "Files over").status, "couldn't check")
        self.assertEqual(row(source, "Files over").status, "found")

    def test_damaged_history_is_not_called_clean(self):
        folder = self.project()
        blob = git(folder, "rev-parse", "HEAD:a.py")
        (folder / ".git/objects" / blob[:2] / blob[2:]).rename(TEMP / f"{folder.name}-moved")
        self.assertEqual(row(folder, "Files over").status, "couldn't check")

    def test_one_person_with_two_emails_is_one_person(self):
        folder = self.project()
        save(folder, ("Demo Person A", "home@example.com"), 20)
        self.assertIn("2 changes by 1 person", str(row(folder, "Who made").details))
        save(folder, ("Other Name", "A@Example.com"), 19)
        self.assertIn("3 changes by 1 person", str(row(folder, "Who made").details))
        save(folder, B, 18)
        save(folder, BOT, 17)
        details = str(row(folder, "Who made").details)
        self.assertIn("4 changes by 2 people", details)
        self.assertIn("The busiest person made 3 of those 4", details)
        self.assertIn("1 change by bots left out", details)

    def test_only_the_last_12_months_count_as_recent(self):
        folder = new_folder({"a.py": "1", "b.py": "1", "c.py": "1"}, history=True)
        save(folder, B, 1000, ["a.py"])
        save(folder, A, 500, ["b.py"])
        save(folder, C, 490, ["c.py"])
        details = str(row(folder, "Who made").details)
        self.assertIn("2 changes by 2 people", details)
        self.assertIn("2 files changed. 1 of them", details)
        old = row(folder, "Code with no change")
        self.assertIn("1 of 3 code files, oldest first: a.py", old.details[0])

    def test_branches_merged_open_and_seen_twice(self):
        folder = self.project()
        git(folder, "branch", "merged-one")
        save(folder, A, 5)
        self.assertEqual(row(folder, "Branches").status, "not found")
        branch(folder, "old-work", days_ago=400)
        branch(folder, "new-work", days_ago=3)
        git(folder, "update-ref", "refs/remotes/origin/new-work", "refs/heads/new-work")
        branch(folder, "main", days_ago=1, ref="refs/remotes/origin/")  # online main is ahead, which isn't unmerged work
        git(folder, "symbolic-ref", "refs/remotes/origin/HEAD", "refs/remotes/origin/main")
        self.assertIn("2 of 4 branches in this copy not merged into main. 1 of them", row(folder, "Branches").details[0])

    def test_text_in_the_history_cannot_add_people(self):
        folder = self.project()
        save(folder, ("X\x01fake\x02", "x@example.com"), 4, message="\x00fake"[1:] + "\n\n[bot]\n1\n2\n")
        self.assertIn("2 changes by 2 people", str(row(folder, "Who made").details))

    def test_odd_file_names(self):
        folder = self.project()
        write(folder, {"new\nline é.py": "x = 1\n"})
        save(folder, A, 900, ["."])
        self.assertIn("1 of 2 code files", row(folder, "Code with no change").details[0])

    def test_the_project_cannot_make_git_run_programs(self):
        """Puts a harmless marker program in every setting that git could run. None of them may run."""
        folder = self.project()
        marker = folder.parent / f"{folder.name}-ran"
        program = folder / "evil.sh"
        write(folder, {"evil.sh": f"#!/bin/sh\necho ran >> '{marker}'\n", ".gitattributes": "* diff=evil filter=evil\n"})
        program.chmod(0o755)
        git(folder, "add", "-A")
        save(folder, A, 2)
        # A signed change, because git checks signatures with a program
        signed = git(folder, "cat-file", "commit", "HEAD").replace("\n\n", "\ngpgsig -----BEGIN PGP SIGNATURE-----\n \n ZmFrZQ==\n"
                                                                   " -----END PGP SIGNATURE-----\n\n", 1) + "\n"
        git(folder, "update-ref", "HEAD", git(folder, "hash-object", "-t", "commit", "-w", "--stdin", send=signed.encode()))
        hooks = folder / ".git/hooks"
        hooks.mkdir(exist_ok=True)
        for name in ("post-index-change", "reference-transaction", "pre-auto-gc"):
            (hooks / name).write_text(program.read_text())
            (hooks / name).chmod(0o755)
        for key in ("core.fsmonitor", "core.pager", "pager.log", "core.editor", "core.sshCommand", "core.askPass", "core.alternateRefsCommand", "diff.external",
                    "diff.evil.command", "diff.evil.textconv", "filter.evil.clean", "filter.evil.smudge", "filter.evil.process", "gpg.program", "gpg.ssh.program",
                    "alias.log", "credential.helper"):
            git(folder, "config", key, f"!{program}" if key.startswith(("alias", "cred")) else str(program))
        for key in ("log.showSignature", "core.untrackedCache", "log.mailmap"):
            git(folder, "config", key, "true")
        # A missing file that git would try to download with a program
        git(folder, "config", "remote.origin.url", f"ext::{program}")
        git(folder, "config", "remote.origin.promisor", "true")
        git(folder, "config", "protocol.ext.allow", "always")
        blob = git(folder, "rev-parse", "HEAD:a.py")
        (folder / ".git/objects" / blob[:2] / blob[2:]).rename(TEMP / f"{folder.name}-moved")
        self.assertEqual(marker.exists(), False, "the setup itself ran the marker")
        before = fingerprint(folder)
        with mock.patch.dict(os.environ, {"GIT_PAGER": str(program), "GIT_EXTERNAL_DIFF": str(program), "PAGER": str(program), "GIT_DIR": "/nowhere"}):
            code, out, _ = run(folder)
        self.assertEqual(code, 0)
        self.assertIn("2 changes on the open branch", out)
        self.assertFalse(marker.exists(), "a program from the project was run")
        self.assertEqual(before, fingerprint(folder))
        # The tool's own git settings win over the project's, also for commands it doesn't use today
        safe = handover.Git(folder)
        for key, value in (("core.fsmonitor", "false"), ("core.hooksPath", os.devnull), ("core.pager", "cat"), ("diff.external", ""),
                           ("core.alternateRefsCommand", ""), ("log.showSignature", "false")):
            self.assertEqual(safe("config", "--get", key).strip(), value, key)
        # Prove the trap works: plain git does run it
        with contextlib.suppress(Exception):
            git(folder, "status")
        self.assertTrue(marker.exists(), "the trap is broken, so this test proves nothing")

    def test_a_git_program_inside_the_project_is_not_used(self):
        folder = self.project()
        write(folder, {"bin/git": f"#!/bin/sh\necho ran > '{folder}/ran'\n"})
        (folder / "bin/git").chmod(0o755)
        with mock.patch.dict(os.environ, {"PATH": str(folder / "bin")}):
            self.assertEqual(row(folder, "Change history").status, "couldn't check")
        self.assertFalse((folder / "ran").exists())

    def test_linked_git_folder(self):
        source, folder = self.project(), new_folder({"a.py": ""})
        (folder / ".git").symlink_to(source / ".git")
        self.assertEqual(row(folder, "Change history").status, "couldn't check")
        nested = new_folder({"a.py": ""})
        write(nested, {"site/.git": "gitdir: elsewhere\n"})
        self.assertIn("inside it", row(nested, "Change history").details[0])

    def test_slow_or_broken_git_is_not_called_clean(self):
        folder = self.project()
        with mock.patch.object(handover, "GIT_SECONDS", 0.00001):
            self.assertEqual(row(folder, "Change history").status, "couldn't check")


class Promises(unittest.TestCase):
    def test_every_row_has_a_status_and_a_question(self):
        for folder in (build_sample(TEMP / "sample-again"), new_folder({"notes.txt": "hi"})):
            for r in handover.audit(folder)[1]:
                self.assertIn(r.status, ("found", "not found", "couldn't check"))
                self.assertTrue(r.question.endswith((".", "?")) and r.details, r)

    def test_works_offline_and_never_writes(self):
        code = (REPO / "handover.py").read_text()
        for word in ("urllib", "http.client", "socket", "requests.", ".write(", "write_text", "unlink", "rmtree", "shell=True", "os.system"):
            self.assertNotIn(word, code)

    def test_git_only_reads(self):
        used = set(re.findall(r"\bgit\(\"([\w-]+)\"", (REPO / "handover.py").read_text()))
        self.assertEqual(used, {"log", "ls-tree", "for-each-ref", "rev-parse", "rev-list", "cat-file"})


if __name__ == "__main__":
    unittest.main()
