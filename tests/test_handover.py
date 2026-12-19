"""python3 -m unittest discover tests

Each test builds a small made-up project in a new folder in your computer's
temporary files. Nothing is deleted afterwards, so you can look at them.
"""
import ast
import contextlib
import hashlib
import io
import os
import re
import socket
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
        self.assertEqual((REPO / "assets/sample-output.txt").read_text(), self.out)
        shown = (REPO / "README.md").read_text().split("<!-- sample output -->\n```text\n")[1].split("```")[0].strip().split("\n\n")
        self.assertEqual(len(shown), 5)
        for result in shown:
            self.assertIn(f"\n\n{result}\n\n", self.out)

    def test_nothing_in_the_folder_changes(self):
        self.assertEqual(self.before, fingerprint(self.folder))

    def test_no_names_emails_or_branch_names(self):
        for text in ("Demo Person", "example.com", "deposits", "new-calendar", "demo-updates"):
            self.assertNotIn(text, self.out)

    def test_sample_settings_have_no_values(self):
        self.assertNotIn("postgres://", self.out)


AUTOMATED = "Automated build"


class AutomatedBuild(unittest.TestCase):
    """"Found" and "not found" must never be wrong. "Couldn't check" is fine for anything hard."""
    FILE = ".github/workflows/a.yml"

    def check(self, expected, texts, name=FILE):
        for text in texts:
            found = handover.check_automation(handover.Folder([name], {name: text}, {}, [], 0))
            self.assertEqual(found.status, expected, text)

    def test_plain_commands_are_found(self):
        commands = ["npm test", "npm run test", "yarn test", "pnpm test", "pytest", "python -m pytest", "pytest -v tests", "php artisan test", "vendor/bin/phpunit",
                    "./vendor/bin/pest", "go test ./...", "go test -v -race ./...", "cargo test", "dotnet test", "mvn test", "./gradlew test", "bundle exec rspec",
                    "flutter test", "npm test -- --coverage"]
        self.check("found", [f"steps:\n  - run: {c}\n    env:\n      A: b\n" for c in commands])
        self.check("found", [f"steps:\n  - run: |\n      npm ci\n\n      {c}  # x; y\n" for c in commands])
        self.check("found", ["steps:\n  - run: 'npm test'\n", "steps:\n  - \"run\": npm test\n", "steps:\n  - run: |-\n      npm test", "steps:\n  - run: &a |2\n      npm test"])

    def test_only_the_known_command_is_shown(self):
        folder = new_folder({self.FILE: "name: private words\non: push\njobs:\n  a:\n    steps:\n      - run: npm test hunter2 -- k3y9f8a7 # more private words\n"})
        details = row(folder, AUTOMATED).details
        self.assertEqual(details, [f"{self.FILE}, line 6: npm test", "We can't see if it's switched on or passing"])
        for command in ("python -m pytest -v secret/place", "go test -v ./secret", "./gradlew test secret"):
            shown = row(new_folder({self.FILE: f"- run: {command}\n"}), AUTOMATED)
            self.assertEqual(shown.status, "found")
            self.assertNotIn("secret", str(shown.details))
        unsure = row(new_folder({self.FILE: "- run: npm test --token=private\n"}), AUTOMATED)
        self.assertEqual(unsure.details, [f"{self.FILE}, line 1: mentions tests or a test tool, but not as a plain command we know"])

    def test_line_numbers_after_a_long_comment(self):
        result = row(new_folder({"Jenkinsfile": "/* a\n b\n c */\nsh 'npm test'\n"}), AUTOMATED)
        self.assertEqual(result.details[0], "Jenkinsfile, line 4: npm test")

    def test_comments_never_count(self):
        self.check("not found", [
            "- run: npm run build\n# - run: npm test\n", "- run: npm run build # npm test; pytest\n", "- run: |\n    npm run build # x; npm test\n    # y; npm test\n",
            "script:\n  # - npm test\n  - npm run build # x; npm test\n", "- run: |\n    echo 'a # b'  # npm test\n"])
        self.check("not found", ["// sh 'npm test'\nsh 'npm run build'", "/*\n sh 'npm test'\n*/\nsh 'npm run build'", "/* a */ sh 'npm run build' // npm test; x"], "Jenkinsfile")

    def test_text_that_only_looks_like_a_command(self):
        self.check("couldn't check", [
            "- run: |\n    cat > x <<EOF\n    npm test\n    EOF\n", "- run: |\n    echo \"\n    npm test\n    \"\n", "- run: |\n    echo \\\n    npm test\n",
            "- run: >\n    echo\n    npm test\n", "- run: echo\n    npm test\n", "- run: npm test\n    --listTests\n", "script:\n  - echo\n    npm test\n",
            "script:\n  - npm test\n    --help\n", "script:\n  - >\n    echo\n    npm test\n", "- name: x\n  with:\n    text: |\n      - run: npm test\n      npm test\n",
            "name: npm test\n", "env:\n  A: npm test\n", "- path: |\n    npm test\n", "paths:\n  - npm test\n", "a:\n  script:\n    - npm ci\n  paths:\n    - npm test\n",
            "- run: |\n    <#\n    npm test\n    #>\n", "- run: 'echo # npm test'\n"])
        self.check("couldn't check", ["echo '''\nsh 'npm test'\n'''", "echo \"sh 'npm test'\"", "sh 'echo \"//\" && npm test'",
                                      "x = '/*'; sh 'npm run test:unit' // */"], "Jenkinsfile")

    def test_commands_that_run_no_tests_are_not_found_tests(self):
        for command in ["npm test --help", "npm test || true", "pytest --version", "pytest --co", "go test -c ./...", "cargo test --no-run", "dotnet test --list-tests",
                        "mvn test -DskipTests", "./gradlew test --dry-run", "./gradlew build -x test", "echo npm test", "npm test -v", "mvn test -v", "npm install test",
                        "docker build -t test .", "npm run build -- test", "php artisan test --list-tests", "test -f x"]:
            self.check("couldn't check", [f"- run: {command}\n", f"- run: |\n    {command}\n"])

    def test_hard_cases_are_not_called_missing(self):
        self.check("couldn't check", [f"- run: {c}\n" for c in [
            "npm run test:unit", "npm ci && npm test", "npx jest", "npx turbo run ci", "npm run ci", "npm run --silent quality", "yarn validate:all", "composer quality",
            "make", "make ci", "just verify", "./ci.sh", "bash ci/run", "ci/run", "python run.py", "tox", "bundle exec rake", "mvn verify", "gradle build", "docker build .",
            "$CMD", "npm run ${{ matrix.task }}", "%CMD%", "uv run nox", "npm run e2e", "npm run unit", "(cd web && bin/ci)"]])
        self.check("couldn't check", [
            "jobs:\n  a:\n    uses: ./.github/workflows/b.yml\n", "- uses: org/run-it@v1\n", "include:\n  - local: b.yml\n", "a:\n  trigger: group/project\n",
            "- template: b.yml\n", "orbs:\n  node: x\n", "- task: Npm@1\n", "args: ['run', 'ci']\n", "a:\n  script:\n    - !reference [.b, script]\n", "script: *a\n",
            ".a: &a\n  - ./ci.sh\nb:\n  script: *a\n", "- {name: a, run: npm test}\n", "script: [npm run build, npm test]\n", "x: " + "a" * 3000])
        self.check("couldn't check", ["@Library('x') _\nstandardPipeline()", "standardPipeline()", "sh \"${cmd}\"", "sh '''\nnpm test\n'''", "sh './ci'", "load 'a.groovy'"], "Jenkinsfile")
        self.check("couldn't check", ["language: node_js\n"], ".travis.yml")

    def test_anything_unknown_is_never_called_missing(self):
        for c in ["npm t", "npm --prefix web run ci", "npm --silent run ci", "poetry run ci", "uv run ci", "mix check", "cargo xtask ci", "bundle exec ci", "yarn --silent ci",
                  "npm ci && npm run ci", "npm run build; ci", "npm run build -- ci", "npm run build $X", "echo $(ci)", "some-new-tool", "ci"]:
            self.check("couldn't check", [f"steps:\n  - run: {c}\n", f"steps:\n  - run: |\n      npm ci\n      {c}\n", f"a:\n  script:\n    - npm ci\n    - {c}\n"])
            self.check("couldn't check", [f"sh 'npm ci'\nsh '{c}'\n"], "Jenkinsfile")
        self.check("couldn't check", ["buildPlugin(useContainerAgent: true)", "standardPipeline { }", "standardPipeline {\n}", "standardPipeline { sh 'npm ci' }",
                                      "pipeline { agent any\n stages { stage('a') { steps { ourChecks() } } } }"], "Jenkinsfile")
        self.check("couldn't check", ["pipelines:\n  default:\n    - import: shared:main:ours\n", "pipelines:\n  default:\n    import: shared:main:ours\n"], "bitbucket-pipelines.yml")
        self.check("couldn't check", [f"jobs:\n  a:\n    steps:\n      - persist_to_workspace:\n          paths:\n            - x\n      - {step}\n" for step in (
            "our_checks", "our_checks:\n          app: web", "install:\n          app: web", "our/checks")], ".circleci/config.yml")
        self.check("couldn't check", [f"steps:\n  - uses: {a}\n  - run: npm ci\n" for a in ("someone/setup-x@v1", "actions/github-script@v7", "./x", "'someone/x@v1'")])
        self.check("couldn't check", ["steps: [{run: npm run ci}]\n", "other: |\n  npm run ci\n", "<<: *x\n", "steps:\n  - run: npm ci\n    shell: ./ci {0}\n"])
        self.check("couldn't check", ["steps:\n- name: our/image\n"], "cloudbuild.yaml")

    def test_a_setting_named_script_is_not_a_command(self):
        for group in ("env", "variables", "environment", "with", "inputs"):
            for key in ("command", "script"):
                self.check("couldn't check", [f"a:\n  {group}:\n    {key}: npm test\n", f"a:\n  {group}:\n    X: y\n    {key}: |\n      npm test\n",
                                              f"a:\n  {group}:\n    {key}:\n      - npm test\n"])
        self.check("couldn't check", ["strategy:\n  matrix:\n    script: npm test\n", "strategy:\n  matrix:\n    include:\n      - script: npm test\n",
                                      "strategy:\n  matrix:\n    command:\n      - npm test\n"])
        self.check("found", ["steps:\n  - env:\n      script: x\n    run: npm test\n"])

    def test_a_build_file_we_could_not_read(self):
        folder = new_folder({self.FILE: "#" * (handover.MAX_READ + 1)})
        self.assertEqual(row(folder, AUTOMATED)[1:3], ("couldn't check", [f"{self.FILE}: we couldn't read this build file"]))
        write(folder, {".gitlab-ci.yml": "a:\n  script: npm ci\n"})
        self.assertEqual(row(folder, AUTOMATED).status, "couldn't check")
        write(folder, {".gitlab-ci.yml": "a:\n  script: npm test\n"})
        self.assertEqual(row(folder, AUTOMATED).status, "found")
        locked = new_folder({self.FILE: "- run: npm ci\n"})
        (locked / self.FILE).chmod(0)
        try:
            if os.access(locked / self.FILE, os.R_OK):
                self.skipTest("running as an administrator")
            result = row(locked, AUTOMATED)
            self.assertEqual(result.status, "couldn't check")
            self.assertIn("couldn't read this build file", result.details[0])
        finally:
            (locked / self.FILE).chmod(stat.S_IRUSR | stat.S_IWUSR)

    def test_a_build_file_with_no_steps(self):
        for text in ("", "# - run: npm test\n", "name: Build\non: push\n"):
            result = row(new_folder({self.FILE: text}), AUTOMATED)
            self.assertEqual(result[1:3], ("not found", [f"{self.FILE}: a build file with no steps in it"]), text)
        both = row(new_folder({self.FILE: "", ".gitlab-ci.yml": "a:\n  script: npm ci\n"}), AUTOMATED)
        self.assertEqual(both.details, [".gitlab-ci.yml: there's an automated build, but it only has steps like install, build and lint",
                                        f"{self.FILE}: a build file with no steps in it"])
        self.assertIn("only has steps", row(new_folder({self.FILE: "- uses: actions/checkout@v4\n"}), AUTOMATED).details[0])

    def test_any_key_ending_in_script_is_a_command(self):
        start = "a:\n  hooks:\n    pre_get_sources_script:"
        self.check("couldn't check", [f"{start} ./ci\n", f"{start}\n      - npm ci\n      - ./ci\n", f"{start} |\n      ./ci\n", "a:\n  inlineScript: ci\n"], ".gitlab-ci.yml")
        self.check("not found", [f"{start} npm ci\n"], ".gitlab-ci.yml")
        self.check("found", [f"{start}\n      - npm test\n"], ".gitlab-ci.yml")

    def test_builds_with_only_harmless_steps(self):
        self.check("not found", ["---\nname: Build\non:\n  push:\n    branches:\n      - main\njobs:\n  a:\n    runs-on: ubuntu-latest\n    steps:\n      - uses: actions/checkout@v4\n"
                                 "      - uses: actions/setup-node@v4\n        with:\n          key: ${{ runner.os }}\n" + f"      - run: {c}\n"
                                 for c in ["npm ci", "npm run build", "npm run lint", "yarn install --frozen-lockfile", "composer install", "npx tsc", "cd web && npm ci", "npm run deploy",
                                           "pip install -r requirements.txt", "echo 'done'", "'go build ./...'"]])
        self.check("not found", ["pipeline {\n  agent any\n  stages {\n    stage('Build') {\n      steps {\n        checkout scm\n        sh 'npm ci'\n      }\n    }\n  }\n}\n"],
                   "Jenkinsfile")
        self.assertEqual(status({"a.py": "x = 1\n"}, AUTOMATED), "not found")
        self.assertEqual(status({"sub/" + self.FILE: "- run: npm test"}, AUTOMATED), "not found")

    def test_a_long_list_of_real_commands(self):
        _, _, yes, no = re.split(r"(?m)^# .*\n", (Path(__file__).parent / "build-commands.txt").read_text())
        self.assertEqual((len(yes.split("\n\n")[0].split("\n")), len(no.strip().split("\n"))), (115, 84))
        self.assertIn(f"the {115 + 84} commands in [this list]", (REPO / "README.md").read_text())
        for wrong, commands in (("not found", yes), ("found", no)):
            for command in commands.strip().split("\n"):
                for text in (f"steps:\n  - run: |\n      {command}\n", f"steps:\n  - run: {command}\n", f"a:\n  script:\n    - {command}\n"):
                    result = handover.check_automation(handover.Folder([self.FILE], {self.FILE: text}, {}, [], 0))
                    self.assertNotEqual(result.status, wrong, text)

    def test_more_shapes_that_run_tests_are_never_called_missing(self):
        for name, text in (
                (self.FILE, "- run: &t npm test\n- run: *t\n"), (self.FILE, "- run: >\n    npm\n    test\n"), (self.FILE, "- run: |\n    ./gradlew \\\n      testDebug\n"),
                (self.FILE, "- uses: cypress-io/github-action@v6\n"), (self.FILE, "- uses: gradle/gradle-build-action@v2\n  with:\n    arguments: test\n"),
                (self.FILE, "- uses: a/emulator-runner@v2\n  with:\n    script: ./gradlew connectedCheck\n"), (self.FILE, "jobs:\n  t:\n    uses: 'o/r/.github/workflows/ci.yaml@main'\n"),
                (".gitlab-ci.yml", ".t: &t\n  - npm test\nunit:\n  script: *t\n"), (".gitlab-ci.yml", ".t: &t\n  script:\n    - npm test\nunit:\n  <<: *t\n"),
                (".circleci/config.yml", "orbs:\n  node: circleci/node@5\nworkflows:\n  a:\n    jobs:\n      - node/test\n"),
                ("azure-pipelines.yml", "- task: DotNetCoreCLI@2\n  inputs:\n    command: test\n"), ("azure-pipelines.yml", "- task: VSTest@2\n"),
                ("cloudbuild.yaml", "- name: node\n  entrypoint: npm\n  args: ['run', 'ci']\n"), ("Jenkinsfile", "sh label: 'Unit', script: 'npm test'"),
                ("Jenkinsfile", "bat \"mvn -B test\""), ("Jenkinsfile", "sh 'echo \\'hi\\' && npm test'")):
            result = handover.check_automation(handover.Folder([name], {name: text}, {}, [], 0))
            self.assertNotEqual(result.status, "not found", text)

    def test_other_build_systems(self):
        for name, text in {
                ".gitlab-ci.yml": "unit:\n  stage: x\n  script:\n    - npm ci\n    - npm test\n", "bitbucket-pipelines.yml": "script:\n- npm test\n",
                ".circleci/config.yml": "steps:\n  - run:\n      name: Unit\n      command: |\n        npm test\n", ".travis.yml": "script: npm test\n",
                "azure-pipelines.yml": "steps:\n- script: npm test\n  displayName: x\n", "buildspec.yml": "phases:\n  build:\n    commands:\n      - npm test\n",
                "Jenkinsfile": "stage('x') { steps {\n  sh 'npm ci'\n  sh 'npm test'\n} }"}.items():
            self.check("found", [text], name)
            self.check("not found", [text.replace("npm test", "npm run build")], name)

    def test_unsure_files_are_listed_with_the_most_useful_first(self):
        files = {f".github/workflows/{n}.yml": "- run: make\n" for n in "abc"}
        details = row(new_folder({**files, ".github/workflows/z.yml": "name: Tests\non: push\njobs: # x\n  - run: npm run test:unit\n"}), AUTOMATED).details
        self.assertEqual(details[0], ".github/workflows/z.yml, line 4: mentions tests or a test tool, but not as a plain command we know")
        self.assertEqual(details[-1], "1 more build file that we couldn't judge")


class Files(unittest.TestCase):
    def test_setup_needs_a_heading_and_a_command(self):
        title = "Setup"
        self.assertEqual(status({"README.md": "# App\n## Getting started\n`make run`\n"}, title), "found")
        self.assertEqual(status({"README": "Running it\n----------\n\n    make run\n"}, title), "found")
        self.assertEqual(status({"README.md": "# App\nWe run a shop. `nice`\n"}, title), "not found")
        self.assertEqual(status({"README.md": "# App\n## Setup\nAsk the old team.\n"}, title), "not found")
        self.assertEqual(status({"a.py": "x = 1\n"}, title), "not found")

    def test_setup_prefers_the_top_folder_and_knows_scripts(self):
        good = "## Setup\n`make run`\n"
        self.assertIn("README.md: has", row(new_folder({"README.md": good, "a/README.md": good, "docs/install.md": good}), "Setup").details[0])
        self.assertIn("not in the top folder", row(new_folder({"README.md": "# App\n", "a/README.md": good}), "Setup").details[0])
        fastlane = "fastlane documentation\n----\n# Installation\n`x`\nThis README.md is auto-generated and will be re-generated every time [_fastlane_](x) is run.\n"
        self.assertEqual(status({"fastlane/README.md": fastlane}, "Setup"), "not found")
        script = row(new_folder({"bin/setup": "#!/bin/sh\n", "setup.sh": "x\n"}), "Setup")
        self.assertEqual(script.status, "found")
        self.assertIn("setup.sh: a setup script. We didn't run it", script.details[0])
        self.assertIn("No written steps", script.details[-1])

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

    def test_a_version_of_python_is_not_the_version_of_a_package(self):
        self.assertEqual(status({"requirements.txt": 'flask ; python_version == "3.8"\n'}, "Lockfiles"), "not found")

    def test_exact_versions(self):
        for line, expected in {"flask==3.*": "not found", "flask>=1": "not found", "flask>=1,==3.1": "found", "flask===3.1": "found", "flask==3.1 ; python_version>'3'": "found",
                               "a @ git+https://example.com/a": "not found", f"a @ git+https://example.com/a@{'a' * 40}": "found", "https://example.com/a-1.whl": "found"}.items():
            self.assertEqual(status({"requirements.txt": line + "\n"}, "Lockfiles"), expected, line)
        self.assertIn("may be missing", str(row(new_folder({"requirements.txt": "flask==3.1\n"}), "Lockfiles").details))
        self.assertNotIn("may be missing", str(row(new_folder({"requirements.txt": "flask==3.1 \\\n    --hash=sha256:aa\n"}), "Lockfiles").details))
        self.assertEqual(status({"requirements/base.txt": "flask\n"}, "Lockfiles"), "not found")

    def test_package_lists_we_cannot_read_are_not_called_missing(self):
        for name in ("pom.xml", "app/build.gradle.kts", "Shop.csproj"):
            folder = new_folder({name: "stripe", "a.py": ""})
            self.assertEqual(row(folder, "Lockfiles").status, "couldn't check", name)
            self.assertEqual(row(folder, "Outside services").status, "couldn't check", name)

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
        self.assertEqual(status({"tests/a.html": "<script>test('x')</script>", "tests/a.css": "/* */ test('x')"}, "Tests"), "not found")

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

    def test_names_inside_a_value_are_not_printed(self):
        text = 'G_KEY={\n"private_key": "x"\nINNER_ONE=1\n}\nT_KEY=abc \\\nINNER_TWO=zz\nLAST_KEY=1\n'
        _, out, _ = run(new_folder({".env.example": text}))
        self.assertIn("G_KEY, LAST_KEY, T_KEY", out)
        self.assertNotIn("INNER", out)
        _, out, _ = run(new_folder({".env.example": 'A_KEY="never ends\nB_KEY=1\n'}))
        self.assertNotIn("B_KEY", out)
        self.assertIn("some names may be missing", out)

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

    def test_files_made_to_be_slow(self):
        path, many = ".github/workflows/a.yml", 1_900_000
        for name, files in {
                "blank lines": {path: "\n" * many + "x", ".gitmodules": "\n" * many, "README.md": "\n" * many, "Jenkinsfile": "\n" * many},
                "one long command": {path: "- run: " + "gradle " * 250_000, ".gitlab-ci.yml": "script: " + "npm run test- " * 130_000},
                "from the review": {path: "script:\n" * 6_000, ".gitlab-ci.yml": "- run: ./gradlew test " + "-x=" * 600_000,
                                    "requirements.txt": "a==" * 600_000 + "*", "b/requirements.txt": ("a==" * 600 + "*\n") * 1_000},
                "lists": {path: "script:\n" + "- script:\n" * 20_000 + " - x\n" * 100_000, "go.mod": "require " + "a." * 900_000},
                "quotes": {"Jenkinsfile": "sh '" * 400_000, "b/Gemfile": "gem " * 400_000, ".env.example": " " * many},
                "spaces": {path: " " * many, "README.md": "# install" + " " * many, "tests/a.js": " " * many, "a.js": "{A}" + " " * many, ".gitmodules": " " * many},
                "equals": {"README.md": "x\n" + "=" * many + "x", "pyproject.toml": "[" * many, "requirements.txt": "=" * many, "c/requirements.txt": "a" * many}}.items():
            start = time.process_time()
            self.assertEqual(run(new_folder(files))[0], 0)
            self.assertLess(time.process_time() - start, 8, name)

    def test_no_pattern_in_the_tool_is_slow(self):
        """Feeds long repeated text to every pattern in handover.py. A slow one takes seconds here, a good one a few thousandths."""
        uses = set()  # (pattern, the way it's used), because "match" and "fullmatch" only try one starting place
        for call in ast.walk(ast.parse(Path(handover.__file__).read_text())):
            if isinstance(call, ast.Call) and isinstance(call.func, ast.Attribute) and isinstance(call.func.value, ast.Name):
                name, way = call.func.value.id, call.func.attr
                if name == "re" and way != "compile" and isinstance(call.args[0], ast.Constant):
                    uses.add((re.compile(call.args[0].value, re.M if "re.M" in ast.unparse(call) else 0), way))
                elif isinstance(getattr(handover, name, None), re.Pattern):
                    uses.add((getattr(handover, name), way))
        missing = {p for p in vars(handover).values() if isinstance(p, re.Pattern)} - {p for p, _ in uses}
        self.assertEqual(missing, set())
        uses |= {(p, "findall") for p in handover.READS_SETTING}
        uses |= {(re.compile(p), way) for service in handover.SERVICES.values() for p, way in zip(service, ("fullmatch", "match", "search"))}
        self.assertGreater(len(uses), 100)
        units = ["a", "A", "1", " ", "\t", "\n", "=", "-", "/", "#", "*", "'", '"', "(", "{", "[", "<", "$", "%", ":", ",", ".", "@", "\\", "a==", "a=", "-x=", " -x=", "a/", "/a ",
                 "a.", "a@", "a:", "a: ", "a ", "{a", "{A}", "${", "/*", "//", "#[", "&a ", "- ", "- - ", " #", "'\"", "\\'", "test", "npm run ", "npm test ", "npm test -- ", "run: ",
                 "script:", "script:\n", "sh '", "sh ", "'''", "process.env", "env(", "[a]", "require a", "A_", "filter=", "\n ", "\n- ", " \n", "stripe-go", "paypal"]
        slow = []
        for pattern, way in uses:
            for unit in units:
                text = unit * (20_000 // len(unit))
                for attempt in (text, text + "\0", text + "*", "a" + text + "\n*"):
                    start = time.process_time()
                    if way in ("match", "fullmatch"):
                        getattr(pattern, way)(attempt)
                    else:
                        pattern.findall(attempt)
                    if time.process_time() - start > 0.3:
                        slow.append((pattern.pattern[:80], way, unit))
        self.assertEqual(slow, [])

    def test_very_long_lines_are_cut_before_any_pattern_runs(self):
        folder = new_folder({"a.js": "process.env.FIRST_ONE;" + " " * 3000 + "process.env.SECOND_ONE\n", ".env.example": "LONG_ONE='" + "a" * 3000 + "'\nNEXT_ONE=1\n",
                             "package.json": '{"dependencies": {' + " " * 3000 + '"stripe": "1"}}'})
        found = handover.read_folder(folder)
        self.assertLessEqual(max(len(line) for rel in ("a.js", ".env.example") for line in found.texts[rel].split("\n")), handover.LONG_LINE)
        _, out, _ = run(folder)
        self.assertIn("the rest of code lines over 2,000 characters (2)", out)
        self.assertIn("FIRST_ONE", out)
        self.assertNotIn("SECOND_ONE", out)
        self.assertIn("NEXT_ONE", out)  # the quote still closes
        self.assertIn("Stripe (payments): package.json", out)

    def test_a_cut_never_leaves_half_a_name(self):
        for gap in (" ", ";"):
            for end in range(5):
                line = "x" * (handover.LONG_LINE - 25 + end) + gap + "process.env.STRIPE_SECRET_KEY" + gap + "y" * 50
                folder = new_folder({"a.js": line})
                self.assertNotIn("STRIPE", run(folder)[1])
                for title in ("Settings", "Outside services"):
                    result = row(folder, title)
                    self.assertEqual(result.status, "couldn't check")
                    self.assertIn("The end of 1 very long line of code wasn't read", result.details)
        self.assertIn("KEPT_NAME", run(new_folder({"a.js": "process.env.KEPT_NAME;" + "y" * 3000}))[1])
        one_word = new_folder({"a.js": "process.env.STRIPE_SECRET_KEY+" * 100})
        self.assertNotIn("STRIPE", run(one_word)[1])
        self.assertEqual(status({"README.md": "word " * 1000, "a.js": "x"}, "Settings"), "not found")  # only code matters here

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

    def refused(self, folder, why):
        """Git must not even be started."""
        with mock.patch.object(handover.Git, "__call__", side_effect=AssertionError("git was started")):
            results = rows(folder, "Change history")
        self.assertEqual(results[0].status, "couldn't check")
        self.assertIn(why, results[0].details[0])
        self.assertEqual(rows(folder, "Files over"), [])

    def private(self):
        """Another repository on the same computer. The tool must never read it."""
        folder = new_folder({"client-name.sql": b"0" * 6_000_000}, history=True)
        save(folder, B, 5, ["."])
        return folder

    def test_git_folder_pointing_at_another_repository(self):
        private = self.private() / ".git"
        for name, text in {"commondir": f"{private}\n", "objects/info/alternates": f"{private}/objects\n", "objects/info/http-alternates": "https://example.com/x\n"}.items():
            for content in (text, ""):
                folder = self.project()
                write(folder / ".git", {name: content})
                self.refused(folder, "points to another place")
        for part in ("refs", "objects", "HEAD", "packed-refs", "config", "refs/heads/main", "index"):
            folder = self.project()
            here = folder / ".git" / part
            if here.exists():
                here.rename(TEMP / f"{folder.name}-{here.name}")
            here.symlink_to(private / part)
            self.refused(folder, "links to other places")

    def test_git_settings_pointing_at_other_files(self):
        for text in ("[include]\n\tpath = /dev/zero\n", '[IncludeIf "gitdir:/"] path = x\n', "[core]\n\tworktree = /\n", "[core] WorkTree=/\n"):
            for name in ("config", "config.worktree"):
                folder = self.project()
                path = folder / ".git" / name
                write(folder / ".git", {name: (path.read_text() if path.exists() else "") + text})
                self.refused(folder, "settings point to other")
        folder = self.project()
        os.mkfifo(folder / ".git/pipe")
        self.refused(folder, "special files")

    def test_git_folder_we_cannot_fully_open(self):
        folder = self.project()
        (folder / ".git/objects").chmod(0)
        try:
            if os.access(folder / ".git/objects", os.R_OK):
                self.skipTest("running as an administrator")
            self.refused(folder, "can't be opened")
        finally:
            (folder / ".git/objects").chmod(stat.S_IRWXU)

    def test_git_file_instead_of_a_folder(self):
        private, folder = self.private(), new_folder({"a.py": ""})
        write(folder, {".git": f"gitdir: {private}/.git\n"})
        self.refused(folder, "linked copy")

    def test_branch_names_that_climb_out_of_the_folder(self):
        private = self.private()
        for ref in (f"../../../{private.name}/.git/refs/heads/main", f"refs/heads/../../../../{private.name}/.git/refs/heads/main", f"{private}/.git/refs/heads/main"):
            folder = self.project()
            write(folder / ".git", {"HEAD": f"ref: {ref}\n"})
            self.assertEqual(row(folder, "Change history").status, "couldn't check")

    def test_linked_working_copies_are_not_followed(self):
        private, folder = self.private(), self.project()
        write(folder / ".git/worktrees/x", {"HEAD": git(private, "rev-parse", "HEAD") + "\n", "commondir": f"{private}/.git\n", "gitdir": f"{private}/.git\n"})
        result = row(folder, "Files over")
        self.assertEqual((result.status, result.details), ("not found", ["None"]))
        self.assertIn("1 change on", row(folder, "Change history").details[0])

    def test_replaced_history_shows_the_real_one(self):
        folder = self.project()
        for days in (20, 10):
            save(folder, B, days)
        git(folder, "replace", "--graft", "HEAD")
        self.assertIn("3 changes", row(folder, "Change history").details[0])
        folder = self.project()
        save(folder, B, 20)
        write(folder / ".git", {"info/grafts": git(folder, "rev-parse", "HEAD") + "\n"})
        self.assertIn("2 changes", row(folder, "Change history").details[0])

    def test_a_normal_git_folder_with_a_socket_is_fine(self):
        folder = self.project()
        here = os.getcwd()
        os.chdir(folder / ".git")  # socket addresses must be short
        try:
            with contextlib.closing(socket.socket(socket.AF_UNIX)) as s:
                s.bind("fsmonitor--daemon.ipc")
        finally:
            os.chdir(here)
        self.assertEqual(row(folder, "Change history").status, "found")

    def break_the_date(self, folder, ref, bad=""):
        """Git won't write a change with a broken date, so this copies one and edits the copy."""
        text = re.sub("(?m)^(committer .*?>).*", lambda m: m.group(1) + bad, git(folder, "cat-file", "commit", "HEAD")) + "\n"
        git(folder, "update-ref", ref, git(folder, "hash-object", "-t", "commit", "-w", "--literally", "--stdin", send=text.encode()))

    def test_broken_dates(self):
        for bad in ("", " garbage", " 99999999999999999999999 +0000", " -5 +0000"):
            folder = self.project()
            write(folder, {"b.py": "y = 1\n", "c.py": "y = 1\n"})
            save(folder, B, 1000, ["b.py"])
            large_file_in_the_past(folder, "old.sql", handover.LARGE + 1, 900)
            save(folder, B, 800, ["c.py"])
            self.break_the_date(folder, "HEAD", bad)
            branch(folder, "side", days_ago=400)
            history = row(folder, "Change history")
            self.assertEqual(history.status, "found", bad)
            self.assertIn("4 changes on the open branch", history.details[0])
            self.assertEqual(history.details[1], "1 change left out, because the date is missing or broken. A new copy won't fix this. Ask a developer to look at the history")
            self.assertIn("1 change by 1 person", str(row(folder, "Who made").details))
            old = row(folder, "Code with no change")
            self.assertEqual(old.details, ["1 of 3 code files, oldest first: b.py", "We can't tell for 1 file, because of broken dates"])
            self.assertIn("1 of 2 branches", row(folder, "Branches").details[0])
            self.assertIn("old.sql", str(row(folder, "Files over").details))

    def test_files_in_a_change_with_a_broken_date_are_not_called_old(self):
        folder = new_folder({"a.py": "x = 1\n", "b.py": "y = 1\n"}, history=True)
        save(folder, A, 1000, ["a.py", "b.py"])
        self.assertIn("2 of 2 code files", row(folder, "Code with no change").details[0])
        write(folder, {"b.py": "y = 2\n"})
        save(folder, A, 900, ["b.py"])
        self.break_the_date(folder, "HEAD")
        save(folder, A, 5)
        self.assertEqual(row(folder, "Code with no change").details, ["1 of 2 code files, oldest first: a.py", "We can't tell for 1 file, because of broken dates"])

    def test_only_broken_dates(self):
        folder = self.project()
        git(folder, "checkout", "-q", "--orphan", "fresh")
        save(folder, A, 3)
        self.break_the_date(folder, "HEAD")
        for title in ("Change history", "Who made", "Code with no change"):
            self.assertEqual(row(folder, title).status, "couldn't check", title)
        self.assertEqual(row(folder, "Branches").status, "found")
        self.assertEqual(row(folder, "Files over").status, "not found")

    def test_a_branch_with_a_broken_date(self):
        folder = self.project()
        branch(folder, "good", days_ago=400)
        save(folder, A, 3)
        self.break_the_date(folder, "refs/heads/bad")
        details = row(folder, "Branches").details[0]
        self.assertIn("2 of 3 branches", details)
        self.assertIn("1 of them had no change for 6 months, and 1 had a broken date", details)
        self.assertEqual(len(row(folder, "Change history").details), 1)

    def test_links_in_the_hooks_folder_are_fine(self):
        folder = self.project()
        hooks = folder / ".git" / "hooks"
        hooks.mkdir(exist_ok=True)
        (hooks / "pre-commit").symlink_to("/usr/bin/true")
        self.assertEqual(row(folder, "Change history").status, "found")
        deeper = folder / ".git" / "refs" / "hooks"
        deeper.mkdir()
        (deeper / "x").symlink_to("/usr/bin/true")
        self.assertIn("links to other places", row(folder, "Change history").details[0])

    def test_git_files_that_vanish_or_cannot_be_read(self):
        folder, real = self.project(), os.lstat

        def lstat(path, *args, **more):
            if str(path).endswith("HEAD"):
                raise PermissionError(13, "no", str(path))
            return real(path, *args, **more)
        with mock.patch.object(handover.os, "lstat", lstat):
            result = row(folder, "Change history")
        self.assertEqual(result.status, "couldn't check")
        self.assertIn("can't be opened", result.details[0])

    def test_the_12_months_start_at_the_newest_change(self):
        folder = self.project()  # A, 30 days ago
        save(folder, B, 30 + 364)
        save(folder, C, 30 + 366)
        self.assertIn("In the 12 months before that: 2 changes by 2 people", row(folder, "Who made").details)

    def test_one_word_names_do_not_join_people(self):
        folder = self.project()
        save(folder, ("sam", "sam1@example.com"), 9)
        save(folder, ("sam", "sam2@example.com"), 8)
        self.assertIn("3 changes by 3 people", str(row(folder, "Who made").details))
        save(folder, ("Sam Full", "sam1@example.com"), 7)
        save(folder, ("sam full", "sam2@example.com"), 6)
        self.assertIn("5 changes by 2 people", str(row(folder, "Who made").details))

    def test_merges(self):
        folder = self.project()
        write(folder, {"b.py": "y = 1\n" * 30})
        save(folder, B, 20, ["b.py"])
        side = git(folder, "commit-tree", "HEAD^{tree}", "-p", "HEAD", "-m", "side", who=B, days_ago=15)
        merge = git(folder, "commit-tree", "HEAD^{tree}", "-p", "HEAD", "-p", side, "-m", "merge", who=C, days_ago=14)
        git(folder, "update-ref", "HEAD", merge)
        self.assertIn("3 changes by 2 people", str(row(folder, "Who made").details))  # the merge itself isn't counted

    def test_moved_files_count_under_both_names(self):
        folder = new_folder({"old.py": "y = 1\n" * 30}, history=True)
        save(folder, B, 900, ["."])
        git(folder, "mv", "old.py", "new.py")
        git(folder, "config", "diff.renames", "true")
        save(folder, A, 10)
        self.assertIn("1 change by 1 person", str(row(folder, "Who made").details))
        self.assertEqual({p for c in handover.read_changes(handover.Git(folder))[0] if c.when > time.time() - 100 * 86400 for p in c.files}, {"old.py", "new.py"})

    def test_the_marker_between_changes_cannot_be_guessed(self):
        seen = []
        for _ in range(2):
            handover.read_changes(lambda *args: seen.append(args))
        self.assertNotEqual(seen[0], seen[1])

    def test_only_one_person(self):
        details = row(self.project(), "Who made").details
        self.assertIn("In the 12 months before that: 1 change by 1 person", details)
        self.assertNotIn("busiest", str(details))

    def test_people_without_an_email(self):
        folder = self.project()
        for name in ("Demo One", "Demo Two", "Demo Two", "single"):
            save(folder, (name, ""), 9)
        self.assertIn("5 changes by 4 people", str(row(folder, "Who made").details))

    def test_first_change_counts_with_show_root_off(self):
        folder = self.project()
        git(folder, "config", "log.showRoot", "false")
        save(folder, B, 5)
        self.assertIn("1 file changed", str(row(folder, "Who made").details))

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
        # "." in PATH means "whatever folder you are in", so it must not be used either
        here, other = os.getcwd(), self.project()
        os.chdir(folder / "bin")
        try:
            with mock.patch.dict(os.environ, {"PATH": f".{os.pathsep}{os.environ['PATH']}"}):
                self.assertEqual(row(other, "Change history").status, "found")
                self.assertTrue(os.path.isabs(handover.Git(other).program))
        finally:
            os.chdir(here)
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
        for word in ("urllib", "http.client", "import socket", "requests.", ".write(", "write_text", "unlink", "rmtree", "shell=True", "os.system"):
            self.assertNotIn(word, code)

    def test_git_only_reads(self):
        used = set(re.findall(r"\bgit\(\"([\w-]+)\"", (REPO / "handover.py").read_text()))
        self.assertEqual(used, {"log", "ls-tree", "for-each-ref", "rev-parse", "rev-list", "cat-file"})


if __name__ == "__main__":
    unittest.main()
