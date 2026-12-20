"""Copy RuneLite screenshots into one private GitHub repository per account.

Run with Python 3.11+ after installing and signing in to GitHub CLI (`gh`).
The script can be rerun to copy and commit new screenshots.
"""

import argparse
import json
import re
import shutil
import subprocess
import tempfile
from pathlib import Path


SOURCE = Path.home() / ".runelite" / "screenshots"
DESTINATION = Path.home() / "Projects" / "RuneLiteScreenshots"
GITHUB_OWNER = "MeJosh"
REPO_PREFIX = "runelite-screenshots-"
MAX_BATCH_BYTES = 1_200_000_000  # Stay below GitHub's 2 GiB push limit.


def run(*args: str, cwd: Path | None = None, capture: bool = False) -> subprocess.CompletedProcess[str]:
    return subprocess.run(args, cwd=cwd, check=True, text=True,
                          capture_output=capture)


def repo_name(account: str) -> str:
    return REPO_PREFIX + re.sub(r"[^a-z0-9]+", "-", account.lower()).strip("-")


def ensure_private_remote(name: str, local_repo: Path) -> None:
    full_name = f"{GITHUB_OWNER}/{name}"
    result = subprocess.run(["gh", "repo", "view", full_name, "--json", "visibility"],
                            text=True, capture_output=True)
    if result.returncode == 0:
        if json.loads(result.stdout)["visibility"] != "PRIVATE":
            raise RuntimeError(f"Refusing to upload screenshots to non-private repo {full_name}")
    else:
        run("gh", "repo", "create", full_name, "--private",
            "--description", f"RuneLite screenshots for {local_repo.name}")
        result = run("gh", "repo", "view", full_name, "--json", "visibility", capture=True)
        if json.loads(result.stdout)["visibility"] != "PRIVATE":
            raise RuntimeError(f"Repo {full_name} was not created as private")

    remote = f"https://github.com/{full_name}.git"
    existing = subprocess.run(["git", "remote", "get-url", "origin"],
                              cwd=local_repo, text=True, capture_output=True)
    if existing.returncode == 0:
        if existing.stdout.strip() != remote:
            raise RuntimeError(f"Unexpected origin for {local_repo}: {existing.stdout.strip()}")
    else:
        run("git", "remote", "add", "origin", remote, cwd=local_repo)


def batches(files: list[Path], root: Path) -> list[list[Path]]:
    result: list[list[Path]] = []
    current: list[Path] = []
    size = 0
    for path in files:
        file_size = (root / path).stat().st_size
        if current and size + file_size > MAX_BATCH_BYTES:
            result.append(current)
            current, size = [], 0
        current.append(path)
        size += file_size
    if current:
        result.append(current)
    return result


def stage_paths(repo: Path, paths: list[Path]) -> None:
    with tempfile.NamedTemporaryFile(dir=DESTINATION, prefix="paths-", suffix=".txt",
                                     delete=False) as handle:
        pathspec = Path(handle.name)
        handle.write(b"".join(path.as_posix().encode("utf-8") + b"\0" for path in paths))
    try:
        run("git", "add", "-A", f"--pathspec-from-file={pathspec}",
            "--pathspec-file-nul", cwd=repo)
    finally:
        pathspec.unlink()


def sync_account(account_dir: Path) -> None:
    name = repo_name(account_dir.name)
    local_repo = DESTINATION / name
    local_repo.mkdir(parents=True, exist_ok=True)
    source_files = sorted(path for path in account_dir.rglob("*") if path.is_file())
    print(f"{account_dir.name}: copying {len(source_files)} screenshots", flush=True)
    copied = 0
    for source in source_files:
        relative = source.relative_to(account_dir)
        target = local_repo / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        if not target.exists() or target.stat().st_size != source.stat().st_size or target.stat().st_mtime_ns != source.stat().st_mtime_ns:
            shutil.copy2(source, target)
            copied += 1
    print(f"{account_dir.name}: copied {copied} new or changed files", flush=True)

    readme = local_repo / "README.md"
    if not readme.exists():
        readme.write_text(f"# {account_dir.name} RuneLite screenshots\n\nPrivate archive of screenshots from this RuneLite account.\n",
                          encoding="utf-8")
    if not (local_repo / ".git").exists():
        run("git", "init", "-b", "main", cwd=local_repo)
    ensure_private_remote(name, local_repo)

    if subprocess.run(["git", "rev-parse", "--verify", "HEAD"], cwd=local_repo,
                      stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode == 0:
        run("git", "push", "-u", "origin", "main", cwd=local_repo)

    relative_files = [path.relative_to(account_dir) for path in source_files]
    chunks = batches(relative_files, local_repo)
    for index, chunk in enumerate(chunks, start=1):
        stage_paths(local_repo, ([Path("README.md")] if index == 1 else []) + chunk)
        changed = subprocess.run(["git", "diff", "--cached", "--quiet"], cwd=local_repo)
        if changed.returncode == 0:
            continue
        if changed.returncode != 1:
            raise RuntimeError(f"Could not inspect staged files in {local_repo}")
        run("git", "commit", "--quiet", "-m", f"Sync RuneLite screenshots ({index}/{len(chunks)})", cwd=local_repo)
        print(f"{account_dir.name}: pushing batch {index}/{len(chunks)}", flush=True)
        run("git", "push", "-u", "origin", "main", cwd=local_repo)
    print(f"{account_dir.name}: complete — https://github.com/{GITHUB_OWNER}/{name}", flush=True)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--only", metavar="ACCOUNT", help="Sync one RuneLite account folder")
    args = parser.parse_args()
    if not SOURCE.is_dir():
        raise SystemExit(f"RuneLite screenshot folder not found: {SOURCE}")
    DESTINATION.mkdir(parents=True, exist_ok=True)
    accounts = sorted(path for path in SOURCE.iterdir() if path.is_dir())
    if args.only:
        accounts = [path for path in accounts if path.name == args.only]
        if not accounts:
            raise SystemExit(f"RuneLite account folder not found: {args.only}")
    names = [repo_name(path.name) for path in accounts]
    if len(names) != len(set(names)):
        raise SystemExit("Two account folders would create the same repository name")
    for account in accounts:
        sync_account(account)


if __name__ == "__main__":
    main()
