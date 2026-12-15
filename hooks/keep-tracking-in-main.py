#!/usr/bin/env python3
"""PreToolUse on Edit|Write|Bash: plans and tracking files live in the main checkout.

.claude/generated is git-ignored: written inside a worktree, a plan is deleted with
it. Refuses the write and gives the path to use. In Bash, sees redirections, tee,
cp, mv, sed -i and touch; what it cannot see (a script that opens the file itself)
is caught by unsaved-tracking.sh when the worktree is removed.

Silent (exit 0) when it cannot judge, and in projects without praxis.json.
"""
import importlib.util
import json
import os
import re
import subprocess
import sys

MARK = "/.claude/generated/"
REDIRECTION = re.compile(r"(?:\d*|&)>>?\|?(.*)", re.S)
GATE = os.path.join(
    os.path.dirname(os.path.realpath(__file__)), "../skills/praxis-review/scripts/pre-review-gate.py"
)


def shell_parser():
    """The command splitter of the pre-review gate: quotes, heredocs and variables are already handled there."""
    sys.dont_write_bytecode = True
    spec = importlib.util.spec_from_file_location("pre_review_gate", GATE)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def written_paths(command, cwd):
    """Absolute paths a shell line writes to, as far as its text tells."""
    shell, variables = shell_parser(), {}
    for tokens in shell.segments(command.replace("\\\n", " ")):
        tokens = [shell.expand(token, variables) for token in tokens]
        while tokens and (tokens[0] in shell.WRAPPERS or shell.ASSIGNMENT.fullmatch(tokens[0])):
            name, equals, value = tokens[0].partition("=")
            if equals:
                variables[name] = value
            tokens = tokens[1:]
        if not tokens:
            continue
        targets = []
        for i, token in enumerate(tokens):
            redirection = REDIRECTION.fullmatch(token)
            if redirection:
                targets.append(redirection.group(1) or (tokens[i + 1] if i + 1 < len(tokens) else ""))
        program = os.path.basename(tokens[0])
        files = [token for token in tokens[1:] if not token.startswith("-") and not REDIRECTION.fullmatch(token)]
        if program == "cd" and files:
            target = os.path.normpath(os.path.join(cwd, os.path.expanduser(files[0])))
            cwd = target if os.path.isdir(target) else cwd
        elif program in ("tee", "touch") or (program == "sed" and any(t.startswith("-i") for t in tokens)):
            targets += files
        elif program in ("cp", "mv") and len(files) > 1:
            # A folder as destination: name the file that lands in it.
            last = files[-1]
            folder = last.endswith("/") or os.path.isdir(os.path.join(cwd, os.path.expanduser(last)))
            targets += [os.path.join(last, os.path.basename(f.rstrip("/"))) for f in files[:-1]] if folder else [last]
        for target in targets:
            if target:
                yield os.path.normpath(os.path.join(cwd, os.path.expanduser(target)))


def git(directory, *args):
    run = subprocess.run(["git", "-C", directory, "rev-parse", *args], capture_output=True, text=True)
    return run.stdout.strip() if run.returncode == 0 else None


def right_path(path):
    """(worktree name, path in the main checkout) when the path sits in a worktree, else None."""
    if MARK not in path:
        return None
    directory = os.path.dirname(path)
    while not os.path.isdir(directory):  # ends at "/", which exists
        directory = os.path.dirname(directory)
    common = git(directory, "--path-format=absolute", "--git-common-dir")
    if not common or git(directory, "--absolute-git-dir") == common:
        return None
    root = os.path.dirname(common)
    if not os.path.isfile(os.path.join(root, "praxis.json")):
        return None
    return os.path.basename(git(directory, "--show-toplevel")), root + MARK + path.rsplit(MARK, 1)[1]


def main():
    raw = sys.stdin.read()
    data = json.loads(raw)
    tool = data.get("tool_input") or {}
    if tool.get("file_path"):
        paths = [tool["file_path"]]
    else:
        command, cwd = tool.get("command") or "", data.get("cwd") or os.getcwd()
        if "generated" not in command and MARK not in cwd + "/":
            return
        try:
            paths = list(written_paths(command, cwd))
        except ValueError:  # quotes the splitter cannot pair
            return
    for path in paths:
        found = right_path(path)
        if found:
            print(
                f"BLOQUÉ (keep-tracking-in-main) : ce fichier serait supprimé avec le worktree {found[0]}.\n"
                f"  Écris-le dans le checkout principal : {found[1]}\n"
                "  S'il y existe déjà, lis cette version-là d'abord : la copie du worktree peut être ancienne.",
                file=sys.stderr,
            )
            sys.exit(2)


if __name__ == "__main__":
    main()
