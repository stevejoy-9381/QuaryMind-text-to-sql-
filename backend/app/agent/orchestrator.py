"""Explicit state machine orchestrator for natural language retail analytics queries.

Transitions through an explicit sequence of states:
ROUTE -> CLARIFY (optional) -> RETRIEVE -> GENERATE -> VALIDATE -> EXECUTE -> REPAIR (max 3) -> EXPLAIN -> DONE / FAILED.
For MULTI_STEP / why-questions:
ROUTE -> PLAN -> [SUB_QUERY: GENERATE -> VALIDATE -> EXECUTE -> REPAIR]* (max 5) -> SYNTHESIZE -> DONE / FAILED.

No LangChain or LangGraph dependencies. Every transition emits structured AgentEvents.
"""

from dataclasses import dataclass, field
import json
import re
import time
from typing import Any, Generator, Optional, Union
import uuid

from app.agent.charts import recommend_chart
from app.agent.clarifier import (
    Clarification,
    build_clarification,
    save_paused_run,
    delete_paused_run,
    get_paused_run,
)
from app.agent.explainer import explain_result, explain_sql
from app.agent.generator import GeneratedSQL, GenerationFormatError, generate_sql
from app.agent.llm import LLMProvider, LLMResult, GroqProvider
from app.agent.planner import SubQuestion, plan
from app.agent.prompts import CLARIFIER, EXPLAINER, ROUTER, SQL_REPAIR
from app.agent.retriever import RetrievedContext, retrieve
from app.agent.router import RouteDecision, classify, OUT_OF_SCOPE_REFUSAL
from app.agent.synthesizer import synthesize
from app.db.executor import ExecutionError, ExecutionResult, execute_sql
from app.observability.tracing import AgentTrace, BaseSpan, start_trace
from app.security.access import (
    TABLE_SCHEMAS,
    build_role_refusal_message,
    check_forbidden_request,
    get_allowed_schema,
)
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
    input_tokens: int = 0
    output_tokens: int = 0
    llm_calls: int = 0
    repairs: int = 0
    total_ms: float = 0.0

    def to_dict(self) -> dict[str, Any]:
        return {
            "tokens": self.tokens,
            "input_tokens": self.input_tokens,
            "output_tokens": self.output_tokens,
            "llm_calls": self.llm_calls,
            "repairs": self.repairs,
            "total_ms": self.total_ms,
        }


class TrackingProvider(LLMProvider):
    """Wrapper around LLMProvider to enforce max LLM call hard limits and track token metrics."""

    def __init__(self, inner: LLMProvider, counters: RunCounters, max_calls: int = 12):
        self.inner = inner
        self.counters = counters
        self.max_calls = max_calls

    @property
    def model(self) -> str:
        return getattr(self.inner, "model", "llama-3.3-70b-versatile")

    def complete(
        self,
        system: str,
        user: str,
        temperature: float = 0.0,
        max_tokens: int = 4096,
    ) -> LLMResult:
        if self.counters.llm_calls >= self.max_calls:
            return LLMResult(
                text="",
                input_tokens=0,
                output_tokens=0,
                latency_ms=0.0,
                model="hard_limit_reached",
            )
        self.counters.llm_calls += 1
        res = self.inner.complete(system=system, user=user, temperature=temperature, max_tokens=max_tokens)
        self.counters.input_tokens += res.input_tokens
        self.counters.output_tokens += res.output_tokens
        self.counters.tokens += res.input_tokens + res.output_tokens
        return res


class AgentRun:
    """Explicit state machine orchestrating SQL generation, validation, execution, and repair."""

    MAX_REPAIRS = 3
    MAX_SUB_QUESTIONS = 5
    MAX_RUN_LLM_CALLS = 12

    def __init__(
        self,
        question: str,
        history: Optional[list[dict[str, str]]] = None,
        provider: Optional[LLMProvider] = None,
        retriever_top_k: int = 12,
        retrieved_context: Optional[RetrievedContext] = None,
        run_id: Optional[str] = None,
        user: Optional[Any] = None,
        trace_id: Optional[str] = None,
    ) -> None:
        """Initialize an AgentRun instance.
        
        Args:
            question: User analytics query.
            history: Optional conversation message history.
            provider: LLMProvider instance (defaults to GroqProvider).
            retriever_top_k: Number of semantic columns to retrieve.
            retrieved_context: Optional pre-seeded schema context (bypasses neural retrieval when supplied).
            run_id: Optional unique execution identifier.
            user: Optional user model, dictionary, or role string for RBAC authorization.
        """
        self.run_id: str = run_id or str(uuid.uuid4())[:8]
        self.question = question
        self.history = history or []
        self.counters = RunCounters()

        # WHY: Compute role permissions in code to enforce least-privilege table and column access
        self.user = user
        if user is not None:
            self.allowed_schema = get_allowed_schema(user)
            self.allowed_tables = self.allowed_schema.allowed_tables
            self.allowed_columns = self.allowed_schema.allowed_columns
        else:
            self.allowed_schema = None
            self.allowed_tables = None
            self.allowed_columns = None

        inner_provider = provider or GroqProvider()
        # Wrap provider in tracking provider so every call is recorded and hard-limited to 12
        self.provider = TrackingProvider(inner=inner_provider, counters=self.counters, max_calls=self.MAX_RUN_LLM_CALLS)
        self.retriever_top_k = retriever_top_k

        self.state: str = "ROUTE"
        self.has_clarified: bool = False
        self.chosen_option: Optional[str] = None
        self.steps_history: list[dict[str, Any]] = []

        self.retrieved_context: Optional[RetrievedContext] = retrieved_context
        self.current_sql: Optional[str] = None
        self.best_sql: Optional[str] = None
        self.execution_result: Optional[ExecutionResult] = None
        self.last_error_message: Optional[str] = None

        # Tracing integration: 1 trace per AgentRun, tagged with role (never email)
        self.trace: AgentTrace = start_trace(
            run_id=self.run_id,
            question=self.question,
            user=self.user,
            trace_id=trace_id,
        )
        self.trace_id: str = self.trace.trace_id
        self.cost_usd: float = 0.0

    def _finalize_trace(
        self,
        status: str,
        error_message: Optional[str] = None,
        route_decision: Optional[str] = None,
    ) -> float:
        """Conclude root AgentTrace recording tokens, model, latency, repairs, status, and cost."""
        model_name = getattr(self.provider, "model", None) or "llama-3.3-70b-versatile"
        try:
            cost = self.trace.finish_run(
                status=status,
                tokens=self.counters.tokens,
                input_tokens=self.counters.input_tokens,
                output_tokens=self.counters.output_tokens,
                model=model_name,
                latency_ms=self.counters.total_ms,
                repair_count=self.counters.repairs,
                best_sql=self.best_sql or self.current_sql,
                error_message=error_message or self.last_error_message,
                route_decision=route_decision,
            )
            self.cost_usd = cost
            return cost
        except Exception:
            return 0.0

    def _call_llm(self, system: str, prompt: str, temperature: float = 0.0) -> str:
        """Helper to invoke LLM provider and track token and call counters."""
        result = self.provider.complete(system=system, user=prompt, temperature=temperature)
        return result.text

    def _repair_sql(
        self,
        failed_sql: str,
        error_code: str,
        error_message: str,
        context: Optional[RetrievedContext] = None,
    ) -> str:
        """Invoke SQL_REPAIR prompt template to fix invalid or failing SQL."""
        ctx = context or self.retrieved_context
        context_str = ctx.format_for_prompt() if ctx else ""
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

    def _infer_chart(self, exec_res: ExecutionResult) -> Optional[dict[str, Any]]:
        """Infer recommended chart specification based on result column types and shape."""
        spec = recommend_chart(
            columns=exec_res.columns,
            rows=exec_res.rows,
            title=f"Results for: {self.question[:50]}",
        )
        if spec.kind == "table":
            return None
        payload = spec.to_dict()
        # Ensure backward compatibility with UI expecting chart_type, x_key, y_keys
        payload["chart_type"] = spec.kind
        payload["x_key"] = spec.x
        payload["y_keys"] = [spec.y] if isinstance(spec.y, str) else (spec.y or [])
        return payload

    def _explain_results(self, question: str, sql: str, exec_res: ExecutionResult) -> str:
        """Call explain_result to synthesize executive insights from database rows."""
        return explain_result(
            question=question,
            sql=sql,
            result=exec_res,
            assumptions=[],
            provider=self.provider,
            call_llm=self._call_llm,
        )

    def _run_query_pipeline(
        self,
        query_text: str,
        context: Optional[RetrievedContext] = None,
        is_sub_query: bool = False,
        sub_id: Optional[str] = None,
    ) -> Generator[AgentEvent, None, tuple[Optional[str], Optional[Union[ExecutionResult, ExecutionError]]]]:
        """Shared generate -> validate -> execute -> repair (max 3) pipeline."""
        tag = f" [{sub_id}]" if sub_id else ""
        current_sql: Optional[str] = None
        best_sql: Optional[str] = None

        # --- GENERATE ---
        if not is_sub_query:
            self.state = "GENERATE"
        self.trace.start_span("generate", input={"query": query_text, "sub_id": sub_id}, as_type="generation")
        yield AgentEvent("step", {"step": "GENERATE", "message": f"Generating PostgreSQL query{tag}", "sub_id": sub_id})

        if self.counters.llm_calls >= self.MAX_RUN_LLM_CALLS:
            self.trace.end_span("generate", output={"skipped": True, "reason": "limit_reached"})
            yield AgentEvent("step", {
                "step": "LIMIT",
                "message": f"LLM call limit ({self.MAX_RUN_LLM_CALLS}) reached; skipping generation{tag}",
                "sub_id": sub_id,
            })
            return (None, None)

        try:
            generated = generate_sql(
                question=query_text,
                context=context,
                history=self.history,
                provider=self.provider,
            )
            current_sql = generated.sql
            best_sql = generated.sql
            payload = {
                "sql": generated.sql,
                "reasoning": generated.reasoning,
                "assumptions": generated.assumptions,
            }
            if sub_id:
                payload["sub_id"] = sub_id
            self.trace.end_span("generate", output=payload)
            yield AgentEvent("sql", payload)
        except GenerationFormatError as gen_err:
            current_sql = ""
            self.last_error_message = f"Generation JSON format error: {str(gen_err)}"
            self.trace.end_span("generate", error=self.last_error_message)

        # --- VALIDATE / EXECUTE / REPAIR LOOP ---
        repairs_for_query = 0
        while True:
            # 1. VALIDATE
            if not is_sub_query:
                self.state = "VALIDATE"
            self.trace.start_span("validate", input={"sql": current_sql, "sub_id": sub_id}, as_type="guardrail")
            yield AgentEvent("step", {"step": "VALIDATE", "message": f"Validating SQL against security rules{tag}", "sub_id": sub_id})

            val_res = validate(
                current_sql or "",
                allowed_tables=self.allowed_tables if self.allowed_tables is not None else (context.tables if context else None),
                allowed_columns=self.allowed_columns if self.allowed_columns is not None else (context.columns if context else None),
            )

            if not val_res.ok:
                error_msg = "; ".join(val_res.reasons)
                self.last_error_message = error_msg
                self.trace.end_span("validate", output={"ok": False, "reasons": val_res.reasons}, error=error_msg)
                yield AgentEvent("step", {"step": "VALIDATE", "message": f"Validation rejected{tag}: {error_msg}", "sub_id": sub_id})

                # WHY: Immediately decline queries referencing role-restricted fields rather than attempting repair
                # Only decline if candidate is an authentic table/column in TABLE_SCHEMAS that is forbidden to this role
                all_known_tables = set(TABLE_SCHEMAS.keys())
                all_known_cols = {col for cols in TABLE_SCHEMAS.values() for col in cols}
                restricted_reasons = [r for r in val_res.reasons if "not allowed" in r or "not in the allowed" in r]
                if restricted_reasons and self.allowed_schema is not None:
                    restricted_field = None
                    for r in restricted_reasons:
                        match = re.search(r"'(.*?)'", r)
                        if match:
                            candidate = match.group(1).split(".")[-1]
                            if candidate in all_known_tables or candidate in all_known_cols:
                                restricted_field = match.group(1)
                                break
                    if restricted_field:
                        refusal_msg = build_role_refusal_message(self.allowed_schema.role_name, restricted_field)
                        if not is_sub_query:
                            self.state = "DONE"
                        yield AgentEvent("explanation", {
                            "explanation": refusal_msg,
                            "summary": f"Access to {restricted_field} is restricted for role {self.allowed_schema.role_name}",
                            "restricted_field": restricted_field,
                            "role": self.allowed_schema.role_name,
                        })
                        yield AgentEvent("error", {
                            "message": refusal_msg,
                            "restricted_field": restricted_field,
                            "role": self.allowed_schema.role_name,
                            "sub_id": sub_id,
                        })
                        return (best_sql or current_sql, None)

                if repairs_for_query < self.MAX_REPAIRS and self.counters.llm_calls < self.MAX_RUN_LLM_CALLS:
                    repairs_for_query += 1
                    self.counters.repairs += 1
                    if not is_sub_query:
                        self.state = "REPAIR"
                    retry_label = "once" if repairs_for_query == 1 else f"{repairs_for_query} times"
                    self.trace.start_span("repair", input={"failed_sql": current_sql, "error": error_msg, "attempt": repairs_for_query})
                    yield AgentEvent("step", {
                        "step": "REPAIR",
                        "message": f"Retried {retry_label}{tag}: fixing validation error ({error_msg})",
                        "sub_id": sub_id,
                    })

                    repaired_sql = self._repair_sql(
                        failed_sql=current_sql or "",
                        error_code="VALIDATION_REJECTION",
                        error_message=error_msg,
                        context=context,
                    )
                    current_sql = repaired_sql
                    self.trace.end_span("repair", output={"repaired_sql": current_sql, "attempt": repairs_for_query})
                    yield AgentEvent("sql", {"sql": current_sql, "repair_attempt": repairs_for_query, "sub_id": sub_id})
                    continue
                else:
                    if not is_sub_query:
                        self.state = "FAILED"
                    yield AgentEvent("error", {
                        "message": f"Query failed validation after {repairs_for_query} repairs{tag}: {error_msg}",
                        "best_sql": best_sql or current_sql,
                        "sub_id": sub_id,
                    })
                    return (best_sql or current_sql, None)

            # Validated query successfully
            current_sql = val_res.rewritten_sql
            best_sql = current_sql
            self.trace.end_span("validate", output={"ok": True, "sql": current_sql})
            yield AgentEvent("step", {"step": "VALIDATE", "message": f"SQL passed validation{tag}", "sub_id": sub_id})

            # 2. EXECUTE
            if not is_sub_query:
                self.state = "EXECUTE"
            self.trace.start_span("execute", input={"sql": current_sql, "sub_id": sub_id}, as_type="tool")
            yield AgentEvent("step", {"step": "EXECUTE", "message": f"Executing query in read-only transaction{tag}", "sub_id": sub_id})

            exec_res = execute_sql(current_sql or "")

            if isinstance(exec_res, ExecutionError):
                error_msg = f"[{exec_res.code}] {exec_res.message}"
                self.last_error_message = error_msg
                self.trace.end_span("execute", output={"code": exec_res.code, "message": exec_res.message}, error=error_msg)
                yield AgentEvent("step", {"step": "EXECUTE", "message": f"Execution error{tag}: {error_msg}", "sub_id": sub_id})

                if repairs_for_query < self.MAX_REPAIRS and self.counters.llm_calls < self.MAX_RUN_LLM_CALLS:
                    repairs_for_query += 1
                    self.counters.repairs += 1
                    if not is_sub_query:
                        self.state = "REPAIR"
                    retry_label = "once" if repairs_for_query == 1 else f"{repairs_for_query} times"
                    self.trace.start_span("repair", input={"failed_sql": current_sql, "error": error_msg, "attempt": repairs_for_query})
                    yield AgentEvent("step", {
                        "step": "REPAIR",
                        "message": f"Retried {retry_label}{tag}: fixed {exec_res.code} ({exec_res.message})",
                        "sub_id": sub_id,
                    })

                    repaired_sql = self._repair_sql(
                        failed_sql=current_sql or "",
                        error_code=exec_res.code,
                        error_message=exec_res.message,
                        context=context,
                    )
                    current_sql = repaired_sql
                    self.trace.end_span("repair", output={"repaired_sql": current_sql, "attempt": repairs_for_query})
                    yield AgentEvent("sql", {"sql": current_sql, "repair_attempt": repairs_for_query, "sub_id": sub_id})
                    continue
                else:
                    if not is_sub_query:
                        self.state = "FAILED"
                    yield AgentEvent("error", {
                        "message": f"Query execution failed after {repairs_for_query} repairs{tag}: {error_msg}",
                        "best_sql": best_sql or current_sql,
                        "sub_id": sub_id,
                    })
                    return (best_sql or current_sql, exec_res)

            # Execution succeeded
            self.trace.end_span("execute", output={
                "row_count": exec_res.row_count,
                "columns": exec_res.columns,
                "rows": exec_res.rows,
                "duration_ms": exec_res.duration_ms,
            })
            yield AgentEvent("step", {
                "step": "EXECUTE",
                "message": f"Execution succeeded{tag}: {exec_res.row_count} rows in {exec_res.duration_ms}ms",
                "sub_id": sub_id,
            })
            yield AgentEvent("rows", {
                "columns": exec_res.columns,
                "rows": exec_res.rows,
                "row_count": exec_res.row_count,
                "truncated": exec_res.truncated,
                "duration_ms": exec_res.duration_ms,
                "sub_id": sub_id,
            })

            return (current_sql, exec_res)

    def _run_multi_step(self, start_time: float) -> Generator[AgentEvent, None, None]:
        """Execute multi-query diagnostic planning, execution, and synthesis pipeline."""
        self.state = "PLAN"
        yield AgentEvent("step", {"step": "PLAN", "message": "Planning multi-query diagnostic breakdown"})

        # Retrieve context for planning if needed
        if self.retrieved_context is None:
            self.retrieved_context = retrieve(
                self.question,
                top_k_columns=self.retriever_top_k,
                user=self.user,
                allowed_tables=self.allowed_tables,
                allowed_columns=self.allowed_columns,
            )

        sub_questions: list[SubQuestion] = plan(
            question=self.question,
            context=self.retrieved_context,
            provider=self.provider,
            call_llm=self._call_llm if self.counters.llm_calls < self.MAX_RUN_LLM_CALLS else None,
        )

        # Enforce hard limit: max 5 sub-questions
        sub_questions = sub_questions[: self.MAX_SUB_QUESTIONS]

        yield AgentEvent("step", {
            "step": "PLAN",
            "message": f"Formulated {len(sub_questions)} investigative sub-questions for diagnostic breakdown",
            "sub_questions": [sq.to_dict() for sq in sub_questions],
        })

        sub_results: list[dict[str, Any]] = []

        for sub_q in sub_questions:
            # Enforce hard limit: max 12 LLM calls per run
            if self.counters.llm_calls >= self.MAX_RUN_LLM_CALLS:
                yield AgentEvent("step", {
                    "step": "LIMIT",
                    "message": f"Reached hard limit of {self.MAX_RUN_LLM_CALLS} LLM calls. Stopping and reporting partial findings.",
                })
                break

            # Emit step event per sub-question
            yield AgentEvent("step", {
                "step": "SUB_QUESTION",
                "sub_id": sub_q.id,
                "message": f"Investigating [{sub_q.id}]: {sub_q.text} (Purpose: {sub_q.purpose})",
            })

            # Retrieve context specific to sub-question
            sub_context = retrieve(sub_q.text, top_k_columns=self.retriever_top_k)

            # Run through same generate, validate, execute, repair pipeline
            sub_sql, sub_exec = yield from self._run_query_pipeline(
                query_text=sub_q.text,
                context=sub_context,
                is_sub_query=True,
                sub_id=sub_q.id,
            )

            result_entry = {
                "id": sub_q.id,
                "text": sub_q.text,
                "purpose": sub_q.purpose,
                "sql": sub_sql or "",
                "row_count": sub_exec.row_count if isinstance(sub_exec, ExecutionResult) else 0,
                "columns": sub_exec.columns if isinstance(sub_exec, ExecutionResult) else [],
                "rows": sub_exec.rows if isinstance(sub_exec, ExecutionResult) else [],
                "error": sub_exec.message if isinstance(sub_exec, ExecutionError) else None,
            }
            sub_results.append(result_entry)

            # Step event acknowledging completion of this sub-question
            yield AgentEvent("step", {
                "step": "SUB_QUESTION_COMPLETE",
                "sub_id": sub_q.id,
                "message": f"Completed [{sub_q.id}]: {result_entry['row_count']} rows returned",
                "sql": sub_sql,
            })

        # Synthesize collected findings
        self.state = "EXPLAIN"
        self.trace.start_span("explain", input={"question": self.question, "sub_results_count": len(sub_results)}, as_type="generation")
        yield AgentEvent("step", {"step": "SYNTHESIZE", "message": "Synthesizing cross-query diagnostic findings"})

        can_call_llm = self.counters.llm_calls < self.MAX_RUN_LLM_CALLS
        findings_summary = synthesize(
            question=self.question,
            sub_results=sub_results,
            provider=self.provider if can_call_llm else None,
            call_llm=self._call_llm if can_call_llm else None,
        )
        self.trace.end_span("explain", output={"explanation": findings_summary})

        yield AgentEvent("explanation", {
            "explanation": findings_summary,
            "sub_results_count": len(sub_results),
            "sub_questions": [sq.to_dict() for sq in sub_questions],
        })

        self.state = "DONE"
        self.counters.total_ms = round((time.perf_counter() - start_time) * 1000.0, 2)
        cost_usd = self._finalize_trace("DONE", route_decision="MULTI_STEP")
        yield AgentEvent("done", {
            "status": "DONE",
            "counters": self.counters.to_dict(),
            "sub_results_count": len(sub_results),
            "trace_id": self.trace_id,
            "cost_usd": cost_usd,
        })

    def run(self) -> Generator[AgentEvent, None, None]:
        """Execute state machine transitions yielding AgentEvents until DONE or FAILED."""
        start_time = time.perf_counter()

        # ======================================================================
        # 1. STATE: ROUTE
        # ======================================================================
        self.state = "ROUTE"
        self.trace.start_span("route", input={"question": self.question})
        yield AgentEvent("step", {"step": "ROUTE", "message": f"Evaluating question: {self.question}"})

        # Security check input prompt
        guard_check = guard_input(self.question)
        if not guard_check.is_safe:
            self.state = "FAILED"
            self.trace.end_span("route", error=guard_check.refusal_reason or "Input prompt rejected by security guard")
            yield AgentEvent("error", {
                "message": guard_check.refusal_reason or "Input prompt rejected by security guard",
                "code": "INPUT_GUARD_REJECTION",
            })
            self.counters.total_ms = round((time.perf_counter() - start_time) * 1000.0, 2)
            cost_usd = self._finalize_trace("FAILED", error_message=guard_check.refusal_reason)
            yield AgentEvent("done", {
                "status": "FAILED",
                "counters": self.counters.to_dict(),
                "trace_id": self.trace_id,
                "cost_usd": cost_usd,
            })
            return

        # WHY: Check role permission restrictions early to decline queries asking for forbidden fields
        forbidden_check = check_forbidden_request(self.question, self.user) if self.user is not None else None
        if forbidden_check is not None:
            restricted_field, refusal_msg = forbidden_check
            self.state = "DONE"
            self.trace.end_span("route", output={"refused": True, "field": restricted_field})
            yield AgentEvent("step", {
                "step": "REFUSED",
                "message": f"Role restriction: cannot access {restricted_field}",
                "restricted_field": restricted_field,
            })
            yield AgentEvent("explanation", {
                "explanation": refusal_msg,
                "summary": f"Access to {restricted_field} restricted for role {self.allowed_schema.role_name}",
                "restricted_field": restricted_field,
                "role": self.allowed_schema.role_name,
            })
            self.counters.total_ms = round((time.perf_counter() - start_time) * 1000.0, 2)
            cost_usd = self._finalize_trace("REFUSED", error_message=refusal_msg)
            yield AgentEvent("done", {
                "status": "DONE",
                "counters": self.counters.to_dict(),
                "restricted_field": restricted_field,
                "role": self.allowed_schema.role_name,
                "trace_id": self.trace_id,
                "cost_usd": cost_usd,
            })
            return

        # Classify question via router (rules + LLM confirmation)
        route_decision = classify(
            question=self.question,
            history=self.history,
            provider=self.provider,
            call_llm=self._call_llm,
        )
        self.trace.end_span("route", output={"kind": route_decision.kind, "reason": route_decision.reason})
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
            cost_usd = self._finalize_trace("DONE", route_decision="OUT_OF_SCOPE")
            yield AgentEvent("done", {
                "status": "DONE",
                "counters": self.counters.to_dict(),
                "trace_id": self.trace_id,
                "cost_usd": cost_usd,
            })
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
                "trace_id": self.trace_id,
            }
            save_paused_run(
                run_id=self.run_id,
                question=self.question,
                clarification=clarification,
                state_data=state_data,
                ttl_seconds=600,
            )

            self.state = "PAUSED"
            cost_usd = self._finalize_trace("PAUSED", route_decision="AMBIGUOUS")
            yield AgentEvent("step", {
                "step": "CLARIFY",
                "message": f"Run paused awaiting user selection: {clarification.prompt_text} (run_id={self.run_id})",
            })
            return

        # ======================================================================
        # 2b. MULTI_STEP / WHY-ANALYSIS
        # ======================================================================
        if route_decision.kind == "MULTI_STEP":
            yield from self._run_multi_step(start_time=start_time)
            return

        yield from self._run_downstream(start_time=start_time)

    def _run_downstream(self, start_time: Optional[float] = None) -> Generator[AgentEvent, None, None]:
        """Execute states 3-9 for single query: RETRIEVE -> GENERATE -> VALIDATE -> EXECUTE -> REPAIR -> EXPLAIN -> DONE."""
        if start_time is None:
            start_time = time.perf_counter()

        # ======================================================================
        # 3. STATE: RETRIEVE
        # ======================================================================
        self.state = "RETRIEVE"
        self.trace.start_span("retrieve", input={"question": self.question})
        yield AgentEvent("step", {"step": "RETRIEVE", "message": "Retrieving semantic schema and metric context"})

        if self.retrieved_context is None:
            self.retrieved_context = retrieve(
                self.question,
                top_k_columns=self.retriever_top_k,
                user=self.user,
                allowed_tables=self.allowed_tables,
                allowed_columns=self.allowed_columns,
            )
        self.trace.end_span("retrieve", output={"tables": self.retrieved_context.tables, "columns": self.retrieved_context.columns})
        tables_list = ", ".join(self.retrieved_context.tables)
        yield AgentEvent("step", {"step": "RETRIEVE", "message": f"Retrieved tables: {tables_list}"})

        # Run generate, validate, execute, repair pipeline
        final_sql, exec_res = yield from self._run_query_pipeline(
            query_text=self.question,
            context=self.retrieved_context,
            is_sub_query=False,
        )

        self.current_sql = final_sql
        self.best_sql = final_sql
        self.execution_result = exec_res if isinstance(exec_res, ExecutionResult) else None

        if isinstance(exec_res, ExecutionResult):
            # Emit chart event if suitable
            if len(exec_res.columns) >= 2 and exec_res.row_count > 0:
                chart_payload = self._infer_chart(exec_res)
                if chart_payload:
                    yield AgentEvent("chart", chart_payload)

            # --- 8. STATE: EXPLAIN ---
            self.state = "EXPLAIN"
            self.trace.start_span("explain", input={"question": self.question, "sql": self.current_sql or ""}, as_type="generation")
            yield AgentEvent("step", {"step": "EXPLAIN", "message": "Generating business explanation of data"})

            explanation_text = self._explain_results(
                question=self.question,
                sql=self.current_sql or "",
                exec_res=exec_res,
            )
            self.trace.end_span("explain", output={"explanation": explanation_text})
            yield AgentEvent("explanation", {"explanation": explanation_text})

            self.state = "DONE"
        else:
            self.state = "FAILED"

        # ======================================================================
        # 9. STATE: DONE / FAILED
        # ======================================================================
        self.counters.total_ms = round((time.perf_counter() - start_time) * 1000.0, 2)
        cost_usd = self._finalize_trace(self.state)
        yield AgentEvent("done", {
            "status": self.state,
            "counters": self.counters.to_dict(),
            "best_sql": self.best_sql or self.current_sql,
            "trace_id": self.trace_id,
            "cost_usd": cost_usd,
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
        trace_id=state_data.get("trace_id"),
    )
    run.has_clarified = state_data.get("has_clarified", True)
    run.state = "PAUSED"
    if "counters" in state_data:
        run.counters.tokens = state_data["counters"].get("tokens", 0)
        run.counters.llm_calls = state_data["counters"].get("llm_calls", 0)
        run.counters.repairs = state_data["counters"].get("repairs", 0)
        run.counters.total_ms = state_data["counters"].get("total_ms", 0.0)

    yield from run.resume(chosen_option, conn_url=conn_url)
