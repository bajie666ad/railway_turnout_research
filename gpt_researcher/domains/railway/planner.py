"""Railway fault-diagnosis research planner."""

import logging

import json_repair

from ...llm_provider.generic.base import ReasoningEfforts
from ...utils.enum import ResearchIntent
from ...utils.llm import create_chat_completion
from .models import ResearchPlan
from .prompts import EVIDENCE_FIELDS, build_planner_prompt

logger = logging.getLogger(__name__)


_HARDWARE_KEYWORDS = ("传感器", "采集卡", "采样", "麦克风", "硬件", "设备", "sensor")
_METHOD_KEYWORDS = ("模型", "特征", "融合", "损失函数", "网络", "训练", "method")


def _fallback_intent(query: str) -> ResearchIntent:
    lowered = query.lower()
    if any(keyword in lowered for keyword in _HARDWARE_KEYWORDS):
        return ResearchIntent.HARDWARE_SURVEY
    if any(keyword in lowered for keyword in _METHOD_KEYWORDS):
        return ResearchIntent.METHOD_ANALYSIS
    return ResearchIntent.LITERATURE_REVIEW


def build_fallback_plan(query: str) -> ResearchPlan:
    intent = _fallback_intent(query)
    focus = {
        ResearchIntent.HARDWARE_SURVEY: [
            "传感器类型、具体型号与安装位置",
            "测量信号、灵敏度与量程",
            "采样频率与数据采集设备",
            "供电、通信协议及计算机连接方式",
            "实验环境与硬件配置局限",
        ],
        ResearchIntent.METHOD_ANALYSIS: [
            "模型输入与数据预处理",
            "特征提取与特征融合",
            "网络模块、损失函数与训练流程",
            "数据集与实验设置",
            "对比方法、实验指标与模型局限",
        ],
        ResearchIntent.LITERATURE_REVIEW: [
            "研究对象与信号模态",
            "数据来源与故障类别",
            "模型方法与对比方法",
            "实验指标与主要创新",
            "现有研究局限与研究空白",
        ],
    }[intent]
    return ResearchPlan(
        intent=intent,
        sub_queries=[f"{query} {item}" for item in focus],
        expected_evidence_fields=EVIDENCE_FIELDS[intent],
    )


async def plan(
    query: str,
    initial_search_results: list[dict],
    cfg,
    cost_callback=None,
    **kwargs,
) -> ResearchPlan:
    try:
        response = await create_chat_completion(
            model=cfg.strategic_llm_model,
            messages=[
                {
                    "role": "user",
                    "content": build_planner_prompt(query, initial_search_results),
                }
            ],
            llm_provider=cfg.strategic_llm_provider,
            max_tokens=cfg.strategic_token_limit,
            llm_kwargs=cfg.llm_kwargs,
            reasoning_effort=ReasoningEfforts.Medium.value,
            cost_callback=cost_callback,
            **kwargs,
        )
        return ResearchPlan.model_validate(json_repair.loads(response))
    except Exception as exc:
        logger.warning("Railway planner failed; using fallback plan: %s", exc)
        return build_fallback_plan(query)
