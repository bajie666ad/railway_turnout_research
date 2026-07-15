import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from gpt_researcher.utils.enum import ResearchIntent


class RailwayPlannerTests(unittest.IsolatedAsyncioTestCase):
    def make_config(self):
        return SimpleNamespace(
            strategic_llm_model="test-model",
            strategic_llm_provider="test-provider",
            strategic_token_limit=1000,
            llm_kwargs={},
        )

    async def test_hardware_question_returns_valid_hardware_plan(self):
        response = """{
            "intent": "hardware_survey",
            "sub_queries": ["q1", "q2", "q3", "q4", "q5"],
            "expected_evidence_fields": ["sensor_models", "sampling_rates"]
        }"""
        with patch(
            "gpt_researcher.domains.railway.planner.create_chat_completion",
            new=AsyncMock(return_value=response),
        ):
            from gpt_researcher.domains.railway.planner import plan

            result = await plan(
                "转辙机使用哪些传感器和采集卡？",
                [{"title": "paper", "body": "abstract"}],
                self.make_config(),
            )

        self.assertEqual(result.intent, ResearchIntent.HARDWARE_SURVEY)
        self.assertIn("sensor_models", result.expected_evidence_fields)
        self.assertGreaterEqual(len(result.sub_queries), 5)

    async def test_invalid_llm_output_falls_back_to_method_analysis(self):
        with patch(
            "gpt_researcher.domains.railway.planner.create_chat_completion",
            new=AsyncMock(return_value="not json"),
        ):
            from gpt_researcher.domains.railway.planner import plan

            result = await plan(
                "分析故障诊断模型的特征融合和损失函数",
                [],
                self.make_config(),
            )

        self.assertEqual(result.intent, ResearchIntent.METHOD_ANALYSIS)
        self.assertIn("fusion_methods", result.expected_evidence_fields)
        self.assertGreaterEqual(len(result.sub_queries), 5)
        self.assertLessEqual(len(result.sub_queries), 8)

    async def test_llm_failure_falls_back_without_raising(self):
        with patch(
            "gpt_researcher.domains.railway.planner.create_chat_completion",
            new=AsyncMock(side_effect=RuntimeError("LLM unavailable")),
        ):
            from gpt_researcher.domains.railway.planner import plan

            result = await plan("近五年转辙机故障诊断研究综述", [], self.make_config())

        self.assertEqual(result.intent, ResearchIntent.LITERATURE_REVIEW)
        self.assertEqual(len(result.sub_queries), 5)


if __name__ == "__main__":
    unittest.main()
