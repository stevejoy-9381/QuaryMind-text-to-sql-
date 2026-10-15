"""SQL generator agent module for transforming analytics questions into PostgreSQL queries.

Enforces strict JSON schema validation, dialect constraints (SELECT/WITH only),
few-shot prompt construction, and context injection from semantic retrieval.
"""

from dataclasses import dataclass, field
import json
import os
from pathlib import Path
from typing import Any, Optional

from app.agent.llm import LLMProvider, GroqProvider
from app.agent.prompts import SQL_GENERATOR
from app.agent.retriever import RetrievedContext


class GenerationFormatError(ValueError):
    """Raised when the LLM response fails strict JSON parsing or misses required schema keys."""
    pass


@dataclass
class GeneratedSQL:
    """Validated structured result from the SQL generator.
    
    Attributes:
        sql: Generated read-only PostgreSQL query.
        reasoning: Textual rationale explaining query logic and join choices.
        assumptions: List of analytical or timeframe assumptions made during generation.
    """
    sql: str
    reasoning: str
    assumptions: list[str] = field(default_factory=list)

    def __getitem__(self, item: str) -> Any:
        return getattr(self, item)


def get_seed_examples_path() -> Path:
    """Resolve absolute filesystem path to evals/seed_examples.json."""
    # Traverse from backend/app/agent/generator.py -> backend -> root -> evals
    base_dir = Path(__file__).resolve().parent.parent.parent.parent
    return base_dir / "evals" / "seed_examples.json"


def load_seed_examples(file_path: Optional[Path] = None) -> list[dict[str, Any]]:
    """Load the 6 few-shot reference question and SQL pairs from disk."""
    path = file_path or get_seed_examples_path()
    if not path.exists():
        raise FileNotFoundError(f"Few-shot seed examples not found at: {path}")

    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)

    if not isinstance(data, list) or len(data) < 6:
        raise ValueError(f"Expected at least 6 seed examples in {path}, got {len(data) if isinstance(data, list) else 0}")

    return data[:6]


def format_few_shot_examples(examples: list[dict[str, Any]]) -> str:
    """Format reference question-SQL pairs into structured few-shot prompt text."""
    blocks: list[str] = []
    for i, ex in enumerate(examples, 1):
        example_json = json.dumps({
            "sql": ex["sql"],
            "reasoning": ex.get("reasoning", "Standard analytical query"),
            "assumptions": ex.get("assumptions", []),
        }, indent=2)

        blocks.append(f"Example {i}:\nUser Question: {ex['question']}\nJSON Output:\n{example_json}")

    return "\n\n".join(blocks)


def parse_generated_json(raw_text: str) -> GeneratedSQL:
    """Strictly parse raw text into GeneratedSQL, raising GenerationFormatError on violation.
    
    Rules enforced:
    - Must be valid JSON object (surrounding code fences are stripped if present).
    - Keys "sql", "reasoning", "assumptions" must be present.
    - SQL must be a non-empty string starting with SELECT or WITH.
    - No modification operations allowed (DROP, DELETE, UPDATE, INSERT, ALTER, TRUNCATE).
    """
    cleaned = raw_text.strip()
    if cleaned.startswith("```json"):
        cleaned = cleaned[7:].strip()
    elif cleaned.startswith("```"):
        cleaned = cleaned[3:].strip()
    if cleaned.endswith("```"):
        cleaned = cleaned[:-3].strip()

    try:
        data = json.loads(cleaned)
    except Exception as exc:
        raise GenerationFormatError(
            f"Invalid JSON returned by LLM: {str(exc)}\nRaw payload: {raw_text[:200]}"
        ) from exc

    if not isinstance(data, dict):
        raise GenerationFormatError(f"Expected JSON object, got {type(data).__name__}")

    for req_key in ("sql", "reasoning", "assumptions"):
        if req_key not in data:
            raise GenerationFormatError(f"Missing required key '{req_key}' in JSON output")

    sql = str(data["sql"]).strip()
    reasoning = str(data["reasoning"]).strip()
    assumptions = data["assumptions"]

    if not sql:
        raise GenerationFormatError("Generated SQL cannot be empty")

    # Enforce SELECT or WITH only
    sql_upper = sql.upper().lstrip()
    if not (sql_upper.startswith("SELECT") or sql_upper.startswith("WITH")):
        raise GenerationFormatError("Generated query must start with SELECT or WITH statement")

    # Enforce read-only constraint
    forbidden_tokens = ["DROP ", "DELETE ", "UPDATE ", "INSERT ", "ALTER ", "TRUNCATE ", "EXEC "]
    for token in forbidden_tokens:
        if token in sql_upper:
            raise GenerationFormatError(f"Disallowed mutating token detected: {token.strip()}")

    if not isinstance(assumptions, list):
        raise GenerationFormatError("Field 'assumptions' must be a JSON array of strings")

    return GeneratedSQL(
        sql=sql,
        reasoning=reasoning,
        assumptions=[str(a) for a in assumptions],
    )


def generate_sql(
    question: str,
    context: Any,
    history: Optional[list[dict[str, str]]] = None,
    provider: Optional[LLMProvider] = None,
    seed_examples_path: Optional[Path] = None,
) -> GeneratedSQL:
    """Generate a single PostgreSQL SELECT query for a question given semantic context.
    
    Args:
        question: User analytics question.
        context: RetrievedContext object or string description of tables, columns, metrics.
        history: Optional conversational history messages.
        provider: LLMProvider instance (defaults to GroqProvider).
        seed_examples_path: Optional override path for few-shot examples JSON.

    Returns:
        GeneratedSQL containing sql, reasoning, and assumptions.

    Raises:
        GenerationFormatError: If the model output fails strict JSON structure requirements.
    """
    if provider is None:
        provider = GroqProvider()

    # Format context string
    if isinstance(context, RetrievedContext):
        context_str = context.format_for_prompt()
    else:
        context_str = str(context)

    # Load 6 few-shot examples
    examples = load_seed_examples(seed_examples_path)
    few_shot_str = format_few_shot_examples(examples)

    # Format conversational history if present
    query_payload = question
    if history:
        history_lines = ["Conversation History:"]
        for turn in history:
            role = turn.get("role", "user").capitalize()
            content = turn.get("content", "")
            history_lines.append(f"{role}: {content}")
        history_lines.append(f"\nCurrent Question: {question}")
        query_payload = "\n".join(history_lines)

    # Construct prompt from SQL_GENERATOR template
    prompt_text = SQL_GENERATOR.format(
        user_query=query_payload,
        context=context_str,
        few_shot_examples=few_shot_str,
    )

    system_instruction = (
        "You are an expert PostgreSQL data engineer for Charminar Mart retail chain. "
        "Output ONLY a valid JSON object matching the required schema."
    )

    result = provider.complete(
        system=system_instruction,
        user=prompt_text,
        temperature=0.0,
        max_tokens=1024,
    )

    return parse_generated_json(result.text)
