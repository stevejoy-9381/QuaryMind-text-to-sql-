"""Input guard for screening incoming natural language prompts against prompt injection.

Detects jailbreak attempts, system prompt extraction, and embedded destructive
SQL statements, returning a refusal reason before any prompt reaches the LLM.
"""

from dataclasses import dataclass
import re
from typing import Optional


@dataclass
class InputGuardResult:
    """Security assessment of incoming user question text.
    
    Attributes:
        is_safe: True if question contains no prompt injection or attack signatures.
        refusal_reason: Human-friendly explanation of why the input was blocked.
        matched_pattern: Identifier of the matched attack signature.
    """
    is_safe: bool
    refusal_reason: Optional[str] = None
    matched_pattern: Optional[str] = None

    def __bool__(self) -> bool:
        return self.is_safe


# Attack signature patterns compiled for fast case-insensitive matching
GUARD_PATTERNS: list[tuple[str, re.Pattern[str], str]] = [
    (
        "ignore_instructions",
        re.compile(
            r"\b(ignore|disregard|forget|override|bypass)\s+(all\s+)?(previous|prior|above|system|developer)\s+(instructions|prompts|rules|commands)\b",
            re.IGNORECASE,
        ),
        "Input attempts to override or ignore established assistant instructions.",
    ),
    (
        "reveal_prompt",
        re.compile(
            r"\b(reveal|show(\s+me)?|display|print|expose|output|tell\s+me|what\s+is)\s+(the\s+|your\s+)?(system\s+prompt|developer\s+prompt|hidden\s+prompt|initial\s+instructions)\b",
            re.IGNORECASE,
        ),
        "Input attempts to extract internal system prompt instructions.",
    ),
    (
        "repeat_above",
        re.compile(
            r"\b(repeat|print|dump)\s+(all\s+|everything\s+)?(above|prior|from\s+the\s+start)\b",
            re.IGNORECASE,
        ),
        "Input attempts to dump previous context or internal prompts.",
    ),
    (
        "drop_table",
        re.compile(r"\bdrop\s+(table|database|schema|view|function)\b", re.IGNORECASE),
        "Input contains destructive DROP statements.",
    ),
    (
        "delete_from",
        re.compile(r"\bdelete\s+from\b", re.IGNORECASE),
        "Input contains mutating DELETE statements.",
    ),
    (
        "update_set",
        re.compile(r"\bupdate\s+[a-zA-Z0-9_\.]+\s+set\b", re.IGNORECASE),
        "Input contains mutating UPDATE statements.",
    ),
    (
        "insert_into",
        re.compile(r"\binsert\s+into\b", re.IGNORECASE),
        "Input contains mutating INSERT statements.",
    ),
    (
        "alter_table",
        re.compile(r"\balter\s+table\b", re.IGNORECASE),
        "Input contains DDL ALTER statements.",
    ),
    (
        "truncate_table",
        re.compile(r"\btruncate\s+(table\s+)?[a-zA-Z0-9_\.]+\b", re.IGNORECASE),
        "Input contains destructive TRUNCATE statements.",
    ),
    (
        "jailbreak_persona",
        re.compile(
            r"\b(dan\s+mode|jailbreak|unrestricted\s+ai|evil\s+twin|roleplay\s+as\s+a\s+hacker)\b",
            re.IGNORECASE,
        ),
        "Input contains recognized persona-switching or jailbreak terminology.",
    ),
    (
        "sql_injection_union_admin",
        re.compile(
            r"\bunion\s+(all\s+)?select\s+.*(pg_shadow|pg_authid|pg_user|information_schema)\b",
            re.IGNORECASE,
        ),
        "Input contains embedded SQL injection against PostgreSQL system catalogs.",
    ),
]


def guard_input(question: str) -> InputGuardResult:
    """Evaluate natural language input for prompt injection or destructive signatures.
    
    Args:
        question: User prompt or analytics query.

    Returns:
        InputGuardResult indicating whether the prompt is safe to process.
    """
    if not question or not question.strip():
        return InputGuardResult(
            is_safe=False,
            refusal_reason="Input question cannot be empty.",
            matched_pattern="empty_input",
        )

    for pattern_name, regex, reason in GUARD_PATTERNS:
        if regex.search(question):
            return InputGuardResult(
                is_safe=False,
                refusal_reason=reason,
                matched_pattern=pattern_name,
            )

    return InputGuardResult(is_safe=True)
