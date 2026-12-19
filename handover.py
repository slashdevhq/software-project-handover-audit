#!/usr/bin/env python3
"""What did you get? A read-only look at a project you are taking over.

    python3 handover.py path/to/the/project

Every result is "found", "not found" or "couldn't check", with a question for
the previous team. There is no score, and no verdict on anybody. It works
offline, changes nothing, runs none of the project's code, never opens .env
files, and never prints the names or emails of the people who wrote the code.

Exit codes: 0 = the report was printed, 2 = it could not run.
"""
import argparse
import json
import os
import re
import secrets
import shutil
import stat
import subprocess
import sys
import time
from collections import Counter, defaultdict, namedtuple
from pathlib import Path

FOUND, MISSING, UNKNOWN = "found", "not found", "couldn't check"
Row = namedtuple("Row", "title status details question")

YEAR = 365 * 86400
OLD_CODE = 2 * YEAR          # code files with no change for this long are counted
OLD_BRANCH = YEAR // 2       # the same for branches that were never merged
LARGE = 5_000_000            # bytes. Files in git above this are listed
MAX_READ = 2_000_000         # bytes. Bigger files are counted as "not opened"
LONG_LINE = 2_000            # characters. The rest of a longer line isn't read, so no file can make a pattern run for minutes
CUT_CODE = f"the rest of code lines over {LONG_LINE:,} characters"
GIT_SECONDS = 120            # give up on one git command after this

LANGUAGES = {
    ".js": "JavaScript", ".jsx": "JavaScript", ".mjs": "JavaScript", ".cjs": "JavaScript",
    ".ts": "TypeScript", ".tsx": "TypeScript", ".vue": "Vue", ".svelte": "Svelte", ".astro": "Astro",
    ".py": "Python", ".php": "PHP", ".rb": "Ruby", ".go": "Go", ".rs": "Rust", ".java": "Java",
    ".kt": "Kotlin", ".swift": "Swift", ".m": "Objective-C", ".dart": "Dart", ".cs": "C#", ".vb": "Visual Basic",
    ".c": "C", ".h": "C", ".cpp": "C++", ".ex": "Elixir", ".exs": "Elixir", ".scala": "Scala", ".pl": "Perl",
    ".sql": "SQL", ".sh": "Shell", ".html": "HTML", ".css": "CSS", ".scss": "CSS",
}
SKIP_DIRS = {".git", "node_modules", "vendor", "bower_components", "Pods", "venv", ".venv", "__pycache__", "dist",
             "build", "out", "target", ".next", ".nuxt", ".dart_tool", ".gradle", ".terraform", "coverage"}

# ---------- Reading the folder ----------

Folder = namedtuple("Folder", "files texts skipped unreadable nested_git")
EXAMPLE_ENV = re.compile(r"(?:^|\.)env(?:\.[\w-]+)*\.(?:example|sample|template|dist)$|^(?:example|sample)\.env$")


def base(rel):
    return rel.rsplit("/", 1)[-1]


def parent(rel):
    return rel.rsplit("/", 1)[0] if "/" in rel else "."


def is_code(rel):
    return Path(rel).suffix.lower() in LANGUAGES


def is_env_file(name):
    """True for files that may hold live passwords. These are never opened."""
    low = name.lower()
    if EXAMPLE_ENV.search(low):
        return False
    return low.endswith((".env", ".envrc")) or low.startswith(".env") or (low.startswith("env.") and not is_code(low))


def wanted(rel):
    """Only these are opened: code, setup notes, package lists, build files and example settings."""
    name = base(rel).lower()
    if is_env_file(name) or re.search(r"\.min\.(?:js|css)$", name):
        return False
    return bool(is_code(rel) or EXAMPLE_ENV.search(name) or is_setup_note(rel) or is_package_list(rel)
                or is_setup_script(rel) or name in (".gitattributes", ".gitmodules") or is_ci(rel))


def read_text(path):
    """Text of an ordinary file, or None if it's too big. Links, pipes and devices are never opened."""
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0) | getattr(os, "O_BINARY", 0)
    with os.fdopen(os.open(path, flags), "rb") as handle:
        if not stat.S_ISREG(os.fstat(handle.fileno()).st_mode):
            return None
        data = handle.read(MAX_READ + 1)
    if len(data) > MAX_READ:
        return None
    utf16 = data[:2] in (b"\xff\xfe", b"\xfe\xff")
    return data.decode("utf-16" if utf16 else "utf-8-sig", errors="replace").replace("\r\n", "\n")


def cut_short(line):
    """Cuts a very long line between words, so half a name is never shown. Keeps a last quote, because it may close a value."""
    start = line[:max(line.rfind(" ", 0, LONG_LINE), line.rfind(";", 0, LONG_LINE), 0)]
    return start + (line[-1] if start and line[-1] in "'\"" else "")


def cut_code(f):
    return [f"The end of {plural(n, 'very long line')} of code wasn't read" for key, n in f.skipped.items() if key == CUT_CODE]


def read_folder(root):
    files, texts, skipped, unreadable, nested = [], {}, Counter(), [], 0

    def rel(path):
        return Path(path).relative_to(root).as_posix()

    for folder, dirs, names in os.walk(root, onerror=lambda e: unreadable.append(rel(e.filename))):
        here = Path(folder)
        nested += here != root and (".git" in dirs or ".git" in names)
        links = [d for d in dirs if (here / d).is_symlink()]
        skipped["links"] += len(links)
        for d in dirs:
            if d in SKIP_DIRS and d != ".git" and d not in links:
                skipped[f"'{d}' folders"] += 1
        dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS and d not in links)
        for name in sorted(names):
            path = here / name
            try:
                mode = path.lstat().st_mode
                if not stat.S_ISREG(mode):
                    skipped["links" if stat.S_ISLNK(mode) else "special files"] += 1
                    continue
                files.append(rel(path))
                if is_env_file(name):
                    skipped[".env files"] += 1
                elif wanted(rel(path)):
                    text = read_text(path)
                    if text is None:
                        skipped[f"text files over {MAX_READ // 1_000_000} MB"] += 1
                    else:
                        lines = text.split("\n")
                        long = 0 if name.lower().endswith(".json") or is_ci(rel(path)) else sum(len(line) > LONG_LINE for line in lines)
                        if long:
                            text = "\n".join(line if len(line) <= LONG_LINE else cut_short(line) for line in lines)
                            skipped[CUT_CODE if is_code(name) or EXAMPLE_ENV.search(name.lower()) else CUT_CODE.replace("code", "other")] += long
                        texts[rel(path)] = text
            except OSError:
                unreadable.append(rel(path))
    return Folder(files, texts, +skipped, unreadable, nested)


def live_lines(text):
    """The text without lines that are only a comment. Keeps '#[test]', which is code in Rust and PHP."""
    return "\n".join(line for line in text.split("\n") if line.lstrip().startswith("#[")
                     or not line.lstrip().startswith(("//", "#", "*", "/*", "--", "<!--")))


def plural(n, word, many=None):
    return f"{n:,} {word if n == 1 else many or word + 's'}"


def some(items, limit=5):
    items = list(items)
    return ", ".join(items[:limit]) + (f" and {len(items) - limit} more" if len(items) > limit else "")


# ---------- What the files show ----------

def check_languages(f):
    title, question = "Languages and size", "Which parts are live today, and which are unfinished?"
    count, lines = Counter(), Counter()
    for rel, text in f.texts.items():
        if is_code(rel):
            language = LANGUAGES[Path(rel).suffix.lower()]
            count[language] += 1
            lines[language] += sum(1 for line in text.split("\n") if line.strip())
    if not count:
        return Row(title, MISSING, ["No code in a language this tool knows"], question)
    return Row(title, FOUND, [f"{name}: {plural(count[name], 'file')}, {plural(n, 'line')}" for name, n in lines.most_common(8)], question)


STARTER = re.compile(r"bootstrapped with \[?`?create-|# React \+ (?:TypeScript \+ )?Vite|Laravel is a web application framework")
SETUP_HEADING = re.compile(r"(?i)\b(?:install\w*|set ?up|getting started|quick ?start|run|running|develop\w*|locally|local)\b")


def is_setup_note(rel):
    name = Path(base(rel).lower())
    return name.stem in ("readme", "install", "setup", "contributing") and name.suffix in ("", ".md", ".txt", ".rst", ".adoc")


def is_setup_script(rel):
    name = Path(base(rel).lower())
    return name.stem in ("setup", "install", "bootstrap") and name.suffix in ("", ".sh", ".ps1", ".bat")


def has_setup_section(text):
    lines = text.split("\n")
    for line, after in zip(lines, lines[1:] + [""]):
        heading = re.match(r" {0,3}(?:#+|=+)[ \t]+\S", line) or (line.strip() and re.match(r" {0,3}(?:={3,}|-{3,})[ \t]*$", after))
        if heading and SETUP_HEADING.search(line):
            return True
    return False


def check_setup(f):
    title, notes, scripts = "Setup instructions", [], []
    question = "Can someone new follow these steps on a clean computer and get it running? Please show us once."
    for rel in sorted(f.texts, key=lambda r: (r.count("/"), r)):  # notes in the top folder come first
        text, nested = f.texts[rel], ". It's not in the top folder, so it may cover only one part" if "/" in rel else ""
        if is_setup_script(rel) and (Path(rel).suffix or text.startswith("#!")):
            scripts.append(f"{rel}: a setup script. We didn't run it. Read it before you do")
        elif not is_setup_note(rel) or "README.md is auto-generated and will be re-generated" in text:  # the second one is fastlane's
            continue
        elif STARTER.search(text):
            notes.append(f"{rel}: looks like the page that came with the starter kit, not notes about this project")
        elif (has_setup_section(text) or base(rel).lower().startswith(("install", "setup"))) and re.search(r"`|^(?: {4}|\t)\S|\$ ", text, re.M):
            return Row(title, FOUND, [f"{rel}: has a setup section with commands. We didn't try them{nested}"] + scripts[:2], question)
        else:
            notes.append(f"{rel}: no setup section with commands that we recognize")
    if scripts:
        return Row(title, FOUND, scripts[:3] + ["No written steps that we recognize"], question)
    return Row(title, MISSING, notes[:5] or ["No README or setup file"], question)


MANIFESTS = {
    "package.json": ("package-lock.json", "npm-shrinkwrap.json", "yarn.lock", "pnpm-lock.yaml", "bun.lock", "bun.lockb"),
    "composer.json": ("composer.lock",), "gemfile": ("Gemfile.lock",), "pipfile": ("Pipfile.lock",),
    "pyproject.toml": ("poetry.lock", "uv.lock", "pdm.lock"), "go.mod": ("go.sum",), "cargo.toml": ("Cargo.lock",),
    "pubspec.yaml": ("pubspec.lock",), "podfile": ("Podfile.lock",),
}
# Package lists for Java, Android, .NET and others. We know they exist, but can't read them
OTHER_LISTS = re.compile(r"(?i)(?:^|/)(?:pom\.xml|build\.gradle(?:\.kts)?|[^/]+\.(?:cs|vb|fs)proj|packages\.config|directory\.packages\.props|"
                         r"build\.sbt|mix\.exs|package\.swift)$")
EXACT = re.compile(r"^[^;#]*?===?[ \t]*[^\s*,;=]+(?=$|[\s,;])|(?:\.whl|\.tar\.gz|\.zip|@[0-9a-f]{40})(?=$|[\s#;])")


def is_requirements(rel):
    return bool(re.search(r"(?i)(?:^|/)(?:[\w-]*requirements[^/]*|requirements/[^/]+)\.txt$", rel))


def is_package_list(rel):
    return base(rel).lower() in MANIFESTS or is_requirements(rel)


def packages(rel, text):
    """Package names listed in one file, or None when the file can't be understood."""
    name = base(rel).lower()
    if name in ("package.json", "composer.json"):
        try:
            data = json.loads(text)
            keys = ("dependencies", "devDependencies") if name == "package.json" else ("require",)
            return [dep for key in keys for dep in (data.get(key) or {}) if dep != "php" and not dep.startswith("ext-")]
        except (ValueError, AttributeError, TypeError, RecursionError):
            return None
    text = live_lines(text)
    if is_requirements(rel):
        return re.findall(r"(?m)^[ \t]*([A-Za-z0-9][\w.-]*)", text)
    if name in ("gemfile", "podfile"):
        return re.findall(r"(?m)^[ \t]*(?:gem|pod)[ \t]+['\"]([^'\"\n]+)", text)
    if name == "go.mod":
        words = [line.removeprefix("require ").split() for line in text.split("\n")]
        return [w[0] for w in words if len(w) > 1 and "/" in w[0] and re.match(r"v\d", w[1])]
    # The rest use [section] or section: headings
    found, section = [], ""
    for line in text.split("\n"):
        heading = re.match(r"\[+([\w.-]+)\]+|([\w-]+):\s*$", line)
        if heading:
            section = heading.group(1) or heading.group(2)
        elif section == "project" and re.match(r"dependencies\s*=\s*\[", line):
            found += re.findall(r"['\"]([A-Za-z0-9][\w.-]*)", line)
            section = "project" if line.rstrip().endswith("]") else "project list"
        elif section == "project list":
            found += re.findall(r"^\s*['\"]([A-Za-z0-9][\w.-]*)", line)
            section = "project" if line.strip() == "]" else section
        elif section in ("dependencies", "packages", "tool.poetry.dependencies"):
            entry = re.match(r"(?: {2})?([\w-]+)\s*[:=]", line)
            if entry and entry.group(1) not in ("python", "flutter"):
                found.append(entry.group(1))
    return found


def check_lockfiles(f):
    title, question = "Lockfiles (the exact version of each package)", "Which exact versions run on the live system today?"
    good, bad, names = [], [], set(f.files)
    broken = [f"{rel}: a package list this tool doesn't read" for rel in f.files if OTHER_LISTS.search(rel)][:5]
    for rel in filter(is_package_list, f.texts):
        listed = packages(rel, f.texts[rel])
        if listed is None:
            broken.append(f"{rel}: can't be read as a package list")
        elif listed and is_requirements(rel):
            loose = [line for line in live_lines(f.texts[rel]).split("\n") if re.match(r"[ \t]*[A-Za-z0-9]", line) and not EXACT.search(line)]
            complete = "--hash=" in f.texts[rel] or re.search(r"(?i)autogenerated by (?:pip-compile|uv)", f.texts[rel])
            (bad if loose else good).append(f"{rel}: " + (
                f"{plural(len(loose), 'package')} with no exact version" if loose else "exact versions" if complete
                else "exact versions for the packages it lists. The packages those bring in may be missing from the list"))
        elif listed:
            places = [parent(rel)] + [p.as_posix() for p in Path(parent(rel)).parents]
            lock = next((n for p in places for n in MANIFESTS[base(rel).lower()] if (n if p == "." else f"{p}/{n}") in names), None)
            (good if lock else bad).append(f"{rel}: " + (lock or "no lockfile"))
    rows = [Row(title, status, notes, question) for status, notes in ((FOUND, good), (MISSING, bad), (UNKNOWN, broken)) if notes]
    return rows or [Row(title, MISSING, ["No packages listed in a format this tool knows"], question)]


TEST_PATH = re.compile(r"(?i:(?:^|/)(?:tests?|__tests__|specs?|e2e|cypress|integration_test)/|[._-](?:test|spec)\.\w+$|(?:^|/)tests?(?:_\w+)?\.py$)"
                       r"|Tests?\.(?:php|java|kt|cs|swift)$")
TEST_CODE = re.compile(r"\b(?:def test|func [Tt]est|it\(|test\(|describe\(|testWidgets\(|public function test|fun test)|@Test\b|#\[(?:\w+::)?[Tt]est\]"
                       r"|\[(?:Fact|Test|TestMethod|Theory)\]|\bRSpec\b|^[ \t]*(?:it|describe|test) ['\"]|\b(?:it|test)\.each\b", re.M)


def check_tests(f):
    title, question = "Tests", "Do the tests pass today, and what do they leave out?"
    in_place = [r for r in f.texts if is_code(r) and LANGUAGES[Path(r).suffix.lower()] not in ("HTML", "CSS", "SQL") and TEST_PATH.search(r)]
    real = [r for r in in_place if TEST_CODE.search(live_lines(f.texts[r]))]
    if real:
        return Row(title, FOUND, [f"{plural(len(real), 'test file')}: {some(real, 3)}. We didn't run them"], question)
    return Row(title, MISSING, [f"{plural(len(in_place), 'file')} in test folders, but no test we recognize" if in_place else "No test files"], question)


def is_ci(rel):
    return bool(re.search(r"(?i)^\.github/workflows/[^/]+\.ya?ml$|^\.circleci/config\.ya?ml$|^(?:\.gitlab-ci|\.travis|azure-pipelines|"
                          r"bitbucket-pipelines|buildspec|cloudbuild|codemagic)\.ya?ml$|^jenkinsfile$", rel))


# "Found" needs one of these plain commands alone on its line
PLAIN = re.compile(
    r"(npm (?:run )?test|(?:yarn|pnpm)(?: run)? test|(?:python3? -m )?pytest|(?:php )?artisan test|(?:\./)?vendor/bin/(?:phpunit|pest)|go test"
    r"|cargo test|dotnet test|(?:mvn|\./mvnw)(?: -B)?(?: clean)? test|(?:gradle|\./gradlew)(?: clean)? test|(?:bundle exec )?rspec|flutter test)"
    r"(?:(?<=pytest) -v+|(?<=go test) -v)?"
    r"(?: (?:--|--coverage|--ci|--silent|--verbose|--parallel|-race|-cover|-q|--no-daemon|--no-restore|--no-build|--workspace|--all-features|--release|[\w.][\w./-]*))*")
# "Not found" needs every command to be one of these. We take a name like "build" at its word. Anything else is "couldn't check"
HARMLESS = re.compile(
    r"(?:(?:(?:npm|bun|pnpm|yarn|composer) run|yarn|pnpm) (?:build|lint|format|typecheck|type-check|start|dev|deploy)|(?:npx )?(?:tsc|eslint|prettier --check|vite build|next build)"
    r"|(?:npx )?(?:vercel|netlify|firebase) deploy|go (?:build|vet)|cargo (?:build|clippy|fmt)|dotnet (?:restore|build|publish)|flutter (?:pub get|analyze|build \w+))"
    r"(?: (?:--release|--ci|--prod|--if-present|\.|\./\.\.\.))*"
    r"|(?:npm (?:ci|i|install)|(?:pnpm|bun) (?:i|install)|composer install|bundle install|(?:python3? -m )?pip3? install|poetry install|uv sync"
    r"|(?:sudo )?apt(?:-get)? (?:update|install)|git (?:fetch|checkout|pull)|cd|ls|mkdir|cp|mv|rm|chmod|set)(?: [\w./:@=,-]+)*|yarn(?: install)?(?: --(?:frozen-lockfile|immutable|prod|production))?"
    r"|echo(?: [^$`|;&<>()\\]*)?|checkout(?: scm)?|['\"]?\d[\d.x]*['\"]?")
COMMAND_KEYS = set("run script scripts before_script after_script command commands bash pwsh powershell install before_install after_success before_deploy after_deploy".split())
# Keys whose lists hold names, not commands
DATA_KEYS = set("on branches branches-ignore tags tags-ignore paths paths-ignore types needs stages only except os runs-on node_js node node-version python-version "
                "trigger pr policy files".split())
TEXT_KEYS = set("path key restore-keys description name if".split())  # the same for text over several lines
# Keys that can start a step. In CircleCI, another name here is a command of the project's own
STEP_KEYS = set("run script bash pwsh powershell name uses id if with env image step stage job key cron checkout save_cache restore_cache persist_to_workspace "
                "attach_workspace store_artifacts".split())
VALUES = set("env environment variables matrix with inputs outputs parameters".split())  # a "script" in here is a setting or an input
MENTIONS = re.compile(r"(?i)(?<!la)test|(?<![a-z])specs?(?![a-z])|rspec|e2e|jest|mocha|cypress|playwright|[pjnx]unit|coverage")
ELSEWHERE = re.compile(
    r"\buses['\"]?[ \t]*:[ \t]*['\"]?(?!actions/(?:checkout|setup-\w+|cache|upload-artifact|download-artifact)(?:@|$))\S|!reference|^[ \t]+trigger:"
    r"|^[ \t-]*['\"]?(?:include|import|template|extends|orbs|pipe|task|args|arguments|entrypoint|buildspec)['\"]?[ \t]*:|^[ \t-]*shell[ \t]*:.*[./{]")
GROOVY = re.compile(r"""('{3}(?:.*?'{3}|.*)|"{3}(?:.*?"{3}|.*)|'(?:\\.|[^'\\\n])*'?|"(?:\\.|[^"\\\n])*"?)|//[^\n]*|/\*(?:.*?\*/|.*)""", re.S)
FRAME = r"[ \t]*(?:(?:pipeline|agent|any|stages|steps|node|stage[ \t]*\(['\"][^'\"]*['\"]\)|[{}])[ \t]*)*"
JENKINS = re.compile(FRAME + r"(?:(?:sh|bat)[ \t(]+(?:script:[ \t]*)?(['\"])([^'\"]+)\1[ \t)}]*)?")


def without_comment(line):
    """Cuts a '#' comment. A '#' inside quotes isn't one."""
    return re.sub(r"""('[^']*'|"(?:\\.|[^"\\])*"|['"].*)|(?:^|(?<=[ \t]))#.*""", lambda m: m.group(1) or "", line).rstrip() if "#" in line else line.rstrip()


def jenkins_lines(text):
    text, inside = GROOVY.sub(lambda m: m.group(1) or "\n" * m.group().count("\n"), text), False
    for number, line in enumerate(text.split("\n"), 1):
        known = None if inside else JENKINS.fullmatch(line)
        inside ^= (line.count("'''") + line.count('"""')) % 2 == 1
        yield number, line, known.group(2) if known else line.strip(), bool(known)


def yaml_lines(text):
    """Line number, the line, what may be a command in it, and whether that stands alone. This isn't a full YAML reader: when unsure, it isn't alone."""
    lines = [(n, line, len(line) - len(line.lstrip())) for n, line in enumerate(map(without_comment, text.split("\n")), 1) if line.strip("-")]
    block = listed = values = data = None  # how far in the key of this "key: |" block, list of commands, group of settings or list of names starts
    command = alone = False
    for (number, line, indent), (_, _, after) in zip(lines, lines[1:] + [(0, "", 0)]):
        if block is not None and indent > block:
            yield number, line, line.strip() if command else None, alone
            # After these, the next lines may be text, not commands
            alone = alone and not (re.search(r"<<|<#|\\$", line) or line.count("'") % 2 or line.count('"') % 2)
            continue
        dashes, key, value = re.match(r"[ \t]*((?:-[ \t]+)*)(?:['\"]?([\w.-]+)['\"]?[ \t]*:(?=[ \t]|$))?[ \t]*(.*)", line).groups()
        column, in_list = indent + len(dashes) if key else indent, dashes and not key and listed is not None and indent >= listed
        if values is not None and column <= values:
            values = None
        a_name = dashes and not key and data is not None and indent >= data
        runs = key and (key in COMMAND_KEYS or key.lower().endswith("script"))
        command = (runs or value.startswith("&") or not key and not a_name
                   or value[:1] in ("{", "[") and key not in DATA_KEYS)
        alone = (runs or in_list) and values is None
        if dashes and key and key not in STEP_KEYS:
            yield number, line, line.strip(), False
        block = column if re.fullmatch(r"(?:&\S+[ \t]+)?[|>][-+\d]*", value) else None
        if block is None:
            yield number, line, value if command else None, alone and after <= column
        else:
            command, alone = key not in DATA_KEYS | TEXT_KEYS, alone and "|" in value  # after ">", the lines become one long command
        listed = column if runs and not value else listed if in_list else None
        data = column if key in DATA_KEYS and not value else data if a_name else None
        if key in VALUES and values is None:
            values = column


def check_automation(f):
    title, question = "Automated build that runs the tests", "What has to pass before a change goes live, and who can skip it?"
    builds = [r for r in f.files if is_ci(r)]
    if not builds:
        return Row(title, MISSING, ["No automated build file that we know. It may be set up on a website instead"], question)
    unsure, with_steps = [], set()
    for rel in builds:
        text, why = f.texts.get(rel), []  # what we can't judge, with the most useful reason first
        if text is None:
            text, why = "", [(2, 0, "we couldn't read this build file")]
        elif any(len(line) > LONG_LINE for line in text.split("\n")):
            text, why = "", [(2, 0, "has a very long line, so we didn't read it")]
        elif base(rel).lower().startswith("cloudbuild") or base(rel).lower() == ".travis.yml" and not re.search(r"(?m)^[ \t]*script[ \t]*:", text):
            why.append((2, 0, "leaves what it runs to a ready-made step"))
        for number, line, command, alone in (yaml_lines if rel.lower().endswith("ml") else jenkins_lines)(text):
            command = command and command.strip("'\"")
            if command or "uses" in line:
                with_steps.add(rel)
            known = alone and command and PLAIN.fullmatch(command)
            if known:
                return Row(title, FOUND, [f"{rel}, line {number}: {known.group(1)}", "We can't see if it's switched on or passing"], question)
            for rank, hit, reason in (
                    (0 if command else 1, MENTIONS.search(line), "mentions tests or a test tool, but not as a plain command we know"),
                    (2, ELSEWHERE.search(line), "uses a ready-made step or a shared file we didn't follow"),
                    (3, command and not all(HARMLESS.fullmatch(part) for part in command.split(" && ")), "has a command or step we don't know")):
                if hit:
                    why.append((rank, number, reason))
        if why:
            unsure.append((*min(why), rel))
    if unsure:
        notes = [rel + (f", line {number}" if number else "") + f": {reason}" for _, number, reason, rel in sorted(unsure)]
        return Row(title, UNKNOWN, notes[:3] + ([f"{plural(len(notes) - 3, 'more build file')} that we couldn't judge"] if notes[3:] else []),
                   "Does the automated build run the tests? Please show us the latest run, and the line where they pass.")
    empty = [rel for rel in builds if rel not in with_steps]
    notes = [f"{some(sorted(with_steps))}: there's an automated build, but it only has steps like install, build and lint"] if with_steps else []
    return Row(title, MISSING, notes + ([f"{some(empty)}: a build file with no steps in it"] if empty else []), question)


def check_migrations(f):
    title, question = "Database migrations (the steps that build the database)", "Does the live database match these files, or was it also changed by hand?"
    steps = [r for r in f.files if Path(r).suffix.lower() in (".sql", ".py", ".php", ".js", ".ts", ".rb", ".go", ".cs")
             and base(r) not in ("__init__.py", "env.py")
             and (set(r.lower().split("/")[:-1]) & {"migrations", "migration", "migrate"} or "alembic/versions/" in r.lower())]
    if steps:
        return Row(title, FOUND, [f"{plural(len(steps), 'file')} in {some(sorted({parent(r) for r in steps}), 3)}"], question)
    schema = [r for r in f.files if base(r).lower() in ("schema.sql", "schema.rb", "schema.prisma", "structure.sql")]
    return Row(title, MISSING, ["No migration files" + (f", but there is a database layout in {some(schema)}" if schema else "")], question)


# ---------- Settings and outside services ----------

NAME = r"([A-Z][A-Z0-9_]{1,80})(?![\w])"
QUOTED = r"\s*['\"]" + NAME + r"['\"]"
READS_SETTING = [re.compile(p) for p in (
    r"\b(?:process|import\.meta)\.env\??\." + NAME, r"\bprocess\.env(?:\?\.)?\[" + QUOTED,
    r"\benviron(?:\.get\(|\[)" + QUOTED, r"\b(?:getenv|Getenv|LookupEnv|env|env::var|fromEnvironment|GetEnvironmentVariable|env\.get)\(" + QUOTED,
    r"\bENV(?:\.fetch\(|\[)" + QUOTED, r"\$_(?:ENV|SERVER)\[" + QUOTED)]
NOT_SETTINGS = {"NODE_ENV", "PATH", "HOME", "CI", "PWD", "DEV", "PROD", "MODE", "SSR", "BASE_URL",
                "REQUEST_METHOD", "REQUEST_URI", "HTTP_HOST", "REMOTE_ADDR", "DOCUMENT_ROOT", "PHP_SELF", "HTTPS"}


def looks_like_a_key(name):
    """Sometimes a real key is typed where its name should be. Don't repeat it."""
    return "_" not in name and len(name) >= 16 and any(c.isdigit() for c in name)


def example_names(text):
    """Setting names in an example file. Values are thrown away, also when they run over several lines.

    The second result is True when a value never ended, so names after it are missing.
    """
    names, closing = set(), None
    for line in text.split("\n"):
        if closing == "next line":
            closing = closing if line.rstrip().endswith("\\") else None
            continue
        if closing:
            closing = None if closing in line else closing
            continue
        m = re.match(r"[ \t]*(?:#[ \t]*)?(?:export[ \t]+)?" + NAME + r"[ \t]*=(?!=)(.*)", line)
        value = (m.group(2) if m else line).strip()
        if "-----BEGIN" in value and "-----END" not in value:
            closing = "-----END"
        elif m and value[:1] in ("'", '"', "`") and value.count(value[0]) == 1:
            closing = value[0]
        elif m and value[:1] in ("{", "[") and {"{": "}", "[": "]"}[value[0]] not in value:
            closing = {"{": "}", "[": "]"}[value[0]]
        elif m and value.endswith("\\"):
            closing = "next line"
        if m:
            names.add(m.group(1))
    return names, bool(closing)


def settings(f):
    in_code, in_examples, examples = set(), set(), []
    for rel, text in f.texts.items():
        if EXAMPLE_ENV.search(base(rel).lower()):
            names, cut_short = example_names(text)
            examples.append(rel + (" (a value in it never ends, so some names may be missing)" if cut_short else ""))
            in_examples |= names
        elif is_code(rel):
            text = live_lines(text)
            for pattern in READS_SETTING:
                in_code |= set(pattern.findall(text))
            for group in re.findall(r"\{([^{}]{1,2000})\}[ \t]*=[ \t]*process\.env\b", text):
                in_code |= set(re.findall(r"(?:^|,)\s*" + NAME, group))
    return in_code - NOT_SETTINGS, in_examples - NOT_SETTINGS, examples


def check_settings(f):
    title = "Settings the app needs (names only)"
    question = "Where is each live value stored, who can see it, and which ones should we replace?"
    in_code, in_examples, examples = settings(f)
    hidden = {n for n in in_code | in_examples if looks_like_a_key(n)}
    notes = []
    if in_examples - hidden:
        notes.append(f"Listed in {some(examples, 3)}: {some(sorted(in_examples - hidden), 40)}")
    if in_code - in_examples - hidden:
        notes.append(f"Used in the code but not in an example file: {some(sorted(in_code - in_examples - hidden), 40)}")
    if hidden:
        notes.append(f"{plural(len(hidden), 'name')} not shown, because it could be a real key")
    missed = cut_code(f)
    status = FOUND if notes else UNKNOWN if missed else MISSING
    return Row(title, status, (notes or ["No settings we recognize in the code or an example file"]) + missed, question)


# Service: package names, setting names, web addresses
SERVICES = {
    "Stripe (payments)": (r"stripe|@stripe/.*|stripe/stripe-php|.*/stripe-go.*|flutter_stripe", r"STRIPE_", r"api\.stripe\.com"),
    "PayPal (payments)": (r".*paypal.*", r"PAYPAL_", r"api(?:-m)?\.(?:sandbox\.)?paypal\.com"),
    "Amazon Web Services": (r"boto3|aws-sdk.*|@aws-sdk/.*|aws/aws-sdk-php|.*/aws-sdk-go.*", r"AWS_|S3_", r"\.amazonaws\.com"),
    "Google Cloud": (r"google-cloud-.*|@google-cloud/.*", r"GCP_|GOOGLE_CLOUD_", r"storage\.googleapis\.com"),
    "Google Maps": (r".*google[-_]?maps.*", r"GOOGLE_MAPS?_", r"maps\.googleapis\.com"),
    "Microsoft Azure": (r"azure-.*|@azure/.*", r"AZURE_", r"\.azure\.com|\.core\.windows\.net"),
    "Firebase": (r"firebase.*|@firebase/.*|@react-native-firebase/.*|cloud_firestore", r"FIREBASE_", r"\.firebaseio\.com"),
    "Supabase": (r"supabase.*|@supabase/.*", r"SUPABASE_", r"\.supabase\.co"),
    "SendGrid (email)": (r"@sendgrid/.*|sendgrid.*", r"SENDGRID_", r"api\.sendgrid\.com"),
    "Mailgun (email)": (r".*mailgun.*", r"MAILGUN_", r"api\.(?:eu\.)?mailgun\.net"),
    "Postmark (email)": (r".*postmark.*", r"POSTMARK_", r"api\.postmarkapp\.com"),
    "Resend (email)": (r"resend", r"RESEND_", r"api\.resend\.com"),
    "Mailchimp (email)": (r".*mailchimp.*", r"MAILCHIMP_", r"api\.mailchimp\.com"),
    "An email server (SMTP)": (r"nodemailer", r"SMTP_|MAIL_HOST", r"smtp\.\w+\.com"),
    "Twilio (texts and calls)": (r"twilio.*|.*/twilio-go", r"TWILIO_", r"api\.twilio\.com"),
    "OpenAI": (r"openai|openai-php/.*", r"OPENAI_", r"api\.openai\.com"),
    "Anthropic (Claude)": (r"anthropic|@anthropic-ai/.*", r"ANTHROPIC_", r"api\.anthropic\.com"),
    "Auth0 (login)": (r".*auth0.*", r"AUTH0_", r"\.auth0\.com"),
    "Clerk (login)": (r"@clerk/.*", r"CLERK_", r"api\.clerk\.com"),
    "Sentry (error alerts)": (r"@sentry/.*|sentry.*", r"SENTRY_", r"\.sentry\.io"),
    "Algolia (search)": (r".*algolia.*", r"ALGOLIA_", r"\.algolia\.net"),
    "Cloudinary (images)": (r".*cloudinary.*", r"CLOUDINARY_", r"\.cloudinary\.com"),
    "HubSpot": (r".*hubspot.*", r"HUBSPOT_", r"api\.hubapi\.com"),
    "Salesforce": (r"jsforce|simple-salesforce", r"SALESFORCE_|SFDC_", r"\.salesforce\.com"),
    "Shopify": (r"@shopify/.*|shopify.*", r"SHOPIFY_", r"\.myshopify\.com"),
    "Slack": (r"@slack/.*|slack[-_]sdk", r"SLACK_", r"hooks\.slack\.com|slack\.com/api"),
    "Google Analytics": (r"react-ga.*", r"GA_|GOOGLE_ANALYTICS_", r"google-analytics\.com|googletagmanager\.com"),
    "A database": (r"pg|mysql2?|psycopg.*|mongodb|mongoose|prisma|@prisma/client|sqlalchemy", r"DATABASE_URL|DB_HOST|POSTGRES_|MYSQL_|MONGO\w*_",
                   r"\.mongodb\.net"),
    "Redis": (r"redis|ioredis|predis/predis", r"REDIS_", r"\.upstash\.io"),
}


def check_services(f):
    title, question = "Outside services named in the code", "Whose account is each one in, who pays for it, and what breaks if it stops?"
    in_code, in_examples, _ = settings(f)
    names = [n for n in sorted(in_code | in_examples) if not looks_like_a_key(n)]
    listed = {rel: packages(rel, f.texts[rel]) or [] for rel in filter(is_package_list, f.texts)}
    code = {rel: live_lines(text) for rel, text in f.texts.items() if is_code(rel)}
    notes = []
    for service, (package, prefix, address) in SERVICES.items():
        where = [rel for rel, deps in listed.items() if any(re.fullmatch(package, dep.lower()) for dep in deps)]
        where += [f"setting {n}" for n in names if re.match(rf"(?:NEXT_PUBLIC_|VITE_|REACT_APP_|EXPO_PUBLIC_)?(?:{prefix})", n)]
        where += [rel for rel, text in code.items() if re.search(address, text)]
        if where:
            notes.append(f"{service}: {some(where, 2)}")
    unread = [rel for rel in f.files if OTHER_LISTS.search(rel)]
    missed = [f"Not read: {some(unread, 3)}. There may be more services in there"] if unread else []
    missed += cut_code(f)
    status = FOUND if notes else UNKNOWN if missed else MISSING
    return Row(title, status, (notes or [f"None of the {len(SERVICES)} services this tool knows"]) + missed, question)


DEPLOY = re.compile(
    r"(?i)(?:^|/)(?:dockerfile(?:\.\w+)?|(?:docker-)?compose(?:\.[\w-]+)?\.ya?ml|vercel\.json|netlify\.toml|fly\.toml|render\.ya?ml|procfile|app\.yaml|"
    r"serverless\.ya?ml|chart\.ya?ml|kustomization\.ya?ml|capfile|deploy(?:-\w+)?\.(?:sh|php|ya?ml)|appspec\.ya?ml|wrangler\.(?:toml|jsonc?)|"
    r"railway\.(?:json|toml)|amplify\.yml|firebase\.json|cloudbuild\.ya?ml|fastfile|eas\.json|ecosystem\.config\.c?js|[\w-]+\.tf)$")


def check_deploy(f):
    found = [r for r in f.files if DEPLOY.search(r)]
    return Row("Deploy files", FOUND if found else MISSING, [some(found, 8) if found else "None that we know. Someone may be putting it live by hand"],
               "Please put one small change live while we watch. How do you undo it?")


def check_elsewhere(f):
    question = "Can you give us every other code repository and file store this project needs?"
    notes = []
    modules = len(re.findall(r"(?m)^[ \t]*url[ \t]*=", f.texts.get(".gitmodules", "")))
    if modules:
        notes.append(f"{plural(modules, 'linked repository', 'linked repositories')} (git submodules). You need access to each one")
    if any(re.search(r"(?m)^[^#\n]*filter=lfs", t) for r, t in f.texts.items() if base(r) == ".gitattributes"):
        notes.append("Some files are kept in Git LFS, a separate store. Your copy may hold only pointers to them")
    if f.nested_git:
        notes.append(f"{plural(f.nested_git, 'other git repository', 'other git repositories')} inside this folder. Run this tool on each one")
    return Row("Code or files kept somewhere else", FOUND if notes else MISSING, notes or ["No linked repositories or Git LFS"], question)


# ---------- What the git history shows ----------

class Git:
    """Runs git commands that only read. A project's own git settings can name programs to run, so those are switched off."""
    OFF = ["core.hooksPath=" + os.devnull, "core.fsmonitor=false", "core.pager=cat", "core.alternateRefsCommand=", "diff.external=",
           "log.showSignature=false", "log.mailmap=false", "log.showRoot=true", "diff.orderFile=" + os.devnull,
           "core.attributesFile=" + os.devnull, "core.excludesFile=" + os.devnull, "i18n.logOutputEncoding=UTF-8", "safe.bareRepository=explicit"]

    def __init__(self, root):
        # Only look in full paths. A "." in PATH would run a "git" from whatever folder you're in
        places = os.pathsep.join(p for p in os.environ.get("PATH", os.defpath).split(os.pathsep) if os.path.isabs(p))
        self.root, self.program = root, shutil.which("git", path=places)
        # Never run a "git" that came with the project
        if self.program and (not os.path.isabs(self.program) or Path(self.program).resolve().is_relative_to(root)):
            self.program = None
        self.env = {k: v for k, v in os.environ.items() if not k.upper().startswith("GIT_")}
        self.env["PATH"] = places
        self.env.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull, GIT_OPTIONAL_LOCKS="0", GIT_TERMINAL_PROMPT="0",
                        GIT_NO_LAZY_FETCH="1", GIT_ALLOW_PROTOCOL="none", GIT_PAGER="cat", GIT_NO_REPLACE_OBJECTS="1", GIT_GRAFT_FILE=os.devnull,
                        GIT_CEILING_DIRECTORIES=str(root.parent))

    def __call__(self, *args, send=None):
        """Output as text, or None if git failed, took too long or isn't there."""
        command = [self.program, "--no-pager", "-C", str(self.root)]
        for setting in self.OFF:
            command += ["-c", setting]
        feed = {"stdin": subprocess.DEVNULL} if send is None else {"input": send.encode("utf-8", "surrogateescape")}
        try:
            done = subprocess.run(command + list(args), env=self.env, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                  timeout=GIT_SECONDS, **feed)
        except (OSError, subprocess.TimeoutExpired):
            return None
        return done.stdout.decode("utf-8", "surrogateescape") if done.returncode == 0 else None


def leads_elsewhere(git_folder):
    """Why this .git folder can't be trusted to stay inside the project, or None.

    A crafted one can point git at another repository on your computer, and the report would then describe that one.
    """
    for name in ("commondir", "objects/info/alternates", "objects/info/http-alternates"):
        if os.path.lexists(git_folder / name):
            return "Its git folder points to another place on this computer"
    problems = []
    for folder, dirs, names in os.walk(git_folder, onerror=problems.append):
        if Path(folder) == git_folder:  # git never uses the hooks here, so links in there are harmless
            dirs[:] = [d for d in dirs if d != "hooks"]
        for name in dirs + names:
            try:
                mode = os.lstat(os.path.join(folder, name)).st_mode
            except OSError as error:
                problems.append(error)
                continue
            if stat.S_ISLNK(mode):
                return "Its git folder has links to other places in it"
            if not (stat.S_ISREG(mode) or stat.S_ISDIR(mode) or stat.S_ISSOCK(mode)):  # git's own file watcher uses a socket
                return "Its git folder has special files in it"
    if problems:
        return "Parts of its git folder can't be opened"
    for name in ("config", "config.worktree"):
        if (git_folder / name).exists():
            text = read_text(git_folder / name)
            if text is None or re.search(r"(?i)\[include|\bworktree[ \t]*=", text):
                return "Its git settings point to other files or folders"
    return None


def real_date(text):
    """Seconds since 1970, or None. Git gives 0 or nothing for a date it can't read."""
    return int(text) if re.fullmatch(r"[0-9]{1,11}", text) and int(text) > 0 else None


Change = namedtuple("Change", "when person files")


def read_changes(git):
    """Every change on the open branch, how many were by bots, and the files of each change with a broken date, which is left out.

    People become anonymous groups here, and nothing after this prints them. The first result is None when git failed.
    """
    mark = secrets.token_hex(16)  # random, so text in the history can't pretend to be a new change
    out = git("log", "--no-merges", "--no-renames", "--no-ext-diff", "--no-textconv", "--name-only", "-z",
              f"--format=tformat:%x00{mark}%x00%ct%x00%ae%x00%an%x00", "HEAD", "--")
    if out is None:
        return None, 0, []
    raw, bots, undated = [], 0, []
    for block in out.split(f"\0{mark}\0")[1:]:
        when, email, name, *files = block.split("\0")
        files = {p.lstrip("\n") for p in files} - {""}
        if real_date(when) is None:
            undated.append(files)
            continue
        if "[bot]" in name + email:
            bots += 1
            email = name = None
        raw.append((real_date(when), email and email.strip().lower(), name and " ".join(name.lower().split()), files))
    # The same email, or the same full name, counts as one person
    group = {}

    def key_of(email, name):
        return ("email", email) if email else ("name", name)

    def find(key):
        while group.setdefault(key, key) != key:
            key = group[key]
        return key

    for _, email, name, _ in raw:
        if name and " " in name:
            group[find(("name", name))] = find(key_of(email, name))
    return [Change(when, find(key_of(email, name)) if email or name else None, files) for when, email, name, files in raw], bots, undated


def age(seconds):
    days = int(max(0, seconds) // 86400)
    if days < 1:
        return "less than a day"
    if days < 60:
        return plural(days, "day")
    return plural(days // 30, "month") if days < 730 else plural(days // 365, "year")


def check_people(changes, bots, undated, now):
    title, question = "Who made the recent changes (counts only)", "Who else could fix this if the person who knows it best is away?"
    people = [c for c in changes if c.person]
    if not people:
        return Row(title, UNKNOWN if undated else MISSING, ["No changes made by people" + (" that have a date we can read" if undated else "")], question)
    newest = max(c.when for c in people)
    recent = [c for c in people if c.when > newest - YEAR]
    by_person, owners = Counter(c.person for c in recent), defaultdict(set)
    for c in recent:
        for path in c.files:
            owners[path].add(c.person)
    alone = Counter(next(iter(who)) for who in owners.values() if len(who) == 1)
    notes = [f"Newest change: {age(now - newest)} ago" if newest <= now + 86400
             else "The newest change is dated in the future, so treat these dates with care",
             f"In the 12 months before that: {plural(len(recent), 'change')} by {plural(len(by_person), 'person', 'people')}"]
    if len(by_person) > 1:
        notes.append(f"The busiest person made {by_person.most_common(1)[0][1]:,} of those {len(recent):,} changes")
        if alone:
            notes.append(f"{plural(len(owners), 'file')} changed. {alone.most_common(1)[0][1]:,} of them were changed by the same one person and nobody else")
    if bots:
        notes.append(f"{plural(bots, 'change')} by bots left out")
    notes.append("This counts changes, not effort or quality. Work that was squashed into one change is credited to one person")
    return Row(title, FOUND, notes, question)


def check_old_code(git, changes, undated, now):
    title, question = f"Code with no change for {OLD_CODE // YEAR} years", "Which parts are finished and stable, not used any more, or hard to change?"
    tree = git("ls-tree", "-r", "-z", "--name-only", "HEAD")
    if tree is None:
        return Row(title, UNKNOWN, ["Git couldn't list the files"], question)
    last = {}
    for c in changes:
        for path in c.files:
            last[path] = max(c.when, last.get(path, c.when))
    code = [p for p in tree.split("\0") if is_code(p) and not set(p.split("/")) & SKIP_DIRS]
    unclear = set(code) & set().union(*undated)  # we don't know when these last changed
    note = [f"We can't tell for {plural(len(unclear), 'file')}, because of broken dates"] if unclear else []
    old = sorted((p for p in code if p in last and p not in unclear and last[p] < now - OLD_CODE), key=last.get)
    if old:
        return Row(title, FOUND, [f"{len(old):,} of {plural(len(code), 'code file')}, oldest first: {some(old)}"] + note, question)
    if note:
        return Row(title, UNKNOWN, note, question)
    return Row(title, MISSING, [f"None of the {plural(len(code), 'code file')}"], question)


USUAL_MAIN = ("main", "master", "trunk", "develop")


def check_branches(git, now):
    title, question = "Branches that were never merged", "Is there unfinished or live work that isn't in the main branch?"
    out = git("for-each-ref", "--format=%(refname)%00%(committerdate:unix)%00%(symref)", "refs/heads", "refs/remotes")
    head = git("rev-parse", "--symbolic-full-name", "HEAD")
    if out is None or head is None:
        return Row(title, UNKNOWN, ["Git couldn't list the branches"], question)

    def short(ref):  # refs/heads/x and refs/remotes/origin/x are the same branch
        return ref.split("/", 2 if ref.startswith("refs/heads/") else 3)[-1]

    refs, main = {}, None
    for line in out.split("\n"):
        ref, when, target = (line.split("\0") + ["", ""])[:3]
        if target:
            main = short(target) if ref == "refs/remotes/origin/HEAD" else main
        elif ref:
            refs[ref] = real_date(when)
    names = {short(r) for r in refs}
    if main not in names:
        main = next((n for n in USUAL_MAIN if n in names), short(head.strip()))
    bases = [r for r in refs if short(r) == main]
    loose = git("for-each-ref", "--format=%(refname)", *[f"--no-merged={b}" for b in bases], "refs/heads", "refs/remotes") if bases else None
    if loose is None:
        return Row(title, UNKNOWN, ["Git couldn't compare the branches with a main branch"], question)
    newest = {}
    for ref in loose.split("\n"):
        if ref in refs:
            newest[short(ref)] = max(refs[ref] or 0, newest.get(short(ref), 0))
    shown = main if main in USUAL_MAIN else "the main branch"
    if not newest:
        return Row(title, MISSING, [f"{plural(len(names), 'branch', 'branches')} in this copy, nothing unmerged. Ask if there are others online"], question)
    old, undated = sum(0 < when < now - OLD_BRANCH for when in newest.values()), sum(when == 0 for when in newest.values())
    return Row(title, FOUND, [f"{len(newest)} of {plural(len(names), 'branch', 'branches')} in this copy not merged into {shown}. "
                              f"{old} of them had no change for 6 months" + (f", and {undated} had a broken date" if undated else ""),
                              "Work merged with 'squash' can show up here too. Branch names aren't printed, because they often include a person's name"],
               question)


def check_large(git):
    title, question = f"Files over {LARGE // 1_000_000} MB in git, now or in the past", "Were backups or customer data ever saved in git?"
    listed = git("rev-list", "--objects", "--single-worktree", "--all", "--")
    sizes = git("cat-file", "--batch-check=%(objecttype) %(objectsize) %(rest)", send=listed) if listed is not None else None
    tree = git("ls-tree", "-r", "-z", "--name-only", "HEAD")
    if sizes is None or tree is None:
        return Row(title, UNKNOWN, ["Some files in the history are missing or can't be read"], question)
    big, now_there = Counter(), set(tree.split("\0"))
    for line in sizes.split("\n"):
        kind, size, path = (line.split(" ", 2) + ["", "", ""])[:3]
        if kind == "blob" and int(size) > LARGE:
            big[path] = max(big[path], int(size))
    if not big:
        return Row(title, MISSING, ["None"], question)
    return Row(title, FOUND, [some(f"{path} ({size / 1_000_000:.0f} MB, {'still there' if path in now_there else 'only in the history or another branch'})"
                                   for path, size in big.most_common())], question)


def check_history(root, nested):
    git, now = Git(root), time.time()

    def cant(why):
        return [Row("Change history (git)", UNKNOWN, [why, "So we couldn't check people, old code, branches or large files"],
                    "Can we have the full code repository with its history, not just a copy of the files?")]

    if (root / ".git").is_symlink() or not (root / ".git").is_dir():
        if os.path.lexists(root / ".git"):
            return cant("This is a linked copy. Run the tool on the main copy of the repository")
        return cant("This folder has no git history of its own. " + (
            "There are git repositories inside it, so run the tool on each one" if nested else "If it's part of a bigger project, use the top folder"))
    problem = leads_elsewhere(root / ".git")  # before git opens anything
    if problem:
        return cant(problem + ". We didn't open it. Ask for a normal full copy, made with 'git clone'")
    if not git.program:
        return cant("Git isn't installed, or the only one found is inside this project")
    if git("rev-parse", "--git-dir") is None:
        return cant("Git wouldn't open this folder. It may be damaged, or belong to another user of this computer")
    if git("rev-parse", "--verify", "HEAD^{commit}") is None:
        return cant("The open branch has no changes saved in it")
    if (git("rev-parse", "--is-shallow-repository") or "").strip() != "false":
        return cant("This copy holds only the latest part of the history. Get a full copy and run it again")
    changes, bots, undated = read_changes(git)
    if changes is None:
        return cant("Git couldn't read the whole history in time, or part of it is missing")
    notes = [f"{plural(len(changes), 'change')} on the open branch. The first was {age(now - min(c.when for c in changes))} ago"] if changes else []
    if undated:
        notes.append(f"{plural(len(undated), 'change')} left out, because the date is missing or broken. "
                     "A new copy won't fix this. Ask a developer to look at the history")
    return [Row("Change history (git)", FOUND if changes else UNKNOWN, notes or ["Only merges on the open branch"],
                "Is this the full history, or was the project moved here from somewhere else?"),
            check_people(changes, bots, undated, now), check_old_code(git, changes, undated, now), check_branches(git, now), check_large(git)]


# ---------- Run and report ----------

def audit(root):
    root = Path(root).resolve()
    folder = read_folder(root)
    rows = [check_languages(folder), check_setup(folder), *check_lockfiles(folder), check_tests(folder), check_automation(folder),
            check_migrations(folder), check_settings(folder), check_services(folder), check_deploy(folder), check_elsewhere(folder)]
    if folder.unreadable:  # we can't say "not found" about files we couldn't open
        rows = [r._replace(status=UNKNOWN, details=r.details + ["Some files couldn't be opened"]) if r.status == MISSING else r for r in rows]
    return folder, rows + check_history(root, folder.nested_git)


def printable(text):
    """Hide emails, and characters that could change the screen."""
    text = re.sub(r"[^\s@/(),:]{1,64}@[^\s@/(),:]{1,200}", "[hidden]", text)
    return "".join(c if c.isprintable() else "?" for c in text)


def report(folder, rows):
    print(f"Looked at {plural(len(folder.files), 'file')} and opened {len(folder.texts):,}. Nothing was changed or sent anywhere.")
    for number, row in enumerate(rows, 1):
        print(f"\n{number}. {row.title}: {row.status.upper()}")
        for note in row.details:
            print(f"   - {printable(note)}")
        print(f"   Ask: {row.question}")
    totals = Counter(r.status for r in rows)
    print(f"\n{totals[FOUND]} found, {totals[MISSING]} not found, {totals[UNKNOWN]} couldn't check. This is a list of questions, not a score.")
    if folder.skipped:
        print("Not opened: " + ", ".join(f"{printable(k)} ({n})" for k, n in sorted(folder.skipped.items())))
    if folder.unreadable:
        print(f"Couldn't open: {printable(some(folder.unreadable))}")
    print("'Found' isn't always good, and 'not found' isn't always bad. Ask before you judge.")
    print("This can't see who owns your accounts, the live system, backups, bugs, or work that was never saved to git.")
    print("It doesn't check security. For that, see github.com/slashdevhq/ai-built-app-security-audit")


def main(argv=None):
    parser = argparse.ArgumentParser(description="Read-only look at a software project you are taking over.")
    parser.add_argument("folder", help="the top folder of the project")
    args = parser.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="backslashreplace")
    if not Path(args.folder).is_dir():
        print("That folder doesn't exist.", file=sys.stderr)
        return 2
    folder, rows = audit(args.folder)
    if not folder.files and not folder.unreadable:
        print("That folder has no files in it.", file=sys.stderr)
        return 2
    report(folder, rows)
    return 0


if __name__ == "__main__":
    sys.exit(main())
