"""Stage 3 recovery without live provider requests."""
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from backend import council

CHAIR, A, B, R1, R2 = [f"openrouter:test/{name}:free" for name in ("chair", "a", "b", "r1", "r2")]
OK = {"content": "summary", "cost": 0}
FAIL = {"error": "rate_limited"}


class ChairmanRecovery(unittest.IsolatedAsyncioTestCase):
    async def check_run(self, replies, expected, *, chair=CHAIR, members=(A, B),
                        failures=(), rankings=(), backups=(R1, R2), paused=None):
        settings = SimpleNamespace(stage3_prompt="{user_query}", response_language="en",
                                   chairman_temperature=0.2, free_reserves=backups)
        rows = [dict(model=m, response="answer") for m in members]
        rows.extend(dict(model=m, error=True) for m in failures)
        ranks = [dict(model=m, error=True) for m in rankings]
        query = AsyncMock(side_effect=replies)
        with patch.object(council, "get_settings", return_value=settings), \
             patch.object(council, "cooldown", side_effect=lambda key: key == paused), \
             patch.object(council, "query_model", query):
            result = await council.stage3_synthesize_final(
                "test", rows, ranks, chairman_override=chair, conversation_id="example")
        self.assertEqual([c.args[0] for c in query.await_args_list], expected)
        for call in query.await_args_list:
            self.assertEqual(call.kwargs["conversation_id"], "example")
            self.assertEqual(call.args[1], query.await_args_list[0].args[1])
        return result

    async def test_primary(self):
        result = await self.check_run([OK], [CHAIR])
        self.assertEqual(result["response"], "summary")

    async def test_barnet_failed_chair_and_reserve_participants(self):
        result = await self.check_run([OK], [R1], members=(R1, R2), failures=(CHAIR, A, B))
        self.assertEqual(result["model"], R1)
        self.assertIn("Moderator zastępczy", result["response"])

    async def test_second_reserve(self):
        result = await self.check_run([TimeoutError(), FAIL, {}, {"content": "<think>x</think>"}, OK],
                                      [CHAIR, A, B, R1, R2])
        self.assertEqual(result["model"], R2)
        self.assertFalse(result["error"])

    async def test_failed_rankers_and_cooldown(self):
        result = await self.check_run([OK], [R1], rankings=(A, B), paused="test/chair:free")
        self.assertEqual(result["model"], R1)

    async def test_exhausted(self):
        result = await self.check_run([FAIL] * 4, ["test/a:free", B, R1, R2], chair="test/a:free")
        self.assertTrue(result["error"])
        self.assertIn("etapie 1", result["response"])

    async def test_disabled(self):
        await self.check_run([FAIL] * 3, [CHAIR, A, B], backups=[])

    async def test_mixed(self):
        await self.check_run([FAIL, FAIL], [CHAIR, A], members=(A, "openai:paid"))

    async def test_paid_chair(self):
        await self.check_run([FAIL], ["openai:paid"], chair="openai:paid")

    async def test_single_survivor(self):
        result = await self.check_run([], [], members=(A,), failures=(B,))
        self.assertIn("bez rankingu", result["response"])
