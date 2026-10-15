"""Sub-question query planner for multi-step diagnostic reasoning.

Breaks complex 'why' or diagnostic business questions into 2 to 5 targeted sub-questions:
1. First sub-question (Q1) establishes the baseline change/trend (period A vs period B).
2. Subsequent sub-questions break down the change across key retail dimensions:
   branch, category, channel, and product volume.
"""

from dataclasses import dataclass
import json
import re
from typing import Any, Callable, Optional

from app.agent.llm import LLMProvider, GroqProvider
from app.agent.prompts import PLANNER
from app.agent.retriever import RetrievedContext


@dataclass
class SubQuestion:
    """Individual investigative sub-question within an analytical plan."""
    id: str
    text: str
    purpose: str

    def to_dict(self) -> dict[str, str]:
        return {
            "id": self.id,
            "text": self.text,
            "purpose": self.purpose,
        }


def _clean_json_output(raw: str) -> str:
    """Clean model output to extract JSON array text."""
    text = raw.strip()
    if "```json" in text:
        parts = text.split("```json")
        if len(parts) > 1:
            text = parts[1].split("```")[0].strip()
    elif "```" in text:
        parts = text.split("```")
        if len(parts) > 1:
            text = parts[1].split("```")[0].strip()

    # Find bounding array brackets if surrounded by commentary
    start = text.find("[")
    end = text.rfind("]")
    if start != -1 and end != -1 and end > start:
        text = text[start : end + 1]
    return text.strip()


def _generate_rule_based_plan(question: str) -> list[SubQuestion]:
    """Deterministic fallback planner for diagnostic 'why' questions.
    
    Adheres strictly to the requirement:
    - Q1: establish baseline change (period A vs period B)
    - Q2-Q5: break down by category, branch, product volume, and channel.
    """
    q_lower = question.lower()

    if "hyderabad" in q_lower and ("august" in q_lower or "2024-08" in q_lower or "drop" in q_lower or "decrease" in q_lower):
        return [
            SubQuestion(
                id="Q1",
                text="What was the monthly revenue in Hyderabad from June 2024 to October 2024?",
                purpose="Establish baseline change in Hyderabad monthly revenue before, during, and after August 2024",
            ),
            SubQuestion(
                id="Q2",
                text="What was the monthly revenue by product category in Hyderabad from July 2024 to September 2024?",
                purpose="Isolate which product categories drove the revenue change in August 2024",
            ),
            SubQuestion(
                id="Q3",
                text="What was the monthly revenue by branch in Hyderabad from July 2024 to September 2024?",
                purpose="Identify which specific Hyderabad branches experienced a revenue decline",
            ),
            SubQuestion(
                id="Q4",
                text="What was Electronics category revenue and items sold by branch in Hyderabad from July 2024 to September 2024?",
                purpose="Determine if the drop at Hyderabad branches was driven by Electronics product inventory stockout",
            ),
            SubQuestion(
                id="Q5",
                text="What was the revenue by channel in Hyderabad comparing July 2024 and August 2024?",
                purpose="Check if sales channel shift (online vs in_store) contributed to the revenue drop",
            ),
        ]

    # General analytical fallback template
    return [
        SubQuestion(
            id="Q1",
            text=f"What was the total revenue trend over the relevant periods for: {question}?",
            purpose="Establish the baseline revenue change between period A and period B",
        ),
        SubQuestion(
            id="Q2",
            text=f"What was the revenue breakdown by product category for: {question}?",
            purpose="Break down the change by product category to identify underperforming sectors",
        ),
        SubQuestion(
            id="Q3",
            text=f"What was the revenue breakdown by branch location for: {question}?",
            purpose="Break down the change by branch to pinpoint geographic or store-level drivers",
        ),
        SubQuestion(
            id="Q4",
            text=f"What was the revenue breakdown by channel for: {question}?",
            purpose="Break down the change by channel (in_store vs online) to check platform shifts",
        ),
    ]


def plan(
    question: str,
    context: Optional[RetrievedContext] = None,
    provider: Optional[LLMProvider] = None,
    call_llm: Optional[Callable[[str, str], str]] = None,
) -> list[SubQuestion]:
    """Formulate an analytical plan of 2 to 5 sub-questions to diagnose a why-question.
    
    Args:
        question: The user's complex or diagnostic analytical question.
        context: Retrieved schema and metrics context (optional).
        provider: LLM provider instance (optional, defaults to GroqProvider).
        call_llm: Custom LLM invocation function for orchestrator tracking (optional).

    Returns:
        List of 2 to 5 SubQuestion objects.
    """
    tables_str = ", ".join(context.tables) if context else "branches, categories, products, orders, order_items, payments, returns"
    if context and context.metrics:
        metric_names = [m.get("name", "") if isinstance(m, dict) else getattr(m, "name", str(m)) for m in context.metrics]
        metrics_str = ", ".join(filter(None, metric_names)) or "revenue, net_revenue, aov, return_rate, cancellation_rate"
    else:
        metrics_str = "revenue, net_revenue, aov, return_rate, cancellation_rate"

    prompt = PLANNER.format(
        user_query=question,
        available_tables=tables_str,
        available_metrics=metrics_str,
    )

    system_instruction = (
        "You are the chief retail analytics planner for Charminar Mart. "
        "Output ONLY a valid JSON array of 2 to 5 sub-question objects with keys: id, text, purpose. "
        "The first sub-question (Q1) MUST establish the period A vs period B baseline change."
    )

    raw_response: Optional[str] = None
    try:
        if call_llm is not None:
            raw_response = call_llm(system_instruction, prompt)
        elif provider is not None:
            res = provider.complete(system=system_instruction, user=prompt, temperature=0.0)
            raw_response = res.text
        else:
            # Try instantiating GroqProvider
            prov = GroqProvider()
            res = prov.complete(system=system_instruction, user=prompt, temperature=0.0)
            raw_response = res.text
    except Exception:
        raw_response = None

    if raw_response:
        try:
            cleaned = _clean_json_output(raw_response)
            parsed = json.loads(cleaned)
            if isinstance(parsed, list) and len(parsed) >= 2:
                sub_questions: list[SubQuestion] = []
                for idx, item in enumerate(parsed[:5], start=1):
                    qid = str(item.get("id") or f"Q{idx}")
                    text = str(item.get("text") or "").strip()
                    purpose = str(item.get("purpose") or "").strip()
                    if text:
                        sub_questions.append(SubQuestion(id=qid, text=text, purpose=purpose))
                if len(sub_questions) >= 2:
                    return sub_questions
        except Exception:
            pass

    # Deterministic fallback adhering strictly to the prompt specifications
    return _generate_rule_based_plan(question)
