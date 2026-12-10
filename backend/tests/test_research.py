import asyncio
import json
from unittest import IsolatedAsyncioTestCase

import httpx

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
                return httpx.Response(200, json={"results": [{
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
            return httpx.Response(200, json={"candidates": [{"content": {"parts": [{"text": json.dumps(result)}]}}]})

        async with httpx.AsyncClient(transport=httpx.MockTransport(respond)) as client:
            providers = WebProviders(client, "test", "model-key", "search-key")
            guarded = BudgetedProviders(providers, Limits())
            state = await build_graph(guarded).ainvoke({"question": QUESTION})
        self.assertEqual(guarded.tokens, 6 * (100 + 1024))
        self.assertEqual(peak, 3)
        self.assertEqual(calls, ["planner", "researcher", "researcher", "researcher", "critic", "writer"])
        self.assertIn(UNSUPPORTED, str(state["bundles"]))
        report = state["report"]
        self.assertNotIn(UNSUPPORTED, str(report))
        claims = [claim for group in report["paragraphs"] for claim in group]
        self.assertEqual(len(claims), len(PASSAGES))
        for claim in claims:
            self.assertIn(claim["quote"], report["sources"][claim["source_id"]]["excerpt"])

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
