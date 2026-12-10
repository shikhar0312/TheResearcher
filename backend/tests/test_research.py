import asyncio
import json
from decimal import Decimal
from uuid import uuid4
from unittest.mock import Mock, patch
from unittest import IsolatedAsyncioTestCase

import httpx
from langsmith import Client, tracing_context

from app.research import run_research
from research_engine.usage import Rates, Usage

from research_engine.agents.critic import review
from research_engine.agents.writer import write
from research_engine.limits import BudgetedProviders, Limits
from research_engine.providers import WebProviders
from research_engine.sample import PASSAGES, QUESTION, UNSUPPORTED, SampleProviders
from research_engine.workflow import build_graph


class ResearchTests(IsolatedAsyncioTestCase):
    async def test_provider_contracts_and_citations(self):
        fixtures = SampleProviders()
        active = peak = 0
        calls = []

        async def respond(request):
            nonlocal active, peak
            body = json.loads(request.content)
            if request.url.host == "api.tavily.com":
                self.assertEqual(request.headers["Authorization"], "Bearer search-key")
                active += 1
                peak = max(peak, active)
                await asyncio.sleep(0.01)
                active -= 1
                source, = await fixtures.search(body["query"])
                return httpx.Response(200, json={"usage": {"credits": 1}, "results": [{
                    "title": source.title, "content": source.excerpt, "url": "https://example.org/library",
                }]})
            if request.url.path.endswith(":countTokens"):
                self.assertIn("systemInstruction", body["generateContentRequest"])
                self.assertEqual(body["generateContentRequest"]["model"], "models/test")
                return httpx.Response(200, json={"totalTokens": 100})
            self.assertEqual(body["generationConfig"]["maxOutputTokens"], 1024)
            self.assertEqual(request.url.path, "/v1beta/models/test:generateContent")
            self.assertEqual(request.headers["x-goog-api-key"], "model-key")
            instruction = body["systemInstruction"]["parts"][0]["text"]
            role = instruction.split(".")[0].split()[-1]
            calls.append(role)
            data = json.loads(body["contents"][0]["parts"][0]["text"])
            result = await fixtures.generate(role, instruction, data)
            return httpx.Response(200, json={"usageMetadata": {"promptTokenCount": 100, "totalTokenCount": 110}, "candidates": [{"content": {"parts": [{"text": json.dumps(result)}]}}]})

        async with httpx.AsyncClient(transport=httpx.MockTransport(respond)) as client:
            providers = WebProviders(client, "test", "model-key", "search-key")
            guarded = BudgetedProviders(providers, Limits())
            state = await build_graph(guarded).ainvoke({"question": QUESTION})
            trace_client = Mock(spec=Client)
            run_id = uuid4()
            rates = Rates(Decimal("1"), Decimal("2"), Decimal("0.01"))
            traced = WebProviders(client, "test", "model-key", "search-key", rates)
            with tracing_context(enabled=True, client=trace_client, project_name="offline"), patch("app.research.record_event") as events:
                await run_research(run_id, QUESTION, traced)
            terminal = events.call_args.args[-1]
            updates = [call.kwargs for call in trace_client.update_run.call_args_list]
            by_name = {u["name"]: u for u in updates}
            llms = [u for u in updates if u["name"] == "Gemini generateContent"]
            self.assertEqual(len(llms), 6)
            self.assertTrue(all(u["trace_id"] == run_id for u in updates))
            for role in ("planner", "researcher", "critic", "writer"):
                self.assertGreaterEqual(by_name[role]["end_time"], by_name[role]["start_time"])
            for span in llms:
                metadata = span["extra"]["metadata"]
                self.assertEqual(span["parent_run_id"], by_name[metadata["agent"]]["run_id"])
            tokens = sum(u["extra"]["metadata"]["usage_metadata"]["total_tokens"] for u in llms)
            self.assertEqual(tokens, 660)
            self.assertEqual(tokens, terminal["usage"]["provider"]["total_tokens"])
            self.assertEqual(terminal["usage"], by_name["Research run"]["outputs"]["usage"])
            self.assertAlmostEqual(terminal["usage"]["provider"]["estimated_cost_usd"], .03072)
            self.assertNotIn("model-key", str(trace_client.method_calls))
            self.assertNotIn("search-key", str(trace_client.method_calls))
        self.assertEqual(guarded.tokens, 6 * (100 + 1024))
        self.assertEqual(peak, 3)
        self.assertEqual(calls, ["planner", "researcher", "researcher", "researcher", "critic", "writer"] * 2)
        self.assertIn(UNSUPPORTED, str(state["bundles"]))
        report = state["report"]
        self.assertNotIn(UNSUPPORTED, str(report))
        claims = [claim for group in report["paragraphs"] for claim in group]
        self.assertEqual(len(claims), len(PASSAGES))
        for claim in claims:
            self.assertIn(claim["quote"], report["sources"][claim["source_id"]]["excerpt"])

    def test_unknown_usage_leaves_cost_unpriced(self):
        usage = Usage(Rates(Decimal("1"), Decimal("2"), Decimal("0.01")))
        usage.attempts = 2
        usage.generation({"promptTokenCount": 10, "totalTokenCount": 14})
        usage.search(None)
        self.assertIsNone(usage.summary()["estimated_cost_usd"])
        self.assertEqual(usage.summary()["unmetered_attempts"], 1)

    async def test_unverified_references(self):
        class InvalidProviders:
            async def generate(self, role, instruction, data):
                if role == "critic":
                    return {"supported": [{"index": 0, "quote": "Invented passage"}]}
                return {"paragraphs": [[0]]}

        bundle = {"claims": [{"text": "Unsupported", "source_id": "1.1"}],
                  "sources": {"1.1": {"excerpt": "Original passage"}}}
        self.assertEqual(await review([bundle], InvalidProviders()), [])
        with self.assertRaisesRegex(ValueError, "unreviewed"):
            await write(QUESTION, [], InvalidProviders())
