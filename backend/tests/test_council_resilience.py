"""Network-free council regression tests."""
import os
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import httpx
from backend import council, debate, openrouter, resilience

A, B, C = ["openrouter:test/" + name + ":free" for name in "abc"]
BAD = {"error": "http_404", "error_message": "Missing"}
OK = {"content": "Answer"}


class Recovery(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        for ctx in (patch.dict(os.environ, COUNCIL_FREE_RESERVES=""),
                    patch.object(resilience, "_paused", {}),
                    patch.object(council, "get_settings", return_value=SimpleNamespace(
                        stage1_prompt="{user_query}", stage2_prompt="{responses_text}",
                        stage3_prompt="{stage1_text}", response_language="Polish",
                        council_temperature=.4, stage2_temperature=.4, chairman_temperature=.4)),
                    patch.object(debate, "get_settings", return_value=SimpleNamespace(
                        auto_converge=False, convergence_threshold=2, critique_mode="freeform",
                        response_language="Polish", stage4_prompt="")),
                    patch.object(debate, "build_iterative_debate_cost_report", return_value={})):
            ctx.start()
            self.addCleanup(ctx.stop)

    async def run_debate(self, replies, rounds=1):
        self.calls = []

        async def query(model, *args, **kwargs):
            self.calls.append(model)
            if isinstance(replies[model], Exception):
                raise replies[model]
            return replies[model]

        with patch.object(council, "query_model", query):
            return [e async for e in debate.run_iterative_debate(
                "test", models_override=[A, B, C], chairman_override=A, debate_rounds=rounds)]

    async def test_missing_chair_and_two_survivors(self):
        events = await self.run_debate({A: BAD, B: OK, C: OK}, 2)
        self.assertEqual(self.calls.count(A), 1)
        self.assertEqual(events[-1]["type"], "debate_complete")
        self.assertEqual(len([e for e in events if e["type"] == "round_complete"]), 2)
        for e in events:
            if e["type"] == "stage3_complete":
                self.assertIn(e["data"]["model"], (B, C))
                self.assertFalse(e["data"]["error"])

    async def test_timeout_and_blank_leave_one_answer(self):
        events = await self.run_debate({A: TimeoutError(), B: {"content": "  "}, C: OK})
        self.assertEqual(len(self.calls), 3)
        verdict = next(e["data"] for e in events if e["type"] == "stage3_complete")
        self.assertIn("Answer", verdict["response"])
        self.assertEqual(verdict["model"], C)

    async def test_all_failed(self):
        events = await self.run_debate({A: BAD, B: None, C: BAD})
        self.assertEqual(events[-1]["type"], "error")
        self.assertEqual(len(self.calls), 3)

    async def test_reserve_allowlist(self):
        os.environ["COUNCIL_FREE_RESERVES"] = "test/paid,openai:gpt,test/a:free,test/d:free"
        d = "openrouter:test/d:free"
        self.assertEqual(resilience.reserves([A], SimpleNamespace()), [d])
        self.assertEqual(resilience.reserves(["openai:gpt"]), [])
        events = await self.run_debate({A: BAD, B: BAD, C: OK, d: OK})
        self.assertIn(d, self.calls)
        self.assertEqual(events[-1]["type"], "debate_complete")

    async def test_synthesis_failure_after_successful_vote(self):
        with patch.object(council, "query_model", AsyncMock(side_effect=[BAD, OK])):
            result = await council.stage3_synthesize_final(
                "test", [{"model": m, "response": "ok"} for m in (A, B)], [], chairman_override=A)
        self.assertEqual(result["model"], B)
        self.assertFalse(result["error"])

    async def test_rate_limit_no_repeated_http(self):
        response = httpx.Response(429, headers={"Retry-After": "75"}, json={
            "error": {"metadata": {"limit_source": "upstream_provider_shared_pool",
                                    "raw": "sensitive"}}})
        with patch.object(openrouter, "get_openrouter_api_key", return_value="test"), \
             patch.object(httpx, "AsyncClient") as client:
            post = AsyncMock(return_value=response)
            client.return_value.__aenter__.return_value.post = post
            for _ in range(2):
                result = await openrouter.query_model("test/a:free", [])
                self.assertIn("upstream_provider_shared_pool", result["error_message"])
                self.assertNotIn("sensitive", str(result))
                self.assertGreater(result["retry_after"], 70)
            self.assertEqual(post.await_count, 1)

    def test_skip_redundant_probes(self):
        self.assertTrue(resilience.skip_preflight([A]))
        self.assertTrue(resilience.skip_preflight(["openrouter:openrouter/free"]))
        self.assertTrue(resilience.skip_preflight(["openai:a", "openai:b"]))
        self.assertFalse(resilience.skip_preflight(["openai:a"]))

    async def test_free_title_is_local(self):
        with patch.object(council, "query_model", AsyncMock()) as query:
            await council.generate_conversation_title("Hello", chairman_override=A)
            query.assert_not_awaited()

    async def test_healthy_lineup_no_reserves(self):
        os.environ["COUNCIL_FREE_RESERVES"] = "test/d:free"
        events = await self.run_debate({A: OK, B: OK, C: OK})
        self.assertEqual(len(self.calls), 7)
        self.assertEqual(events[-1]["type"], "debate_complete")

    async def test_no_paid_chair_substitution(self):
        with patch.object(council, "query_model", AsyncMock(return_value=BAD)) as query:
            result = await council.stage3_synthesize_final(
                "test", [{"model": "openai:paid", "response": "ok"}], [], chairman_override=A)
            self.assertTrue(result["error"])
            self.assertEqual(query.await_count, 1)

    def test_reserve_settings(self):
        os.environ["COUNCIL_FREE_RESERVES"] = "test/b:free,test/c:free"
        self.assertEqual(resilience.reserves([A], SimpleNamespace(free_reserves=None)), [B, C])
        self.assertEqual(resilience.reserves([A], SimpleNamespace(free_reserves=[])), [])
        self.assertEqual(resilience.reserves([A], SimpleNamespace(free_reserves=[A, C])), [C])
        self.assertEqual(resilience.validate_reserves(["test/a:free", B]), [A, B])
        for invalid in ([A, B, C], [A, "test/a:free"], ["test/a"], ["openai:gpt"]):
            with self.assertRaises(ValueError):
                resilience.validate_reserves(invalid)

    async def test_reserve_events_and_retry_timestamp(self):
        os.environ["COUNCIL_FREE_RESERVES"] = "test/d:free,test/e:free"
        d, e = "openrouter:test/d:free", "openrouter:test/e:free"
        limited = {"error": "rate_limited", "retry_after": 25}
        events = await self.run_debate({A: limited, B: BAD, C: BAD, d: OK, e: OK})
        plans = [ev["plan"] for ev in events if ev["type"] == "stage1_init"]
        self.assertEqual([p["active"] for p in plans], [None, d, e])
        self.assertEqual(plans[0]["reserves"], [d, e])
        rows = next(ev["data"] for ev in events if ev["type"] == "stage1_complete")
        self.assertEqual([r["model"] for r in rows if r["reserve"]], [d, e])
        self.assertTrue(next(r for r in rows if r["model"] == A)["retry_at"] > 0)
