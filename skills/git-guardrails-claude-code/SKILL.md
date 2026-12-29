---
name: git-guardrails-claude-code
description: Set up a Claude Code hook that asks the user before risky git commands (force push, pushing to a protected branch, reset --hard, branch -D) run. Use when user wants to guard against destructive git operations, add git safety hooks, or confirm git push/reset in Claude Code.
---

# Setup Git Guardrails

Sets up a PreToolUse hook that intercepts risky git commands before Claude executes them and asks the user to confirm.

## What Gets Asked

- Force push: `--force`, `-f`, `--force-with-lease`, a `+` refspec
- A push that updates or deletes a protected branch (`main`, `master`, `AB_Bank`, `LoRa_Collision`, `LoRa_Security`, `Auto_Update`), including a bare `git push` while one is checked out, and `--all` / `--mirror`
- `git reset --hard`
- `git branch -D` (and `--delete --force`)

When one matches, Claude Code shows the user a confirmation prompt with the reason; the command runs only if the user approves. Every other git command, ordinary pushes to feature branches included, passes silently: `D:\claude-config\rules\auto-commit-push-mr.md` authorises them.

## Steps

### 1. Ask scope

Ask the user: install for **this project only** (`.claude/settings.json`) or **all projects** (`~/.claude/settings.json`)?

### 2. Place the hook script

The bundled script is [scripts/guard_git.py](scripts/guard_git.py). It needs only Python and git, so it runs under Windows Git Bash, which ships without `jq`.

- **Project**: copy it to `.claude/hooks/guard_git.py`.
- **Global**: use it in place at `~/.claude/skills/git-guardrails-claude-code/scripts/guard_git.py`. `~/.claude/skills` is a junction to the `claude-config` repo, so the hook stays in sync with this skill.

### 3. Add hook to settings

Add to the appropriate settings file. The matcher covers both shell tools, since either can run git.

**Project** (`.claude/settings.json`):

```json
{
  "hooks": {
    "PreToolUse": [
      {
        "matcher": "Bash|PowerShell",
        "hooks": [
          {
            "type": "command",
            "command": "python \"$CLAUDE_PROJECT_DIR/.claude/hooks/guard_git.py\""
          }
        ]
      }
    ]
  }
}
```

**Global** (`~/.claude/settings.json`):

```json
{
  "hooks": {
    "PreToolUse": [
      {
        "matcher": "Bash|PowerShell",
        "hooks": [
          {
            "type": "command",
            "command": "f=\"$HOME/.claude/skills/git-guardrails-claude-code/scripts/guard_git.py\"; [ -f \"$f\" ] && python \"$f\""
          }
        ]
      }
    ]
  }
}
```

If the settings file already exists, merge the hook into the existing `hooks.PreToolUse` array. Don't overwrite other settings.

### 4. Ask about customization

Ask if user wants to add or remove any protected branches or patterns. Edit `PROTECTED_BRANCHES` or the checks in the script accordingly, and add a test for each change to `scripts/test_guard_git.py`.

### 5. Verify

Run the tests, then feed the installed script one risky and one ordinary command:

```bash
python -m unittest discover -s <script-dir> -p "test_guard_git.py"
echo '{"tool_input":{"command":"git push -f origin feat/x"},"cwd":"."}' | python <path-to-script>
echo '{"tool_input":{"command":"git push -u origin feat/x"},"cwd":"."}' | python <path-to-script>
```

The first prints a JSON object whose `hookSpecificOutput.permissionDecision` is `ask`; the second prints nothing. Both exit 0.
