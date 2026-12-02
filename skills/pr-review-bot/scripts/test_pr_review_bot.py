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
    return {"repo": repo, "number": number, "headSha": sha, "url": f"https://github.com/{repo}/pull/{number}",
            "isDraft": draft, "authorIsBot": bot_author}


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
        day = 86_400 * 20_000  # midnight UTC
        prs = [pr(number=n) for n in range(1, 13)]
        _, state = bot.pick_due(prs, {}, REPOS, day)
        fired = []
        for tick in range(1, 13):
            due, state = bot.pick_due(prs, state, REPOS, day + 10 * MIN + tick)
            fired.append(due and due["number"])
        self.assertEqual(fired, list(range(1, 11)) + [None, None])
        due, _ = bot.pick_due(prs, state, REPOS, day + 86_400)
        self.assertEqual(due["number"], 11)

    def test_skips_drafts_bot_authors_and_repos_not_in_the_config(self):
        for skipped in (pr(draft=True), pr(bot_author=True), pr(repo="other/repo")):
            _, state = bot.pick_due([skipped], {}, REPOS, T0)
            due, _ = bot.pick_due([skipped], state, REPOS, T0 + 60 * MIN)
            self.assertIsNone(due, skipped)


if __name__ == "__main__":
    unittest.main()
