import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import httpx
from fastapi import HTTPException

from backend import expert, brain_bridge, council, costs


class ExpertTest(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.members = ["openrouter:" + m for m in sorted(expert.TEAM)]
        self.chair = "openrouter:anthropic/claude-opus-5.6"
        self.rows = [("Dokument", "https://example.org/", "two redundant hot swap power supplies")]

    def test_exact_team(self):
        self.assertTrue(expert.matches(self.members[::-1], self.chair))
        self.assertFalse(expert.matches(self.members + ["extra"], self.chair))
        self.assertFalse(expert.matches(self.members, "openai/other"))

    def test_citations(self):
        result = {"response": "Dwa [S1] «two redundant hot swap»\n[S99] «two redundant hot swap»\n[S1] «this was invented»\nBGP 99"}
        expert.annotate(result, self.rows, "ok")
        self.assertEqual(result["response"].count("[NIEPOTWIERDZONE]"), 2)
        self.assertIn("https://example.org/", result["response"])
        self.assertIn("bez potwierdzenia", result["response"])

    def test_missing_documents(self):
        result = {"response": "Test [S1] «two redundant hot swap»"}
        expert.annotate(result, [("Skrót wyszukiwarki", *self.rows[0][1:])], "brak")
        self.assertIn("BRAK POTWIERDZENIA", result["response"])

    async def test_fixed_source(self):
        html = "<script>secret</script><p>" + self.rows[0][2]*3 + "</p>"
        transport = httpx.MockTransport(lambda req: httpx.Response(200, text=html, headers={"content-type":"text/html"}))
        async with httpx.AsyncClient(transport=transport) as c:
            row = await expert.document(c, "https://example.org")
        self.assertNotIn("secret", row[2])

    async def test_private_input_not_searched(self):
        with patch.object(expert, "lookup", return_value=[]) as ddg, patch.object(expert, "document", new=AsyncMock(return_value=None)) as doc:
            await expert.evidence("private CCR2216", "")
            ddg.assert_not_called()
            self.assertEqual(doc.await_count, 2)
            await expert.evidence("private", "public query")
            ddg.assert_called_once_with("public query")

    async def test_bridge_forbids_unknown_dataset(self):
        with self.assertRaises(HTTPException):
            await brain_bridge.preview(brain_bridge.Query(query="test", dataset="other"))

    async def test_review_and_cost(self):
        settings = SimpleNamespace(stage2_prompt=None, response_language="Polish", stage2_temperature=0.1)
        answers = [{"model": m, "response": "test"} for m in self.members]
        async def fake(model, messages, **kwargs):
            if model == expert.CRITIC:
                self.assertIn("krytykiem", messages[0]["content"])
            return {"content":"FINAL RANKING:\n1. Response A\n2. Response B\n3. Response C", "cost":{"model":model}}
        with patch.object(council, "get_settings", return_value=settings), patch.object(council, "query_model", side_effect=fake):
            async def collect(enabled):
                return [item async for item in council.stage2_collect_rankings("test", answers, expert_review=enabled)]
            normal = await collect(False)
            enhanced = await collect(True)
        self.assertEqual(len(normal), 4)
        self.assertEqual(len(enhanced), 5)
        self.assertIn(expert.CRITIC, [r["model"] for r in enhanced[1:]])
        self.assertTrue(all(r.get("parsed_ranking") for r in enhanced[1:]))
        self.assertEqual(costs.build_council_cost_report([], enhanced[1:])["total_calls"], 4)

    async def test_full_expert_model_selection(self):
        settings = SimpleNamespace(
            stage1_prompt=None, stage2_prompt=None, stage3_prompt=None,
            response_language="Polish", council_temperature=0.1,
            stage2_temperature=0.1, chairman_temperature=0.1,
        )
        query = AsyncMock(return_value={"content": "ok"})
        with patch.object(council, "get_settings", return_value=settings), patch.object(council, "query_model", query):
            rows = [r async for r in council.stage1_collect_responses(
                "test", models_override=self.members) if isinstance(r, dict)]
            reviews = [r async for r in council.stage2_collect_rankings(
                "test", rows, expert_review=True) if r.get("model")]
            await council.stage3_synthesize_final("test", rows, reviews, chairman_override=self.chair)
        members = ["openrouter:anthropic/claude-sonnet-5.6", "openrouter:google/gemini-4-neon",
                   "openrouter:moonshotai/kimi-k3.2-flash"]
        calls = [call.args[0] for call in query.await_args_list]
        self.assertCountEqual(calls[:3], members)
        self.assertCountEqual(calls[3:7], members + ["openrouter:google/gemini-4-carbon"])
        self.assertEqual(calls[7:], ["openrouter:anthropic/claude-opus-5.6"])
