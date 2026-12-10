import asyncio
from dataclasses import replace
from unittest import IsolatedAsyncioTestCase
from unittest.mock import patch
from uuid import uuid4

from app.research import run_research
from research_engine.limits import BudgetedProviders, BudgetExceeded, Limits
from research_engine.sample import PASSAGES, QUESTION, SampleProviders, UNSUPPORTED


class LimitTests(IsolatedAsyncioTestCase):
    async def test_concurrent_reservations(self):
        guarded = BudgetedProviders(SampleProviders(), Limits(searches=2))
        searches = await asyncio.gather(*(guarded.search(q) for q in PASSAGES), return_exceptions=True)
        self.assertEqual(guarded.searches, 2)
        self.assertIsInstance(searches[-1], BudgetExceeded)
        guarded = BudgetedProviders(SampleProviders(), Limits(tokens=1035))
        calls = await asyncio.gather(*(guarded.generate("planner", "", {}) for _ in range(4)), return_exceptions=True)
        self.assertEqual(sum(isinstance(c, dict) for c in calls), 1)
        self.assertLessEqual(guarded.tokens, 1035)

    async def outcome(self, provider, **limits):
        with patch("app.research.record_event") as events:
            await run_research(uuid4(), QUESTION, provider, replace(Limits(), backoff_seconds=0, **limits))
        return events.call_args.args[-2:]

    async def test_timeout_retries_preserve_other_findings(self):
        class SlowSearch(SampleProviders):
            async def search(self, question):
                if question == next(iter(PASSAGES)):
                    await asyncio.sleep(1)
                return await super().search(question)

        kind, payload = await self.outcome(SlowSearch(), attempt_seconds=.02)
        self.assertEqual(kind, "run.partial")
        self.assertIn("timed out after 3 attempts", payload["message"])
        self.assertEqual(payload["usage"]["search_attempts"], 5)
        self.assertEqual(len(payload["report"]["sources"]), 2)

    async def test_writer_failure_preserves_reviewed_findings(self):
        class BrokenWriter(SampleProviders):
            async def generate(self, role, instruction, data, **kwargs):
                if role == "writer":
                    raise TimeoutError()
                return await super().generate(role, instruction, data, **kwargs)

        kind, payload = await self.outcome(BrokenWriter())
        self.assertEqual(kind, "run.partial")
        self.assertEqual(len(payload["report"]["sources"]), 3)
        self.assertNotIn(UNSUPPORTED, str(payload["report"]))

    async def test_exhausted_run_and_stage_deadline(self):
        kind, payload = await self.outcome(SampleProviders(), tokens=1)
        self.assertEqual(kind, "run.failed")
        self.assertEqual(payload["usage"]["reserved_tokens"], 0)
        self.assertIn("Token limit", payload["message"])

        class SlowPlanner(SampleProviders):
            async def generate(self, *args, **kwargs):
                await asyncio.sleep(1)
        kind, payload = await self.outcome(SlowPlanner(), step_seconds=.02)
        self.assertEqual(kind, "run.failed")
        self.assertIn("Planner exceeded", payload["message"])
