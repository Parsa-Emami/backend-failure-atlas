# Independent first-run review

Can a developer who did not build Backend Failure Atlas reproduce one failure using only the public instructions? We are looking for three independent first-run reports, including at least one native Windows run and one native macOS run. The third run can be on Windows, macOS, or Linux. WSL is useful as Linux evidence, but does not cover native Windows. No fork, pull request, or account access is needed to run the lab; a GitHub account is only needed to post a report.

## Run it once

1. Start a timer before the install/clone steps. Using a new directory, follow [Verify the first failure](../README.md#verify-the-first-failure) through the separate BFA-001 broken and fixed commands. Use the documented setup, no maintainer help, no code changes, and no pre-existing project environment. Already-installed Git, Python, and uv are fine; note what you had. Other cases and PostgreSQL are out of scope.
2. Capture the exit code immediately after each lab command: `$LASTEXITCODE` in PowerShell or `$?` in Bash/zsh (use `echo $LASTEXITCODE` or `echo $?`). Do not chain the two commands with `&&`: the broken run is expected to exit nonzero.
3. Record the first attempt as it happened. Stop timing with the first matching broken result, or when you stop at a blocker. If you later succeed after help, report that separately; do not replace the first result.

| Variant | Exit code | JSON `outcome` | JSON `observed.first_scope_effects` |
| --- | ---: | --- | ---: |
| Broken | 10 | `invariant_violation` | 3 |
| Fixed | 0 | `invariant_holds` | 1 |

An install failure, an unrelated nonzero exit, or the website's pre-generated JSON is not a reproduced failure. A blocked report is still useful.

## Report on Issue #7

Copy this template into a comment on [Issue #7](https://github.com/Parsa-Emami/backend-failure-atlas/issues/7). Run `git rev-parse HEAD`, `uv --version`, and (after setup) `uv run --locked python --version` to identify the revision and tools. If setup did not finish, leave unavailable values blank.

```text
OS/version + shell (native or WSL):
Commit SHA:
Python used by uv / uv version:
Already installed before starting:
First run completed without private help or code changes? yes / no
Minutes to first matching broken result (or to blocker):
Broken: exit= ; outcome= ; first_scope_effects=
Fixed:  exit= ; outcome= ; first_scope_effects=
First unclear or failed step:
Smallest sanitized error excerpt (if applicable):
Follow-up retry after help, if any:
```

Post only synthetic observations and sanitized errors. Remove usernames, absolute paths, credentials, tokens, and private URLs before posting. A report is enough; a small docs PR is welcome but not required.

## Review and release handoff

- Count distinct people who did not implement the project. Count at most one first-run result per person; retain follow-up attempts separately. CI, maintainer runs and AI runs are engineering evidence, not independent reviewers.
- Link each qualifying report in Issue #7 after checking the revision, OS/shell, independence, and both result triples. Keep blocked or incomplete reports visible as onboarding findings, not passes. For a material setup change, repeat on the candidate revision or document why the earlier evidence still applies.
- First-lab acceptance needs at least three matching independent reports, with native Windows and native macOS represented. If more than one third of the first-run cohort cannot reproduce unaided, fix onboarding and repeat the check. Leave the issue open while collecting missing evidence.
- This is only the first-lab gate. The remaining [release gates](ROADMAP.md) still apply; collecting reports does not create a tag or release.

## Optional local formatter

Use this on a fresh checkout if you want to avoid retyping the two JSON observations. Keep the same setup and timer as above. Use the commands below **in place of** the two first-run commands. Save the exit codes immediately and stop the timer at the first matching broken result or blocker. The filenames below should be unused. A retry cannot replace your first attempt.

### PowerShell

```powershell
uv run --locked bfa run BFA-001 broken --evidence first-broken.json
$brokenCode = $LASTEXITCODE
uv run --locked bfa run BFA-001 fixed --evidence first-fixed.json
$fixedCode = $LASTEXITCODE
uv run --locked python scripts/first_run_report.py --broken first-broken.json --broken-exit $brokenCode --fixed first-fixed.json --fixed-exit $fixedCode
```

### Bash or zsh

Run interactively with exit-on-error disabled so the expected exit 10 does not end the session.

```sh
uv run --locked bfa run BFA-001 broken --evidence first-broken.json
broken_code=$?
uv run --locked bfa run BFA-001 fixed --evidence first-fixed.json
fixed_code=$?
uv run --locked python scripts/first_run_report.py --broken first-broken.json --broken-exit "$broken_code" --fixed first-fixed.json --fixed-exit "$fixed_code"
```

The formatter only reads local files and prints the two checked lines. Each file must contain at most 16 KiB of UTF-8 JSON with unique field names and an explicit null `diagnostic`. If either file fails the checks, the formatter omits both lines. Complete the rest of the template yourself. Do not commit the files. If setup or a command fails, keep the original observation and use the blocker fields instead. The formatter cannot prove who ran the commands or where the files came from.
