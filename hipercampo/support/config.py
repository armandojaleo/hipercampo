"""Shared configuration: where the memory lives."""

import os
import sys
import time
from contextlib import contextmanager


def default_db() -> str:
    """Database path if HIPERCAMPO_DB isn't set.

    - In Docker (if /data exists, usually a volume): /data/hipercampo.db
    - Locally: ~/.hipercampo/hipercampo.db  (predictable and easy to back up)
    """
    # The /data branch is for Linux containers (Docker). On Windows "/data"
    # would accidentally resolve to <drive>:\data, so it's required to be POSIX.
    if os.name == "posix" and os.path.isdir("/data"):
        return "/data/hipercampo.db"
    return os.path.join(os.path.expanduser("~"), ".hipercampo", "hipercampo.db")


def db_path() -> str:
    """The effective path: HIPERCAMPO_DB if set, otherwise the default."""
    return os.environ.get("HIPERCAMPO_DB", default_db())


def _paused_projects_file() -> str:
    """The registry of PAUSED project directories, next to the database.

    A single DB is normally shared by every project (see the opt-in registry
    below), so pause has to be scoped by directory just like enable/disable
    is — otherwise pausing recording in one project's viewer would silently
    pause every other project sharing that DB too."""
    return os.path.join(os.path.dirname(os.path.abspath(db_path())) or ".",
                        "hipercampo.paused_projects")


class RegistryUnreadable(OSError):
    """The registry exists but could not be read. Never the same as missing."""


def _read_registry(path: str) -> list[str] | None:
    """Entries of a registry file; None if it does not exist.

    Any OTHER failure raises RegistryUnreadable: treating a file that is held
    by an antivirus, or has the wrong permissions, as "never configured" made
    every project count as enabled and none as paused. A line in another
    encoding (PowerShell 5.1 writes ANSI) is decoded with replacement instead
    of crashing the hook on every prompt; it just won't match a project."""
    try:
        with open(path, "rb") as f:
            raw = f.read()
    except FileNotFoundError:
        return None
    except OSError as e:
        raise RegistryUnreadable(f"cannot read {path}: {e}") from e
    text = raw.decode("utf-8-sig", errors="replace")
    return [ln.strip() for ln in text.splitlines() if ln.strip() and not ln.startswith("#")]


@contextmanager
def _locked(path: str):
    """Exclusive lock for a read-modify-write of `path` across processes.
    Without it, twelve concurrent `enable` calls kept as few as ten entries."""
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    fd = os.open(path + ".lock", os.O_RDWR | os.O_CREAT, 0o600)
    try:
        if sys.platform == "win32":
            import msvcrt
            deadline = time.monotonic() + 10
            while True:
                try:
                    msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)
                    break
                except OSError:
                    if time.monotonic() > deadline:
                        raise
                    time.sleep(0.01)
        else:
            import fcntl
            fcntl.flock(fd, fcntl.LOCK_EX)
        yield
    finally:
        try:
            if sys.platform == "win32":
                import msvcrt
                os.lseek(fd, 0, os.SEEK_SET)
                msvcrt.locking(fd, msvcrt.LK_UNLCK, 1)
        except OSError:
            pass
        os.close(fd)


def _write_registry(path: str, header: str, entries: list[str]) -> None:
    """Whole file or nothing. Truncating in place let a concurrent reader see an
    empty registry: a paused project read as 'not paused' ~10% of the time."""
    tmp = f"{path}.{os.getpid()}.tmp"
    with open(tmp, "w", encoding="utf-8", newline="\n") as f:
        f.write(header)
        for e in entries:
            f.write(e + "\n")
    try:
        for attempt in range(50):          # Windows refuses while a reader has it open
            try:
                os.replace(tmp, path)
                return
            except PermissionError:
                if attempt == 49:
                    raise
                time.sleep(0.01)
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)


def _update_registry(path: str, header: str, entry: str, on: bool) -> None:
    with _locked(path):
        entries = [e for e in (_read_registry(path) or []) if e != entry]
        if on:
            entries.append(entry)
        _write_registry(path, header, entries)


# The project this process is acting for, when it is not the cwd. The hook is
# told its project in the payload; without this, the gate used the payload's
# directory and every write inside asked about the hook process's own cwd.
_CURRENT_PROJECT: str | None = None


def set_current_project(path: str | None) -> None:
    """Make `path` the default project for paused()/project_enabled() (None
    goes back to the cwd)."""
    global _CURRENT_PROJECT
    _CURRENT_PROJECT = path or None


def _here(path: str | None) -> str:
    return path or _CURRENT_PROJECT or os.getcwd()


def paused_projects() -> list[str]:
    """The directories currently PAUSED, or [] if none. Raises
    RegistryUnreadable if the file exists but cannot be read."""
    return _read_registry(_paused_projects_file()) or []


def paused(path: str | None = None) -> bool:
    """Is THIS project's memory PAUSED ('do not record' mode)? Checked on
    every write, for `path` (default: the caller's cwd — the project
    directory, since the MCP server and the CLI are both launched there).

    Two sources, both valid and checked LIVE (never cached), so the viewer
    can flip the mode on/off without restarting the MCP server or the hook:
      - the HIPERCAMPO_PAUSED=1 variable (a session that starts paused), and
      - a per-project registry file next to the .db (the switch the viewer
        toggles), scoped by directory for the same reason `project_enabled`
        is: one DB, several projects, only the path tells them apart.
    While active, no new memories are recorded and existing ones aren't
    reinforced; READING keeps working. Nothing is deleted: it just stops writing.
    """
    if os.environ.get("HIPERCAMPO_PAUSED", "") not in ("", "0", "false", "False"):
        return True
    try:
        return _normalise(_here(path)) in paused_projects()
    except RegistryUnreadable:
        return True              # cannot tell: not recording is the safe side


def set_paused(on: bool, path: str | None = None) -> bool:
    """Turns the pause on or off for `path` (default: cwd) by adding or
    removing it from the registry. Returns the resulting state for that
    project. The environment variable, if set, overrides this."""
    try:
        _update_registry(_paused_projects_file(),
                         "# Projects where hipercampo is paused ('do not record' mode).\n"
                         "# Managed by the viewer and by `hipercampo pause`/`resume`.\n",
                         _normalise(_here(path)), on)
    except OSError:
        pass                     # the state read back below says what really holds
    return paused(path)


def _budget_file() -> str:
    """File holding the hook's token budget, next to the database.
    Persisting it here (not just in an environment variable) lets the viewer
    adjust it and the HOOK honor it on the next turn, without touching
    configs by hand."""
    return os.path.join(os.path.dirname(os.path.abspath(db_path())) or ".",
                        "hipercampo.budget")


def hook_budget_persisted() -> int | None:
    """The budget saved to file, or None if never set (use the factory
    default). The HIPERCAMPO_HOOK_BUDGET variable, if set, overrides this."""
    try:
        with open(_budget_file(), encoding="utf-8") as f:
            return max(0, int(f.read().strip()))
    except (OSError, ValueError):
        return None


def set_hook_budget(tokens: int | None) -> None:
    """Sets (or clears, with None) the hook's budget. Read LIVE: the next
    hook already uses the new value, nothing needs restarting."""
    flag = _budget_file()
    try:
        if tokens is None:
            if os.path.isfile(flag):
                os.remove(flag)
        else:
            os.makedirs(os.path.dirname(flag) or ".", exist_ok=True)
            with open(flag, "w", encoding="utf-8") as f:
                f.write(str(max(0, int(tokens))))
    except OSError:
        pass


# --- per-project activation (opt-in) ----------------------------------------
# hipercampo must not switch itself on in a project nobody asked it to. The same
# rule policy.py already applies to writes ("nothing enters memory without
# intent"), one level up: being present in a project is also a decision.
#
# The project is identified by its DIRECTORY, not by its namespace. That is not a
# preference, it is forced: a server registered at user scope carries a single
# HIPERCAMPO_NAMESPACE, so every project without its own `.mcp.json` shares it.
# The namespace cannot tell two projects apart; the path can.
#
# The registry lives next to the database rather than as a marker file inside each
# project: hipercampo should not litter repositories that are not its own, and one
# central list is what lets the viewer show "where is this active" and toggle it.
# It is read HOT on every call, like `paused()`, so the viewer changes take effect
# without restarting the MCP server.

def _projects_file() -> str:
    return os.path.join(os.path.dirname(os.path.abspath(db_path())) or ".",
                        "hipercampo.projects")


def _normalise(path: str) -> str:
    r"""One canonical spelling per directory, so C:\Proj and c:/proj/ are one entry."""
    return os.path.normcase(os.path.abspath(os.path.expanduser(path or ".")))


def enabled_projects() -> list[str] | None:
    """The directories where hipercampo is active, or None if never configured.

    None is NOT an empty list, and the difference is the whole migration story:
    `None` means the user has not adopted opt-in yet (see `project_enabled`).
    Raises RegistryUnreadable if the file exists but cannot be read."""
    return _read_registry(_projects_file())


def set_project_enabled(path: str, on: bool) -> bool:
    """Add or remove a project from the registry. Returns the resulting state.

    Writing the registry for the first time is what ADOPTS opt-in: from then on,
    anything not listed is off."""
    entry = _normalise(path)
    try:
        _update_registry(_projects_file(),
                         "# Projects where hipercampo is active. Managed by the viewer\n"
                         "# and by `hipercampo enable` / `hipercampo disable`.\n",
                         entry, on)
    except OSError:
        pass
    # What is ON DISK, not what was asked: `disable` used to print
    # "enabled": false while the write had failed and the project stayed on.
    try:
        return entry in (enabled_projects() or [])
    except RegistryUnreadable:
        return False


def project_enabled(path: str | None = None) -> bool:
    """Is hipercampo active for this project directory?

    Three cases, and the middle one is what keeps an upgrade from silently
    switching off a setup that works today:

      registry exists            -> listed = on, unlisted = OFF (the opt-in model)
      no registry, memory exists -> ON. The user has been using hipercampo since
                                    before opt-in existed; turning their memory off
                                    on upgrade, with no error to explain it, would
                                    be exactly the silent failure this project keeps
                                    getting bitten by. `hipercampo status` reports
                                    that opt-in is available but not adopted.
      no registry, no memory     -> OFF. A fresh install starts opted out, which is
                                    the point: you add hipercampo to a project on
                                    purpose.
    """
    if os.environ.get("HIPERCAMPO_FORCE_ENABLED") == "1":
        return True                       # escape hatch for CI and embedded use
    try:
        registry = enabled_projects()
    except RegistryUnreadable:
        return False             # cannot tell: staying quiet is the safe side
    if registry is not None:
        return _normalise(_here(path)) in registry
    return _has_existing_memory()


def _has_existing_memory() -> bool:
    """Does the database already hold memories? Cheap and failure-tolerant: if it
    cannot be answered, assume yes, because the costly mistake here is switching
    someone's memory off, not leaving it on."""
    import sqlite3
    path = db_path()
    if not os.path.exists(path):
        return False
    try:
        con = sqlite3.connect(f"file:{path}?mode=ro", uri=True, timeout=2.0)
        try:
            return con.execute("SELECT 1 FROM memories LIMIT 1").fetchone() is not None
        finally:
            con.close()
    except sqlite3.Error:
        return True


def opt_in_adopted() -> bool:
    """Whether the registry exists at all (for `status` to report honestly)."""
    try:
        return enabled_projects() is not None
    except RegistryUnreadable:
        return True                       # it exists; it just can't be read
