import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock
from unittest.mock import patch

from pydantic import ValidationError

from gpt_researcher.domains.railway.models import ResearchPlan
from gpt_researcher.skills.researcher import ResearchConductor
from gpt_researcher.utils.enum import ResearchDomain, ResearchIntent


class ResearchDomainModelTests(unittest.TestCase):
    def test_research_plan_requires_five_to_eight_queries(self):
        from gpt_researcher.domains.railway.models import ResearchPlan
        from gpt_researcher.utils.enum import ResearchIntent

        with self.assertRaises(ValidationError):
            ResearchPlan(
                intent=ResearchIntent.HARDWARE_SURVEY,
                sub_queries=["only one"],
                expected_evidence_fields=["sensor_models"],
            )

    @patch("gpt_researcher.agent.Memory")
    @patch("gpt_researcher.agent.get_retrievers", return_value=[])
    def test_agent_defaults_to_general_domain(self, _retrievers, _memory):
        from gpt_researcher import GPTResearcher
        from gpt_researcher.utils.enum import ResearchDomain

        researcher = GPTResearcher(query="test", verbose=False)

        self.assertEqual(researcher.research_domain, ResearchDomain.GENERAL)
        self.assertIsNone(researcher.research_intent)
        self.assertEqual(researcher.expected_evidence_fields, [])

    @patch("gpt_researcher.agent.Memory")
    @patch("gpt_researcher.agent.get_retrievers", return_value=[])
    def test_agent_accepts_railway_domain(self, _retrievers, _memory):
        from gpt_researcher import GPTResearcher
        from gpt_researcher.utils.enum import ResearchDomain

        researcher = GPTResearcher(
            query="test",
            research_domain="railway_fault_diagnosis",
            verbose=False,
        )

        self.assertEqual(
            researcher.research_domain,
            ResearchDomain.RAILWAY_FAULT_DIAGNOSIS,
        )


class ResearchDomainRoutingTests(unittest.IsolatedAsyncioTestCase):
    def make_researcher(self, domain):
        return SimpleNamespace(
            research_domain=domain,
            research_intent=None,
            expected_evidence_fields=[],
            retrievers=[type("Retriever", (), {})],
            websocket=None,
            role="railway researcher",
            cfg=SimpleNamespace(),
            parent_query="",
            report_type="research_report",
            add_costs=lambda *_args: None,
            kwargs={},
        )

    async def test_railway_domain_uses_domain_planner_and_stores_state(self):
        researcher = self.make_researcher(
            ResearchDomain.RAILWAY_FAULT_DIAGNOSIS
        )
        expected_plan = ResearchPlan(
            intent=ResearchIntent.HARDWARE_SURVEY,
            sub_queries=["q1", "q2", "q3", "q4", "q5"],
            expected_evidence_fields=["sensor_models"],
        )

        with (
            patch(
                "gpt_researcher.skills.researcher.get_search_results",
                new=AsyncMock(return_value=[]),
            ),
            patch(
                "gpt_researcher.skills.researcher.railway_planner.plan",
                new=AsyncMock(return_value=expected_plan),
            ) as domain_planner,
            patch(
                "gpt_researcher.skills.researcher.plan_research_outline",
                new=AsyncMock(return_value=["generic"]),
            ) as generic_planner,
        ):
            result = await ResearchConductor(researcher).plan_research("query")

        self.assertEqual(result, expected_plan.sub_queries)
        self.assertEqual(researcher.research_intent, ResearchIntent.HARDWARE_SURVEY)
        self.assertEqual(researcher.expected_evidence_fields, ["sensor_models"])
        domain_planner.assert_awaited_once()
        generic_planner.assert_not_awaited()

    async def test_general_domain_keeps_existing_planner(self):
        researcher = self.make_researcher(ResearchDomain.GENERAL)
        with (
            patch(
                "gpt_researcher.skills.researcher.get_search_results",
                new=AsyncMock(return_value=[]),
            ),
            patch(
                "gpt_researcher.skills.researcher.railway_planner.plan",
                new=AsyncMock(),
            ) as domain_planner,
            patch(
                "gpt_researcher.skills.researcher.plan_research_outline",
                new=AsyncMock(return_value=["generic"]),
            ) as generic_planner,
        ):
            result = await ResearchConductor(researcher).plan_research("query")

        self.assertEqual(result, ["generic"])
        generic_planner.assert_awaited_once()
        domain_planner.assert_not_awaited()


if __name__ == "__main__":
    unittest.main()
