from prometheus_client import CollectorRegistry, Counter, Histogram


class OperationMetrics:
    """Process-local metrics for the two Calculator operations."""

    def __init__(self) -> None:
        self.registry = CollectorRegistry()
        completed = Counter(
            "calculator_operations_count",
            "Successfully completed Calculator operations.",
            ("operation",),
            registry=self.registry,
        )
        duration = Histogram(
            "calculator_operations_processing_seconds_total",
            "Successful Calculator processing time, including the response delay.",
            ("operation",),
            buckets=(1, 5, 10, 15, 20, 30, 45, 60, 65),
            registry=self.registry,
        )
        self._operations = {
            name: (completed.labels(operation=name), duration.labels(operation=name))
            for name in ("add", "multiply")
        }

    def record_success(self, operation: str, elapsed_seconds: float) -> None:
        completed, duration = self._operations[operation]
        completed.inc()
        duration.observe(elapsed_seconds)
