"""Explicit state machine orchestrator for natural language retail analytics queries.

Transitions through an explicit sequence of states:
ROUTE -> CLARIFY (optional) -> RETRIEVE -> GENERATE -> VALIDATE -> EXECUTE -> REPAIR (max 3) -> EXPLAIN -> DONE / FAILED.

No LangChain or LangGraph dependencies. Every transition emits structured AgentEvents.
"""

from dataclasses import dataclass, field
import json
import time
from typing import Any, Generator, Optional

from app.agent.generator import GeneratedSQL, GenerationFormatError, generate_sql
from app.agent.llm import LLMProvider, GroqProvider
from app.agent.prompts import CLARIFIER, EXPLAINER, ROUTER, SQL_REPAIR
from app.agent.retriever import RetrievedContext, retrieve
from app.agent.router import RouteDecision, classify, OUT_OF_SCOPE_REFUSAL
from app.db.executor import ExecutionError, ExecutionResult, execute_sql
from app.security.input_guard import guard_input
from app.security.validator import validate


@dataclass
class AgentEvent:
    """Event yielded by the state machine during agent execution.
    
    Attributes:
        type: Event category ('step', 'clarify', 'sql', 'rows', 'chart', 'explanation', 'error', 'done').
        payload: Event-specific metadata or payload payload.
        timestamp: Epoch timestamp when event was emitted.
    """
    type: str
    payload: dict[str, Any]
    timestamp: float = field(default_factory=time.time)

    def __getitem__(self, item: str) -> Any:
        return getattr(self, item)


@dataclass
class RunCounters:
    """Per-run execution metrics."""
    tokens: int = 0
    llm_calls: int = 0
    repairs: int = 0
    total_ms: float = 0.0

    def to_dict(self) -> dict[str, Any]:
        return {
            "tokens": self.tokens,
            "llm_calls": self.llm_calls,
            "repairs": self.repairs,
            "total_ms": self.total_ms,
        }


class AgentRun:
    """Explicit state machine orchestrating SQL generation, validation, execution, and repair."""

    MAX_REPAIRS = 3

    def __init__(
        self,
        question: str,
        history: Optional[list[dict[str, str]]] = None,
        provider: Optional[LLMProvider] = None,
        retriever_top_k: int = 12,
        retrieved_context: Optional[RetrievedContext] = None,
    ) -> None:
        """Initialize an AgentRun instance.
        
        Args:
            question: User analytics query.
            history: Optional conversation message history.
            provider: LLMProvider instance (defaults to GroqProvider).
            retriever_top_k: Number of semantic columns to retrieve.
            retrieved_context: Optional pre-seeded schema context (bypasses neural retrieval when supplied).
        """
        self.question = question
        self.history = history or []
        self.provider = provider or GroqProvider()
        self.retriever_top_k = retriever_top_k

        self.state: str = "ROUTE"
        self.steps_history: list[dict[str, Any]] = []
        self.counters = RunCounters()

        self.retrieved_context: Optional[RetrievedContext] = retrieved_context
        self.current_sql: Optional[str] = None
        self.best_sql: Optional[str] = None
        self.execution_result: Optional[ExecutionResult] = None
        self.last_error_message: Optional[str] = None

    def _call_llm(self, system: str, prompt: str, temperature: float = 0.0) -> str:
        """Helper to invoke LLM provider and track token and call counters."""
        self.counters.llm_calls += 1
        result = self.provider.complete(system=system, user=prompt, temperature=temperature)
        self.counters.tokens += result.input_tokens + result.output_tokens
        return result.text

    def _repair_sql(self, failed_sql: str, error_code: str, error_message: str) -> str:
        """Invoke SQL_REPAIR prompt template to fix invalid or failing SQL."""
        context_str = self.retrieved_context.format_for_prompt() if self.retrieved_context else ""
        prompt = SQL_REPAIR.format(
            failed_sql=failed_sql,
            error_message=f"[{error_code}] {error_message}",
            schema_ddl=context_str,
        )

        system_instruction = (
            "You are a PostgreSQL repair expert for Charminar Mart retail chain. "
            "Output ONLY the corrected SQL query inside a ```sql ... ``` block or as a raw SELECT query."
        )

        raw_output = self._call_llm(system=system_instruction, prompt=prompt, temperature=0.0)

        # Extract SQL from response (handle code fences or raw SQL)
        cleaned = raw_output.strip()
        if "```sql" in cleaned:
            parts = cleaned.split("```sql")
            if len(parts) > 1:
                cleaned = parts[1].split("```")[0].strip()
        elif "```" in cleaned:
            parts = cleaned.split("```")
            if len(parts) > 1:
                cleaned = parts[1].split("```")[0].strip()
        elif cleaned.startswith("{") and "sql" in cleaned:
            try:
                data = json.loads(cleaned)
                cleaned = data.get("sql", cleaned).strip()
            except Exception:
                pass

        return cleaned

    def _infer_chart(self, exec_res: ExecutionResult) -> dict[str, Any]:
        """Infer recommended chart visualization keys based on result column types."""
        cols = exec_res.columns
        x_key = cols[0]["name"]
        y_keys = [c["name"] for c in cols[1:] if "int" in c["type"] or "numeric" in c["type"] or "float" in c["type"]]

        if not y_keys and len(cols) > 1:
            y_keys = [cols[1]["name"]]

        return {
            "chart_type": "bar" if len(exec_res.rows) <= 20 else "line",
            "x_key": x_key,
            "y_keys": y_keys,
            "title": f"Results for: {self.question[:50]}",
        }

    def _explain_results(self, question: str, sql: str, exec_res: ExecutionResult) -> str:
        """Call EXPLAINER prompt to synthesize executive insights from database rows."""
        sample_rows_str = str(exec_res.rows[:10])
        summary = (
            f"Returned {exec_res.row_count} rows across columns "
            f"({', '.join(c['name'] for c in exec_res.columns)}). "
            f"Sample data: {sample_rows_str}"
        )

        prompt = EXPLAINER.format(
            user_query=question,
            sql_query=sql,
            result_summary=summary,
        )

        system_instruction = (
            "You are a senior business intelligence analyst for Charminar Mart. "
            "Explain the database results in clear, professional business English."
        )

        return self._call_llm(system=system_instruction, prompt=prompt, temperature=0.0)

    def run(self) -> Generator[AgentEvent, None, None]:
        """Execute state machine transitions yielding AgentEvents until DONE or FAILED."""
        start_time = time.perf_counter()

        # ======================================================================
        # 1. STATE: ROUTE
        # ======================================================================
        self.state = "ROUTE"
        yield AgentEvent("step", {"step": "ROUTE", "message": f"Evaluating question: {self.question}"})

        # Security check input prompt
        guard_check = guard_input(self.question)
        if not guard_check.is_safe:
            self.state = "FAILED"
            yield AgentEvent("error", {
                "message": guard_check.refusal_reason or "Input prompt rejected by security guard",
                "code": "INPUT_GUARD_REJECTION",
            })
            self.counters.total_ms = round((time.perf_counter() - start_time) * 1000.0, 2)
            yield AgentEvent("done", {"status": "FAILED", "counters": self.counters.to_dict()})
            return

        # Classify question via router (rules + LLM confirmation)
        route_decision = classify(
            question=self.question,
            history=self.history,
            provider=self.provider,
            call_llm=self._call_llm,
        )
        yield AgentEvent("step", {
            "step": "ROUTE",
            "message": f"Classified question as {route_decision.kind} ({route_decision.reason})",
        })

        # DO NOT answer OUT_OF_SCOPE questions; return a polite refusal
        if route_decision.kind == "OUT_OF_SCOPE":
            self.state = "DONE"
            yield AgentEvent("explanation", {
                "explanation": OUT_OF_SCOPE_REFUSAL,
                "summary": "Out of scope query politely declined",
            })
            self.counters.total_ms = round((time.perf_counter() - start_time) * 1000.0, 2)
            yield AgentEvent("done", {"status": "DONE", "counters": self.counters.to_dict()})
            return

        # ======================================================================
        # 2. STATE: CLARIFY (optional)
        # ======================================================================
        if route_decision.kind == "AMBIGUOUS":
            self.state = "CLARIFY"
            yield AgentEvent("step", {"step": "CLARIFY", "message": "Query requires user clarification"})

            clarify_prompt = CLARIFIER.format(
                user_query=self.question,
                ambiguity_reason=route_decision.reason,
                candidate_interpretations="Order frequency vs Total spending vs Margin",
            )
            clarification_text = self._call_llm(
                system="You are the friendly retail analytics assistant. Formulate a clarifying question.",
                prompt=clarify_prompt,
            )

            yield AgentEvent("clarify", {"question": clarification_text, "original_query": self.question})
            self.state = "DONE"
            self.counters.total_ms = round((time.perf_counter() - start_time) * 1000.0, 2)
            yield AgentEvent("done", {"status": "DONE", "counters": self.counters.to_dict()})
            return

        # ======================================================================
        # 3. STATE: RETRIEVE
        # ======================================================================
        self.state = "RETRIEVE"
        yield AgentEvent("step", {"step": "RETRIEVE", "message": "Retrieving semantic schema and metric context"})

        if self.retrieved_context is None:
            self.retrieved_context = retrieve(self.question, top_k_columns=self.retriever_top_k)
        tables_list = ", ".join(self.retrieved_context.tables)
        yield AgentEvent("step", {"step": "RETRIEVE", "message": f"Retrieved tables: {tables_list}"})

        # ======================================================================
        # 4. STATE: GENERATE
        # ======================================================================
        self.state = "GENERATE"
        yield AgentEvent("step", {"step": "GENERATE", "message": "Generating PostgreSQL query"})

        try:
            generated = generate_sql(
                question=self.question,
                context=self.retrieved_context,
                history=self.history,
                provider=self.provider,
            )
            self.current_sql = generated.sql
            self.best_sql = generated.sql
            yield AgentEvent("sql", {
                "sql": generated.sql,
                "reasoning": generated.reasoning,
                "assumptions": generated.assumptions,
            })
        except GenerationFormatError as gen_err:
            # If generation output failed formatting, set empty to trigger validation rejection and repair
            self.current_sql = ""
            self.last_error_message = f"Generation JSON format error: {str(gen_err)}"

        # ======================================================================
        # 5. VALIDATE / 6. EXECUTE / 7. REPAIR LOOP
        # ======================================================================
        while True:
            # --- 5. STATE: VALIDATE ---
            self.state = "VALIDATE"
            yield AgentEvent("step", {"step": "VALIDATE", "message": "Validating SQL against security rules"})

            val_res = validate(
                self.current_sql or "",
                allowed_tables=self.retrieved_context.tables if self.retrieved_context else None,
                allowed_columns=self.retrieved_context.columns if self.retrieved_context else None,
            )

            if not val_res.ok:
                error_msg = "; ".join(val_res.reasons)
                self.last_error_message = error_msg
                yield AgentEvent("step", {"step": "VALIDATE", "message": f"Validation rejected: {error_msg}"})

                if self.counters.repairs < self.MAX_REPAIRS:
                    self.counters.repairs += 1
                    self.state = "REPAIR"
                    retry_label = "once" if self.counters.repairs == 1 else f"{self.counters.repairs} times"
                    yield AgentEvent("step", {
                        "step": "REPAIR",
                        "message": f"Retried {retry_label}: fixing validation error ({error_msg})",
                    })

                    repaired_sql = self._repair_sql(
                        failed_sql=self.current_sql or "",
                        error_code="VALIDATION_REJECTION",
                        error_message=error_msg,
                    )
                    self.current_sql = repaired_sql
                    yield AgentEvent("sql", {"sql": self.current_sql, "repair_attempt": self.counters.repairs})
                    continue
                else:
                    self.state = "FAILED"
                    yield AgentEvent("error", {
                        "message": f"Query failed validation after {self.counters.repairs} repairs: {error_msg}",
                        "best_sql": self.best_sql or self.current_sql,
                    })
                    break

            # Validated query successfully
            self.current_sql = val_res.rewritten_sql
            self.best_sql = self.current_sql
            yield AgentEvent("step", {"step": "VALIDATE", "message": "SQL passed validation"})

            # --- 6. STATE: EXECUTE ---
            self.state = "EXECUTE"
            yield AgentEvent("step", {"step": "EXECUTE", "message": "Executing query in read-only transaction"})

            exec_res = execute_sql(self.current_sql or "")

            if isinstance(exec_res, ExecutionError):
                error_msg = f"[{exec_res.code}] {exec_res.message}"
                self.last_error_message = error_msg
                yield AgentEvent("step", {"step": "EXECUTE", "message": f"Execution error: {error_msg}"})

                if self.counters.repairs < self.MAX_REPAIRS:
                    self.counters.repairs += 1
                    self.state = "REPAIR"
                    retry_label = "once" if self.counters.repairs == 1 else f"{self.counters.repairs} times"
                    yield AgentEvent("step", {
                        "step": "REPAIR",
                        "message": f"Retried {retry_label}: fixed {exec_res.code} ({exec_res.message})",
                    })

                    repaired_sql = self._repair_sql(
                        failed_sql=self.current_sql or "",
                        error_code=exec_res.code,
                        error_message=exec_res.message,
                    )
                    self.current_sql = repaired_sql
                    yield AgentEvent("sql", {"sql": self.current_sql, "repair_attempt": self.counters.repairs})
                    continue
                else:
                    self.state = "FAILED"
                    yield AgentEvent("error", {
                        "message": f"Query execution failed after {self.counters.repairs} repairs: {error_msg}",
                        "best_sql": self.best_sql or self.current_sql,
                    })
                    break

            # Execution succeeded
            self.execution_result = exec_res
            yield AgentEvent("step", {
                "step": "EXECUTE",
                "message": f"Execution succeeded: {exec_res.row_count} rows in {exec_res.duration_ms}ms",
            })
            yield AgentEvent("rows", {
                "columns": exec_res.columns,
                "rows": exec_res.rows,
                "row_count": exec_res.row_count,
                "truncated": exec_res.truncated,
                "duration_ms": exec_res.duration_ms,
            })

            # Emit chart event if suitable
            if len(exec_res.columns) >= 2 and exec_res.row_count > 0:
                yield AgentEvent("chart", self._infer_chart(exec_res))

            # --- 8. STATE: EXPLAIN ---
            self.state = "EXPLAIN"
            yield AgentEvent("step", {"step": "EXPLAIN", "message": "Generating business explanation of data"})

            explanation_text = self._explain_results(
                question=self.question,
                sql=self.current_sql or "",
                exec_res=exec_res,
            )
            yield AgentEvent("explanation", {"explanation": explanation_text})

            self.state = "DONE"
            break

        # ======================================================================
        # 9. STATE: DONE / FAILED
        # ======================================================================
        self.counters.total_ms = round((time.perf_counter() - start_time) * 1000.0, 2)
        yield AgentEvent("done", {
            "status": self.state,
            "counters": self.counters.to_dict(),
            "best_sql": self.best_sql or self.current_sql,
        })
