from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class TestConfig:
    total_requests: int
    max_concurrency: int
    repetitions: int = 1
    interval_ms: int = 0
    simultaneous_start: bool = False
    repeat_until_stopped: bool = False
    repetition_interval_ms: int = 0

    def __post_init__(self) -> None:
        if self.total_requests <= 0:
            raise ValueError("A quantidade total deve ser maior que zero.")
        if self.max_concurrency <= 0:
            raise ValueError("A concorrencia deve ser maior que zero.")
        if self.max_concurrency > self.total_requests:
            raise ValueError("A concorrencia nao pode exceder o total por repeticao.")
        if self.repetitions <= 0:
            raise ValueError("O numero de repeticoes deve ser maior que zero.")
        if self.interval_ms < 0:
            raise ValueError("O intervalo nao pode ser negativo.")
        if self.repetition_interval_ms < 0:
            raise ValueError("O intervalo entre repeticoes nao pode ser negativo.")
        if self.repeat_until_stopped and self.repetition_interval_ms == 0:
            raise ValueError(
                "A repeticao continua requer um intervalo maior que zero."
            )

    @property
    def total_planned(self) -> int | None:
        if self.repeat_until_stopped:
            return None
        return self.total_requests * self.repetitions
