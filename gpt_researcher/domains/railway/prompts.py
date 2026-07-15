"""Prompts and evidence priorities for railway-domain planning."""

import json

from ...utils.enum import ResearchIntent


EVIDENCE_FIELDS = {
    ResearchIntent.HARDWARE_SURVEY: [
        "sensor_types",
        "sensor_models",
        "signal_modalities",
        "sampling_rates",
        "sensitivity_and_range",
        "acquisition_devices",
        "power_supply",
        "communication_methods",
        "computer_connections",
        "installation_positions",
        "experimental_environment",
    ],
    ResearchIntent.METHOD_ANALYSIS: [
        "model_inputs",
        "preprocessing_methods",
        "feature_extraction_methods",
        "fusion_methods",
        "network_modules",
        "loss_functions",
        "training_process",
        "dataset_names",
        "experimental_settings",
        "limitations",
    ],
    ResearchIntent.PAPER_COMPARISON: [
        "research_object",
        "signal_modalities",
        "data_sources",
        "fault_categories",
        "model_names",
        "comparison_methods",
        "metrics",
        "innovations",
        "limitations",
    ],
    ResearchIntent.LITERATURE_REVIEW: [
        "research_object",
        "signal_modalities",
        "data_sources",
        "fault_categories",
        "model_names",
        "metrics",
        "innovations",
        "limitations",
    ],
    ResearchIntent.EXPERIMENT_DESIGN: [
        "research_object",
        "sensor_models",
        "sampling_rates",
        "dataset_names",
        "fault_categories",
        "experimental_settings",
        "metrics",
    ],
}


def build_planner_prompt(query: str, initial_search_results: list[dict]) -> str:
    context = json.dumps(initial_search_results[:5], ensure_ascii=False, default=str)
    return f"""You are planning an evidence-based railway fault-diagnosis study.

Classify the research intent as exactly one of:
literature_review, method_analysis, paper_comparison, hardware_survey, experiment_design.

Generate 5 to 8 focused academic search queries. Hardware surveys must cover sensors,
models, measured signals, sampling, acquisition, communication and installation.
Method analyses must cover inputs, preprocessing, features, fusion, network modules,
loss, training, datasets, experiments and limitations. Literature reviews and paper
comparisons must cover objects, modalities, data, fault classes, methods, baselines,
metrics, innovations and limitations. Do not invent facts from general knowledge.

Question: {query}
Initial search results: {context}

Return only JSON with keys intent, sub_queries and expected_evidence_fields.
"""
