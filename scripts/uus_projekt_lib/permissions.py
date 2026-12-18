"""Permission, symlink, ownership and git-tracking checks. All checks fail closed."""
import errno
import os
import stat
import subprocess


class SecurityError(Exception):
    """A security precondition failed; the message is safe to print (no secret values)."""


def _verify_stat(info, path, mode, want_dir):
    if stat.S_ISLNK(info.st_mode):
        raise SecurityError(f"Sümbolviide pole lubatud: {path}")
    if want_dir and not stat.S_ISDIR(info.st_mode):
        raise SecurityError(f"Pole kataloog: {path}")
    if not want_dir and not stat.S_ISREG(info.st_mode):
        raise SecurityError(f"Pole tavaline fail: {path}")
    if info.st_uid != os.getuid():
        raise SecurityError(f"Omanik pole praegune kasutaja: {path}")
    extra = stat.S_IMODE(info.st_mode) & ~mode
    if extra:
        raise SecurityError(f"Liiga laiad õigused ({oct(stat.S_IMODE(info.st_mode))}), nõutud {oct(mode)}: {path}")


def _lstat(path):
    try:
        return os.lstat(path)
    except FileNotFoundError:
        raise SecurityError(f"Puudub: {path}") from None


def check_file(path, mode=0o600):
    """File must exist, be a regular file (not a symlink), owned by us and have no extra permission bits."""
    _verify_stat(_lstat(path), path, mode, want_dir=False)


def check_dir(path, mode=0o700):
    """Directory must exist, not be a symlink, be owned by us and have no extra permission bits."""
    _verify_stat(_lstat(path), path, mode, want_dir=True)


def read_private_text(path, mode=0o600):
    """Read a private file safely: open without following symlinks, then verify the opened descriptor."""
    try:
        descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    except FileNotFoundError:
        raise SecurityError(f"Puudub: {path}") from None
    except OSError as error:
        if error.errno == errno.ELOOP:
            raise SecurityError(f"Sümbolviide pole lubatud: {path}") from None
        raise SecurityError(f"Faili ei saa avada: {path}") from None
    try:
        _verify_stat(os.fstat(descriptor), path, mode, want_dir=False)
    except BaseException:
        os.close(descriptor)
        raise
    with os.fdopen(descriptor, "r", encoding="utf-8") as handle:
        return handle.read()


def write_private_file(path, data, mode=0o600):
    """Atomically write data to a new private file (temp file with the final mode, then rename)."""
    temp = f"{path}.tmp-{os.getpid()}"
    descriptor = os.open(temp, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, mode)
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
            handle.write(data)
        os.chmod(temp, mode)
        os.replace(temp, path)
    except BaseException:
        try:
            os.unlink(temp)
        except FileNotFoundError:
            pass
        raise


def write_private_file_replace(path, data, mode=0o600):
    """Write a private file that may already exist (a symlink at the path is refused)."""
    if os.path.islink(path):
        raise SecurityError(f"Sümbolviide pole lubatud: {path}")
    write_private_file(path, data, mode)


def make_private_dir(path, mode=0o700):
    """Create the directory (and missing parents), refuse a symlink at the final component, force and verify the mode."""
    try:
        if stat.S_ISLNK(os.lstat(path).st_mode):
            raise SecurityError(f"Sümbolviide pole lubatud: {path}")
    except FileNotFoundError:
        pass
    os.makedirs(path, mode=mode, exist_ok=True)
    os.chmod(path, mode)
    check_dir(path, mode)


def _git_env():
    """Environment for git: fixed locale (messages are parsed) and no inherited GIT_* variables (GIT_DIR etc.)."""
    env = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
    env.update({"LC_ALL": "C", "LANG": "C"})
    return env


git_env = _git_env


def _git(repo_dir, *args):
    """Run git with a fixed locale (messages are parsed) and turn a missing git into a SecurityError."""
    try:
        return subprocess.run(
            ["git", "-C", repo_dir, *args],
            capture_output=True, text=True, check=False,
            env=_git_env(),
        )
    except FileNotFoundError:
        raise SecurityError("git pole paigaldatud") from None


def _has_git_entry(folder):
    """True when the folder or any parent has a .git entry (git then refuses it instead of ignoring it)."""
    current = os.path.abspath(folder)
    while True:
        if os.path.lexists(os.path.join(current, ".git")):
            return True
        parent = os.path.dirname(current)
        if parent == current:
            return False
        current = parent


def git_repo_state(folder):
    """'repo' inside a work tree, 'none' when the folder is clearly not a git repository; anything else raises."""
    result = _git(folder, "rev-parse", "--is-inside-work-tree")
    if result.returncode == 0:
        return "repo" if result.stdout.strip() == "true" else "none"
    if result.returncode == 128 and "not a git repository" in result.stderr.lower():
        if _has_git_entry(folder):
            raise SecurityError("git ei tunnista olemasolevat .git kataloogi (rikutud)")
        return "none"
    raise SecurityError("git ei suutnud kausta olekut lugeda (rikutud .git või turvalisuspiirang)")


def is_tracked(repo_dir, relative_path):
    """True when git tracks the file; fails closed (raises) when git cannot answer."""
    result = _git(repo_dir, "ls-files", "--", relative_path)
    if result.returncode != 0:
        raise SecurityError("git ei suutnud vastata, kas fail on jälgitav")
    return bool(result.stdout.strip())


def is_ignored(repo_dir, relative_path):
    """True when git ignores the path; fails closed (raises) when git cannot answer."""
    result = _git(repo_dir, "check-ignore", "--quiet", "--", relative_path)
    if result.returncode == 0:
        return True
    if result.returncode == 1:
        return False
    raise SecurityError("git ei suutnud vastata, kas fail on ignoreeritud")


def ensure_gitignore(repo_dir, line):
    """Idempotently add a line to .gitignore; returns True when the file changed."""
    path = os.path.join(repo_dir, ".gitignore")
    existing = ""
    if os.path.exists(path):
        with open(path, encoding="utf-8") as handle:
            existing = handle.read()
        if line in existing.splitlines():
            return False
    separator = "" if not existing or existing.endswith("\n") else "\n"
    with open(path, "a", encoding="utf-8") as handle:
        handle.write(f"{separator}{line}\n")
    return True
