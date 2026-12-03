# pr-review-bot setup

`<bot>` is `scripts/pr-review-bot` in this skill's directory, by absolute path.

## Set up

Needs macOS (launchd), `python3`, an authenticated `gh`, the `code-review` and
`leaving-pr-comments` skills, and T3 Code with its `t3` CLI (on `PATH`, or at
`~/.t3/bin/t3`). Without T3 Code, stop: the bot needs it.

1. **Repos.** Ask the user which repos to review and the local clone of each.
   For each one, `git -C <clone> remote get-url origin` must point at that
   repo, and the clone must be a T3 Code project. If it is not, add it with
   `t3 project add <clone>`. Review threads open in that project.
2. **Config.** Write `~/.config/pr-review-bot/config.json`:

   ```json
   {"repos": {"owner/name": "/abs/path/to/clone"}}
   ```

3. **On.** Run `<bot> on`, then `<bot> status`. Status should read `on`.

## Day to day

- `<bot> off` stops polling. `<bot> on` starts it again.
- `<bot> status` shows whether polling is on, today's run count, and each PR
  that is requested or was started in the last day, with its latest round,
  score and CI (read with `gh`), then the last log lines.
- Only threads that started count toward the daily cap. If T3 Code is not
  running, the PR retries after 30 minutes. If `t3` is missing or a clone is
  not a T3 Code project, the bot stops, shows a macOS notification, and
  `status` reads `broken`. Fix the cause, then run `<bot> on` to clear it.
- To add a repo, edit `repos` in the config. The next poll picks it up.

## Remove

Run `<bot> off`. Delete the config and `~/.local/state/pr-review-bot/`. In
each clone, delete the fetched refs:
`git for-each-ref --format='delete %(refname)' refs/pr-review-bot/ | git update-ref --stdin`.
