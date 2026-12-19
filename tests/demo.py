#!/usr/bin/env python3
"""Shows the tool working on the sample project, with a made-up change history:

    python3 tests/demo.py new-folder

The history isn't in this repo. This copies sample-project into the new folder,
writes the history there and runs handover.py on it. The folder must not exist
yet, and it's left in place so you can look around.
"""
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(REPO))
import handover  # noqa: E402

DAY = 86400
A, B, C = ("Demo Person A", "a@example.com"), ("Demo Person B", "b@example.com"), ("Demo Person C", "c@example.com")
BOT = ("demo-updates[bot]", "bot@example.com")


def git(folder, *args, who=A, days_ago=0, send=None):
    """Run git in a test folder, with a made-up author and date, and none of your own git settings."""
    when = f"{int(time.time()) - days_ago * DAY - 3600} +0000"
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.update(GIT_AUTHOR_NAME=who[0], GIT_AUTHOR_EMAIL=who[1], GIT_COMMITTER_NAME=who[0], GIT_COMMITTER_EMAIL=who[1],
               GIT_AUTHOR_DATE=when, GIT_COMMITTER_DATE=when, GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1")
    return subprocess.run(["git", "-C", str(folder), *args], env=env, input=send or b"", capture_output=True, check=True).stdout.decode().strip()


def save(folder, who=A, days_ago=0, paths=(), message="Demo change"):
    """Commit some paths, or only what is already staged."""
    if paths:
        git(folder, "add", "--", *paths)
    git(folder, "commit", "-q", "--allow-empty", "-m", message, who=who, days_ago=days_ago)


def branch(folder, name, start="HEAD", who=A, days_ago=0, ref="refs/heads/"):
    """Add a branch with one change of its own, without opening it."""
    change = git(folder, "commit-tree", f"{start}^{{tree}}", "-p", start, "-m", "Demo work", who=who, days_ago=days_ago)
    git(folder, "update-ref", ref + name, change)


def large_file_in_the_past(folder, path, size, days_ago):
    """Add a file to the history and take it out one change later. It's never written to the folder."""
    blob = git(folder, "hash-object", "-w", "--stdin", send=b"0" * size)
    git(folder, "update-index", "--add", "--cacheinfo", f"100644,{blob},{path}")
    save(folder, days_ago=days_ago)
    git(folder, "update-index", "--force-remove", path)
    save(folder, days_ago=days_ago - 1)


def build_sample(folder):
    """Copy the sample to a new folder and give it four years of made-up history."""
    shutil.copytree(REPO / "sample-project", folder)
    git(folder, "init", "-q", "-b", "main")
    save(folder, A, 1500, ["README.md", "web/src/old-export.js", "db/migrations/001_bookings.sql"])
    large_file_in_the_past(folder, "exports/old-backup.sql", 7_000_000, 900)
    save(folder, A, 300, ["web/src/server.js", "web/src/price.js", "web/package.json", "web/package-lock.json"])
    save(folder, A, 250, ["web/src/payments.js", "db/migrations/002_paid.sql"])
    save(folder, A, 240, ["web/src/email.js", ".env.example"])
    save(folder, B, 200, ["web/test"])
    branch(folder, "deposits", who=B, days_ago=190)
    save(folder, C, 150, ["reports"])
    save(folder, A, 120, [".github", "web/Dockerfile"])
    save(folder, BOT, 100)
    branch(folder, "new-calendar", who=A, days_ago=95)
    return folder


if __name__ == "__main__":
    if len(sys.argv) != 2 or os.path.lexists(sys.argv[1]):
        sys.exit("Give the name of a new folder: python3 tests/demo.py new-folder")
    sys.exit(handover.main([str(build_sample(Path(sys.argv[1])))]))
