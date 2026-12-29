"""Claude Code PreToolUse hook: ask before risky git commands.

Asks (permissionDecision "ask") on force push, a push that updates or deletes
a protected branch, `git reset --hard`, and `git branch -D`. Every other
command passes silently: ordinary pushes are authorised by
rules/auto-commit-push-mr.md.
"""

import json
import os
import re
import shlex
import subprocess
import sys

PROTECTED_BRANCHES = {"main", "master", "AB_Bank", "LoRa_Collision",
                      "LoRa_Security", "Auto_Update"}
GIT_OPTIONS_WITH_VALUE = {"-C", "-c", "--git-dir", "--work-tree", "--namespace"}
PUSH_OPTIONS_WITH_VALUE = {"-o", "--push-option", "--repo", "--receive-pack", "--exec"}
PUSH_FORCE_OPTIONS = {"--force", "--force-with-lease"}
PUSH_EVERY_BRANCH_OPTIONS = {"--all", "--mirror", "--branches"}
PUSH_DELETE_OPTIONS = {"-d", "--delete"}
BRANCH_LOOKUP_TIMEOUT_S = 5
SEGMENT_OPERATORS = {"&&", "||", ";", "|", "&"}
HEADS_PREFIX = "refs/heads/"


def _split_segments(command):
    # Newlines separate commands like ';' does; shlex would read them as spaces.
    lexer = shlex.shlex(command.replace("\n", ";"), posix=True, punctuation_chars=True)
    lexer.whitespace_split = True
    segment = []
    for token in lexer:
        if token in SEGMENT_OPERATORS:
            yield segment
            segment = []
        else:
            segment.append(token)
    yield segment


def _tokens(command):
    try:
        return list(_split_segments(command))
    except ValueError:
        return [command.split()]


def _msys_to_windows(path):
    # Git Bash writes D:\x as /d/x; Windows git.exe does not translate it.
    return re.sub(r"^/([a-zA-Z])/", r"\1:/", path)


def _parse_git(args, directory):
    """Return (subcommand, its args, directory) or None when not a git call."""
    if not args or os.path.basename(args[0]).lower() not in ("git", "git.exe"):
        return None

    position = 1
    while position < len(args) and args[position].startswith("-"):
        option = args[position]
        if option == "-C" and position + 1 < len(args):
            directory = os.path.join(directory, _msys_to_windows(args[position + 1]))
        has_separate_value = option in GIT_OPTIONS_WITH_VALUE
        position += 2 if has_separate_value else 1

    if position >= len(args):
        return None

    return args[position], args[position + 1:], directory


def _is_short_cluster_with(flag_letter, option):
    return re.fullmatch(r"-[a-zA-Z]+", option) is not None and flag_letter in option


def _branch_name(ref):
    return ref[len(HEADS_PREFIX):] if ref.startswith(HEADS_PREFIX) else ref


def _push_risk(args, directory, branch_of):
    positionals = []
    deleting = False
    skip_next = False
    for arg in args:
        if skip_next:
            skip_next = False
            continue

        option = arg.split("=", 1)[0]
        if option in PUSH_OPTIONS_WITH_VALUE and "=" not in arg:
            skip_next = True
        elif option in PUSH_FORCE_OPTIONS or _is_short_cluster_with("f", arg):
            return f"force push: {arg}"
        elif option in PUSH_EVERY_BRANCH_OPTIONS:
            return f"{arg} pushes every branch, protected ones included"
        elif option in PUSH_DELETE_OPTIONS:
            deleting = True
        elif not arg.startswith("-"):
            positionals.append(arg)

    refspecs = positionals[1:]
    if not refspecs:
        refspecs = ["HEAD"]

    for refspec in refspecs:
        if refspec.startswith("+"):
            return f"force push: refspec {refspec}"

        destination = refspec.split(":", 1)[-1]
        if destination == "HEAD":
            destination = branch_of(directory)
            if destination is None:
                return "cannot tell which branch this push updates"

        if _branch_name(destination) in PROTECTED_BRANCHES:
            action = "deletes" if deleting else "pushes directly to"
            return f"{action} protected branch {_branch_name(destination)}"

    return None


def _reset_risk(args):
    return "git reset --hard discards uncommitted work" if "--hard" in args else None


def _branch_risk(args):
    force_deletes = any(arg == "-D" or _is_short_cluster_with("D", arg) for arg in args)
    deletes = any(arg in ("-d", "--delete") for arg in args)
    forced = any(arg in ("-f", "--force") for arg in args)
    if force_deletes or (deletes and forced):
        return "git branch -D deletes a branch even when it is not merged"

    return None


def _subcommand_risk(subcommand, args, directory, branch_of):
    if subcommand == "push":
        return _push_risk(args, directory, branch_of)

    if subcommand == "reset":
        return _reset_risk(args)

    if subcommand == "branch":
        return _branch_risk(args)

    return None


def find_risk(command, cwd, branch_of):
    """Return why the command needs the user's confirmation, or None.

    branch_of(directory) returns the branch checked out there, or None.
    """
    directory = cwd
    for segment in _tokens(command):
        if len(segment) >= 2 and segment[0] == "cd":
            directory = os.path.join(directory, _msys_to_windows(segment[1]))
            continue

        parsed = _parse_git(segment, directory)
        if parsed is None:
            continue

        reason = _subcommand_risk(*parsed, branch_of)
        if reason is not None:
            return reason

    return None


def current_branch(directory):
    try:
        result = subprocess.run(
            ["git", "-C", directory, "symbolic-ref", "--short", "-q", "HEAD"],
            capture_output=True, text=True, timeout=BRANCH_LOOKUP_TIMEOUT_S,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None

    branch = result.stdout.strip()
    return branch if result.returncode == 0 and branch else None


def main():
    payload = json.loads(sys.stdin.buffer.read().decode("utf-8", errors="replace"))
    command = payload.get("tool_input", {}).get("command", "")
    cwd = payload.get("cwd") or os.getcwd()
    reason = find_risk(command, cwd, current_branch)
    if reason is None:
        return

    decision = {
        "hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": "ask",
            "permissionDecisionReason": f"git guardrail: {reason}",
        }
    }
    sys.stdout.write(json.dumps(decision, ensure_ascii=False))


if __name__ == "__main__":
    main()
