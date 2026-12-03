import importlib.machinery
import importlib.util
import os
import unittest

_path = os.path.join(os.path.dirname(__file__), "pr-review-bot")
_loader = importlib.machinery.SourceFileLoader("pr_review_bot", _path)
_spec = importlib.util.spec_from_loader("pr_review_bot", _loader)
bot = importlib.util.module_from_spec(_spec)
_loader.exec_module(bot)

REPOS = {"acme/app": "/src/app"}
T0 = 1_000_000.0  # seconds since epoch
MIN = 60


def pr(number=1, sha="a" * 40, repo="acme/app", draft=False, bot_author=False):
    return {"repo": repo, "number": number, "headSha": sha, "isDraft": draft, "authorIsBot": bot_author}


class PickDue(unittest.TestCase):
    def test_new_request_waits_for_the_quiet_period(self):
        due, state = bot.pick_due([pr()], {}, REPOS, T0)
        self.assertIsNone(due)
        due, _ = bot.pick_due([pr()], state, REPOS, T0 + 10 * MIN)
        self.assertEqual(due["number"], 1)

    def test_a_new_push_restarts_the_quiet_period(self):
        _, state = bot.pick_due([pr()], {}, REPOS, T0)
        _, state = bot.pick_due([pr(sha="b" * 40)], state, REPOS, T0 + 8 * MIN)
        due, _ = bot.pick_due([pr(sha="b" * 40)], state, REPOS, T0 + 12 * MIN)
        self.assertIsNone(due)
        due, _ = bot.pick_due([pr(sha="b" * 40)], state, REPOS, T0 + 18 * MIN)
        self.assertEqual(due["headSha"], "b" * 40)

    def test_the_same_pr_fires_again_only_after_30_minutes(self):
        _, state = bot.pick_due([pr()], {}, REPOS, T0)
        due, state = bot.pick_due([pr()], state, REPOS, T0 + 10 * MIN)
        self.assertIsNotNone(due)
        due, state = bot.pick_due([pr()], state, REPOS, T0 + 39 * MIN)
        self.assertIsNone(due)
        due, _ = bot.pick_due([pr()], state, REPOS, T0 + 40 * MIN)
        self.assertIsNotNone(due)

    def test_ten_runs_a_day_across_all_prs_then_none_until_tomorrow(self):
        day = 86_400 * 20_000  # one day later is a new local date in any time zone
        prs = [pr(number=n) for n in range(1, 13)]
        _, state = bot.pick_due(prs, {}, REPOS, day)
        fired = []
        for tick in range(1, 13):
            due, state = bot.pick_due(prs, state, REPOS, day + 10 * MIN + tick)
            fired.append(due and due["number"])
            if due:
                state = bot.delivered(state)
        self.assertEqual(fired, list(range(1, 11)) + [None, None])
        due, _ = bot.pick_due(prs, state, REPOS, day + 86_400)
        self.assertEqual(due["number"], 11)

    def test_skips_drafts_bot_authors_and_repos_not_in_the_config(self):
        for skipped in (pr(draft=True), pr(bot_author=True), pr(repo="other/repo")):
            _, state = bot.pick_due([skipped], {}, REPOS, T0)
            due, _ = bot.pick_due([skipped], state, REPOS, T0 + 60 * MIN)
            self.assertIsNone(due, skipped)

    def test_a_failed_delivery_uses_no_daily_run(self):
        prs = [pr(number=n) for n in range(1, 13)]
        _, state = bot.pick_due(prs, {}, REPOS, T0)
        for tick in range(1, 13):
            due, state = bot.pick_due(prs, state, REPOS, T0 + 10 * MIN + tick)
            self.assertIsNotNone(due)


class Outcome(unittest.TestCase):
    def test_a_missing_project_or_t3_stops_the_bot_and_the_rest_retry(self):
        cases = [
            (0, "thread:project:1:2", "ok"),
            (1, "No T3 Code project matches '/src/app'. Pass a project id or a path inside a project.", "broken"),
            (127, "t3 not found", "broken"),
            (1, "connect ECONNREFUSED 127.0.0.1:3773", "retry"),
            (None, "timed out after 60 seconds", "retry"),
        ]
        for code, output, want in cases:
            self.assertEqual(bot.outcome(code, output), want, output)


class SummaryLine(unittest.TestCase):
    def test_reads_round_score_and_ci_from_the_summary(self):
        body = ("<!-- CODE_REVIEW_SUMMARY -->\n<sub>x</sub>\n\n"
                "## Code review r2: 7/10 at `abc123def`\n\n- nit\n\n**CI:** failed: lint.\n")
        self.assertEqual(bot.summary_line(body), "r2: 7/10 at `abc123def`, CI failed: lint.")

    def test_a_summary_in_the_older_format_has_no_round_line(self):
        body = "<!-- CODE_REVIEW_SUMMARY -->\n\n## Code review\n\n**Round 2 · head `c5ca046`**\n"
        self.assertEqual(bot.summary_line(body), "summary without a round heading")

    def test_no_summary_yet(self):
        self.assertEqual(bot.summary_line(""), "no review posted yet")


if __name__ == "__main__":
    unittest.main()
