"""Shared metric rules for evaluator outputs and public result summaries."""

import math

from livebench.contracts import Benchmark, Metric, TopicResult


def check_metrics(values: dict[str, float], metrics: dict[str, Metric]) -> None:
    for key, value in values.items():
        if key not in metrics:
            raise ValueError(f"Unknown metric: {key}")
        unit = metrics[key].unit
        if unit == "percentage" and value > 100:
            raise ValueError(f"Percentage outside 0–100: {key}")
        if unit == "count" and not value.is_integer():
            raise ValueError(f"Count must be a whole number: {key}")


def check_topics(topics: list[TopicResult], manifest: Benchmark, items: int) -> None:
    if len({topic.id for topic in topics}) != len(topics):
        raise ValueError("Duplicate topic IDs")
    for topic in topics:
        if topic.items > items:
            raise ValueError("Topic coverage exceeds the cohort size")
        check_metrics(topic.metrics, manifest.topic_metrics)


def check_aggregate(metrics: dict[str, float], manifest: Benchmark, items: int) -> None:
    check_metrics(metrics, manifest.metrics)
    if manifest.primary_metric not in metrics:
        raise ValueError("Missing primary metric")
    if manifest.ranking_count_metric is not None:
        count = metrics.get(manifest.ranking_count_metric)
        if (
            count is None
            or count > items
            or not math.isclose(
                metrics[manifest.primary_metric], count / items * 100, abs_tol=0.051
            )
        ):
            raise ValueError("Ranking percentage is inconsistent with the correct count")
