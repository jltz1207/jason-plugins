"""What git knows about the notes: changes since a check, and newer versions on the main branch.

A vault without git, or without a remote, simply has nothing to report.
"""

import subprocess


def git(vault, *args, timeout=60):
    """Return the output, or None when the command fails."""
    command = ["git", "-C", str(vault), "-c", "core.quotepath=off", *args]
    try:
        done = subprocess.run(command, capture_output=True, text=True, encoding="utf-8", timeout=timeout)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return done.stdout if done.returncode == 0 else None


def files(output):
    return {name for name in (output or "").split("\0") if name}


def main_ref(vault):
    return (git(vault, "rev-parse", "--abbrev-ref", "origin/HEAD") or "origin/main").strip()


def newer_on_main(vault):
    """Files that the remote main branch changed and this checkout does not have yet."""
    return files(git(vault, "diff", "--name-only", "--relative", "-z", f"HEAD...{main_ref(vault)}"))


def fetch_main(vault):
    """Update what is known about the remote main branch; the checkout itself is not touched."""
    return git(vault, "fetch", "--quiet", "origin", main_ref(vault).removeprefix("origin/")) is not None


def head(vault):
    return (git(vault, "rev-parse", "HEAD") or "").strip()


def not_ignored(vault):
    """Tracked and new files that git does not ignore, or None without git."""
    listed = git(vault, "ls-files", "--cached", "--others", "--exclude-standard", "-z")
    return None if listed is None else files(listed)


def changed_since(vault, commit):
    """Files changed after `commit`, uncommitted ones included, or None if the commit is unknown here."""
    tracked = git(vault, "diff", "--name-only", "--relative", "-z", commit, "--")
    if tracked is None:
        return None
    return files(tracked) | files(git(vault, "ls-files", "--others", "--exclude-standard", "-z"))
