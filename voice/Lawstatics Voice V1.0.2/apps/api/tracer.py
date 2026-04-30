"""Pipeline tracer — toggle with TRACE_ENABLED env var to see per-stage latency in the terminal.

Usage inside a request handler:

    trace = PipelineTrace("vapi-call-abc123")
    with trace.span("json_parse", body_size=1247):
        body = await request.json()
    ...
    trace.print_report()

Future placeholders:
    - context_retrieval : lawDB / lawyerDB vector lookups
    - prompt_injection  : dynamic system prompt assembly
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Any, Generator

from contextlib import contextmanager

from .config import settings


# ── Span ─────────────────────────────────────────────────────────────────────


@dataclass(slots=True)
class Span:
    name: str
    start_ns: int = 0
    end_ns: int = 0
    metadata: dict[str, Any] = field(default_factory=dict)

    @property
    def duration_ms(self) -> float:
        return (self.end_ns - self.start_ns) / 1_000_000


# ── PipelineTrace ────────────────────────────────────────────────────────────


class PipelineTrace:
    """Collects Span entries for a single webhook request and prints a report."""

    def __init__(self, call_id: str = "", event_type: str = "") -> None:
        self.call_id = call_id
        self.event_type = event_type
        self.spans: list[Span] = []
        self._trace_start_ns = time.perf_counter_ns()

    def __enter__(self) -> PipelineTrace:
        return self

    def __exit__(self, *exc: object) -> None:
        self.print_report()

    @contextmanager
    def span(self, name: str, **meta: Any) -> Generator[Span, None, None]:
        """Context manager that times a pipeline stage.

        Example::

            with trace.span("intake_extraction", fields_extracted=3):
                patch = extract_state_patch(text, call.state)
        """
        s = Span(name=name, start_ns=time.perf_counter_ns(), metadata=meta)
        try:
            yield s
        finally:
            s.end_ns = time.perf_counter_ns()
            self.spans.append(s)

    def total_ms(self) -> float:
        return (time.perf_counter_ns() - self._trace_start_ns) / 1_000_000

    # ── Formatted output ─────────────────────────────────────────────────

    def print_report(self) -> None:
        """Print a formatted latency table to stdout if tracing is enabled."""
        if not settings.trace_enabled:
            return

        total = self.total_ms()
        col_stage = 28
        col_dur = 12
        col_detail = 50
        width = col_stage + col_dur + col_detail + 7  # borders + padding

        lines: list[str] = []
        lines.append("")
        lines.append("╔" + "═" * (width - 2) + "╗")
        header = f"PIPELINE TRACE — {self.event_type:<20s}  call {self.call_id[:20]}"
        lines.append("║ " + header.ljust(width - 4) + " ║")
        lines.append("╠" + "═" * col_stage + "╦" + "═" * col_dur + "╦" + "═" * (col_detail + 3) + "╣")
        lines.append(
            "║ " + "Stage".ljust(col_stage - 2) + " ║ "
            + "Duration".ljust(col_dur - 2) + " ║ "
            + "Detail".ljust(col_detail + 1) + "║"
        )
        lines.append("╠" + "═" * col_stage + "╬" + "═" * col_dur + "╬" + "═" * (col_detail + 3) + "╣")

        for s in self.spans:
            detail = ", ".join(f"{k}={v}" for k, v in s.metadata.items())
            detail = detail[:col_detail] if detail else ""
            dur_str = f"{s.duration_ms:>8.1f} ms"
            lines.append(
                "║ " + s.name.ljust(col_stage - 2) + " ║ "
                + dur_str.ljust(col_dur - 2) + " ║ "
                + detail.ljust(col_detail + 1) + "║"
            )

        lines.append("╠" + "═" * col_stage + "╬" + "═" * col_dur + "╬" + "═" * (col_detail + 3) + "╣")
        total_str = f"{total:>8.1f} ms"
        lines.append(
            "║ " + "TOTAL".ljust(col_stage - 2) + " ║ "
            + total_str.ljust(col_dur - 2) + " ║ "
            + "← server-side only".ljust(col_detail + 1) + "║"
        )
        lines.append("╚" + "═" * col_stage + "╩" + "═" * col_dur + "╩" + "═" * (col_detail + 3) + "╝")

        print("\n".join(lines), flush=True)


# ── Placeholder stages (for future use) ─────────────────────────────────────
#
#  When you add lawDB / lawyerDB vector retrieval or dynamic prompt injection,
#  wrap them with trace.span() like so:
#
#      with trace.span("context_retrieval", db="lawDB", chunks=5):
#          results = lawdb.query(query_text, top_k=5)
#
#      with trace.span("prompt_injection", token_count=1200):
#          system_prompt = build_dynamic_prompt(state, results)
#
"""Placeholder for future pipeline stages:

- context_retrieval : lawDB / lawyerDB vector lookups
- prompt_injection  : dynamic system prompt assembly per-turn
- conversation_ctx  : conversation history / context window management
"""
""", "TargetFile": "c:\\Users\\User\\Desktop\\Lawstatics voice\\Lawstatics Voice V1.0.2\\apps\\api\\tracer.py"""
