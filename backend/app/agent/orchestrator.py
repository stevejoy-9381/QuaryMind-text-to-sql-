"""Explicit state machine orchestrator for natural language retail analytics queries.

Transitions through an explicit sequence of states:
ROUTE -> CLARIFY (optional) -> RETRIEVE -> GENERATE -> VALIDATE -> EXECUTE -> REPAIR (max 3) -> EXPLAIN -> DONE / FAILED.

No LangChain or LangGraph dependencies. Every transition emits structured AgentEvents.
"""

from dataclasses import dataclass, field
import json
import time
from typing import Any, Generator, Optional

import uuid

from app.agent.clarifier import (
    Clarification,
    build_clarification,
    save_paused_run,
    delete_paused_run,
    get_paused_run,
)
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
        run_id: Optional[str] = None,
    ) -> None:
        """Initialize an AgentRun instance.
        
        Args:
            question: User analytics query.
            history: Optional conversation message history.
            provider: LLMProvider instance (defaults to GroqProvider).
            retriever_top_k: Number of semantic columns to retrieve.
            retrieved_context: Optional pre-seeded schema context (bypasses neural retrieval when supplied).
            run_id: Optional unique execution identifier.
        """
        self.run_id: str = run_id or str(uuid.uuid4())[:8]
        self.question = question
        self.history = history or []
        self.provider = provider or GroqProvider()
        self.retriever_top_k = retriever_top_k

        self.state: str = "ROUTE"
        self.has_clarified: bool = False
        self.chosen_option: Optional[str] = None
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
        if route_decision.kind == "AMBIGUOUS" and not self.has_clarified:
            self.state = "CLARIFY"
            self.has_clarified = True
            yield AgentEvent("step", {"step": "CLARIFY", "message": "Query requires user clarification"})

            clarification = build_clarification(
                question=self.question,
                context=self.retrieved_context,
                provider=self.provider,
            )

            # Emit clarify event
            yield AgentEvent("clarify", {
                "run_id": self.run_id,
                "question": clarification.prompt_text,
                "options": clarification.options,
                "default_option": clarification.default_option,
                "original_query": self.question,
                "metric_keys": clarification.metric_keys,
            })

            # Store paused run in app database with 10-minute expiry
            state_data = {
                "run_id": self.run_id,
                "question": self.question,
                "has_clarified": self.has_clarified,
                "history": self.history,
                "counters": self.counters.to_dict(),
                "retriever_top_k": self.retriever_top_k,
            }
            save_paused_run(
                run_id=self.run_id,
                question=self.question,
                clarification=clarification,
                state_data=state_data,
                ttl_seconds=600,
            )

            self.state = "PAUSED"
            yield AgentEvent("step", {
                "step": "CLARIFY",
                "message": f"Run paused awaiting user selection: {clarification.prompt_text} (run_id={self.run_id})",
            })
            return

        yield from self._run_downstream(start_time=start_time)

    def _run_downstream(self, start_time: Optional[float] = None) -> Generator[AgentEvent, None, None]:
        """Execute states 3-9: RETRIEVE -> GENERATE -> VALIDATE -> EXECUTE -> REPAIR -> EXPLAIN -> DONE / FAILED."""
        if start_time is None:
            start_time = time.perf_counter()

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

    def resume(
        self,
        chosen_option: str,
        conn_url: Optional[str] = None,
    ) -> Generator[AgentEvent, None, None]:
        """Resume a paused agent run with the user's selected clarification option.
        
        Args:
            chosen_option: The option string chosen by the user from the clarification choices.
            conn_url: Optional app database URL override.

        Yields:
            AgentEvents continuing from RETRIEVE through to DONE or FAILED.
        """
        if self.state != "PAUSED":
            raise RuntimeError(f"Cannot resume run in state '{self.state}'; expected 'PAUSED'")

        # Clean up paused record from database
        delete_paused_run(self.run_id, conn_url=conn_url)
        self.chosen_option = chosen_option

        # Rewrite the query to incorporate the chosen option
        clean_opt = chosen_option.strip()
        if clean_opt.lower().startswith("by "):
            clean_opt = clean_opt[3:]

        if "?" in self.question:
            base_q = self.question.rstrip("?").strip()
            self.question = f"{base_q} by {clean_opt}?"
        else:
            self.question = f"{self.question} by {clean_opt}"

        yield AgentEvent("step", {
            "step": "RESUME",
            "message": f"Resumed run with choice: '{chosen_option}'. Rewritten query: '{self.question}'",
        })

        yield from self._run_downstream()


def resume_paused_run(
    run_id: str,
    chosen_option: str,
    provider: Optional[LLMProvider] = None,
    retrieved_context: Optional[RetrievedContext] = None,
    conn_url: Optional[str] = None,
) -> Generator[AgentEvent, None, None]:
    """Retrieve and resume a stored paused run from the database by run_id.
    
    Args:
        run_id: Unique execution identifier for the paused run.
        chosen_option: User's selected clarification option.
        provider: Optional LLM provider instance.
        retrieved_context: Optional pre-seeded schema context.
        conn_url: Optional database connection URL.

    Yields:
        AgentEvents as the resumed run continues through to completion.
    """
    record = get_paused_run(run_id, conn_url=conn_url)
    if not record:
        raise ValueError(f"Paused run '{run_id}' has expired or does not exist.")

    state_data = record["state_data"]
    run = AgentRun(
        question=state_data["question"],
        history=state_data.get("history", []),
        provider=provider,
        retriever_top_k=state_data.get("retriever_top_k", 12),
        retrieved_context=retrieved_context,
        run_id=run_id,
    )
    run.has_clarified = state_data.get("has_clarified", True)
    run.state = "PAUSED"
    if "counters" in state_data:
        run.counters.tokens = state_data["counters"].get("tokens", 0)
        run.counters.llm_calls = state_data["counters"].get("llm_calls", 0)
        run.counters.repairs = state_data["counters"].get("repairs", 0)
        run.counters.total_ms = state_data["counters"].get("total_ms", 0.0)

    yield from run.resume(chosen_option, conn_url=conn_url)

