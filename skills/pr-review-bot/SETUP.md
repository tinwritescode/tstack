# pr-review-bot setup

`<bot>` is `scripts/pr-review-bot` in this skill's directory, by absolute path.

## Set up

Needs macOS (launchd and Keychain), `python3`, an authenticated `gh`, the
`code-review` and `leaving-pr-comments` skills, and T3 Code with the
`schedule_task` tool. Without `schedule_task`, stop: the bot needs T3 Code.

1. **Repos.** Ask the user which repos to review and the local clone of each.
   For each one, `git -C <clone> remote get-url origin` must point at that repo.
2. **Secret.** Run `<bot> secret | pbcopy`. It creates the signing secret in
   the Keychain the first time and copies it, so it stays out of this
   thread. Call `request_secret` and ask the user to paste it. You get a
   `secretRef`.
3. **Task.** Call `schedule_task`:
   - `title`: `pr-review-bot`
   - `prompt`: `Run the pr-review-bot skill for this review request: repo {{body.repo}}, PR {{body.number}}, head {{body.headSha}}.`
   - `schedule`: `{type: "webhook", signature: {header: "X-Hub-Signature-256", encoding: "hex", prefix: "sha256=", secretRef: <the secretRef>}, maxDeliveryAgeMinutes: 60}`
   - `bindToCurrentThread`: `false`, so each run gets its own thread.

   The result carries `webhookUrl`. Without it, T3 Connect remote access is
   off: ask the user to turn it on, or to copy the task's URL from T3 Code's
   Settings.
4. **Config.** Write `~/.config/pr-review-bot/config.json` with mode 600:

   ```json
   {"repos": {"owner/name": "/abs/path/to/clone"}, "webhookUrl": "<webhookUrl>"}
   ```

5. **On.** Run `<bot> on`, then `<bot> status`. Status should read `on`.

## Day to day

- `<bot> off` stops polling. `<bot> on` starts it again.
- `<bot> status` shows whether polling is on, today's run count, and each
  requested or recently reviewed PR with its latest round, score and CI (read
  with `gh`), then the last log lines.
- Only runs T3 accepted count toward the daily cap. A network or 5xx failure
  retries after 30 minutes. A 4xx from the webhook (except 408 and 429)
  stops the bot, shows a macOS notification, and `status` reads `broken`.
  Fix the cause, then run `<bot> on` to clear it.
- To add a repo, edit `repos` in the config. The next poll picks it up.

## Remove

Run `<bot> off`. Delete the `pr-review-bot` task in T3 Code. Delete the
config, `~/.local/state/pr-review-bot/`, and the Keychain item:
`security delete-generic-password -s pr-review-bot -a webhook`. In each
clone, delete the fetched refs:
`git for-each-ref --format='delete %(refname)' refs/pr-review-bot/ | git update-ref --stdin`.
