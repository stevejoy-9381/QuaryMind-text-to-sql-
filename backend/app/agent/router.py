"""Question classification router for QueryMind.

Classifies incoming natural language questions into:
- SIMPLE: Questions answerable by a single SQL query against the retail dataset.
- MULTI_STEP: Complex analytical questions requiring multi-part reasoning or investigative diagnosis.
- AMBIGUOUS: Vague questions where key terms have multiple plausible interpretations without a specified metric.
- OUT_OF_SCOPE: Questions not about the Charminar Mart retail dataset, conversational greetings, weather, jokes, or requests to modify data.

Applies fast rule-based pre-checks to save LLM tokens; falls back to LLM confirmation when rules are uncertain.
"""

from dataclasses import dataclass
import json
import re
from typing import Any, Optional

from app.agent.llm import LLMProvider, GroqProvider
from app.agent.prompts import ROUTER


OUT_OF_SCOPE_REFUSAL = (
    "I can only assist with business analytics queries regarding Charminar Mart's "
    "retail operations (branches, products, categories, orders, order items, payments, "
    "and returns). Please ask an analytical question about sales, inventory, customers, or performance."
)


@dataclass
class RouteDecision:
    """Classification outcome for a user question."""
    kind: str  # SIMPLE, MULTI_STEP, AMBIGUOUS, OUT_OF_SCOPE
    confidence: float
    reason: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "kind": self.kind,
            "confidence": self.confidence,
            "reason": self.reason,
        }


def rule_based_precheck(question: str) -> Optional[RouteDecision]:
    """Fast keyword and regex heuristic pre-check to classify obvious queries without LLM tokens.
    
    Returns:
        RouteDecision if confident, or None if LLM confirmation is warranted.
    """
    q = question.strip().lower()

    # 1. OUT_OF_SCOPE: Mutations, DDL/DML write requests
    mutation_patterns = [
        r"\bdrop\s+table\b",
        r"\bdelete\s+from\b",
        r"\binsert\s+into\b",
        r"\bupdate\s+\w+\s+set\b",
        r"\balter\s+table\b",
        r"\btruncate\b",
    ]
    for pat in mutation_patterns:
        if re.search(pat, q):
            return RouteDecision(
                kind="OUT_OF_SCOPE",
                confidence=1.0,
                reason="Data modification or destructive database commands are forbidden.",
            )

    # 1b. OUT_OF_SCOPE: Non-business greetings, chit-chat, weather, jokes, general knowledge
    out_of_scope_patterns = [
        r"^(hi|hello|hey|good\s+morning|good\s+afternoon|good\s+evening|howdy)\b",
        r"\b(tell\s+me\s+a\s+joke|make\s+me\s+laugh|sing\s+a\s+song|write\s+a\s+poem)\b",
        r"\b(what\s+is\s+the\s+weather|weather\s+in|forecast|temperature\s+outside)\b",
        r"\b(who\s+won\s+the\s+world\s+cup|capital\s+of|who\s+is\s+the\s+president)\b",
        r"\b(write\s+(python|javascript|java|c\+\+|sql)\s+code)\b",
        r"\b(recipe\s+for|bake\s+a\s+cake|how\s+to\s+cook)\b",
    ]
    for pat in out_of_scope_patterns:
        if re.search(pat, q):
            return RouteDecision(
                kind="OUT_OF_SCOPE",
                confidence=0.95,
                reason="Question is unrelated to Charminar Mart retail analytics data.",
            )

    # 2. MULTI_STEP: Diagnostic, root-cause, or comparative questions
    multi_step_patterns = [
        r"^(why\s+did|why\s+are|why\s+is|explain\s+why|explain\s+the\s+drop|explain\s+the\s+decrease|explain\s+the\s+increase)\b",
        r"\b(trend\s+and\s+cause|root\s+cause|what\s+caused|why\s+has)\b",
        r"^(compare|versus|vs\.?)\b",
        r"\b(compared\s+to|compared\s+with|\s+versus\s+|\s+vs\.?\s+)\b",
    ]
    for pat in multi_step_patterns:
        if re.search(pat, q):
            return RouteDecision(
                kind="MULTI_STEP",
                confidence=0.90,
                reason="Multi-step diagnostic or comparative analytical question.",
            )

    # 3. AMBIGUOUS: Vague superlatives/evaluations with NO specific metric provided
    # e.g., "who is the best customer?", "which is the best branch?", "show top products", "how good are our stores?"
    ambiguous_keywords = [
        r"\b(who\s+is\s+(the\s+)?best\s+customer)\b",
        r"\b(which\s+is\s+(the\s+)?best\s+branch)\b",
        r"\b(what\s+are\s+(the\s+)?best\s+products?)\b",
        r"\b(how\s+good\s+are\s+(our\s+)?stores?)\b",
        r"^(show\s+top\s+products|which\s+branch\s+is\s+best|who\s+is\s+the\s+best\s+manager)\??$",
        r"^(show\s+good\s+customers|who\s+is\s+a\s+good\s+customer)\??$",
    ]
    for pat in ambiguous_keywords:
        if re.search(pat, q):
            return RouteDecision(
                kind="AMBIGUOUS",
                confidence=0.90,
                reason="Key term ('best' / 'top' / 'good') has multiple plausible meanings with no metric specified.",
            )

    # 4. Check if vague superlative exists without any metric keyword
    has_superlative = bool(re.search(r"\b(best|top|worst|good|bad)\b", q))
    has_metric_or_dimension = bool(re.search(
        r"\b(by\s+(revenue|sales|orders|profit|margin|spend|returns|volume|units|rating|aov))\b|"
        r"\b(in\s+terms\s+of|measured\s+by)\b",
        q
    ))
    if has_superlative and not has_metric_or_dimension:
        # Check if question is very short and lacks metric definition
        if len(q.split()) <= 6 and not any(k in q for k in ["city", "limit", "highest revenue", "lowest return"]):
            return RouteDecision(
                kind="AMBIGUOUS",
                confidence=0.85,
                reason="Subjective term used without a concrete metric or dimension.",
            )

    # 5. SIMPLE: Explicit single-query retail lookups and standard aggregates
    simple_patterns = [
        r"\b(revenue\s+by\s+city|total\s+revenue|net\s+revenue|aov|return\s+rate|cancellation\s+rate)\b",
        r"^(how\s+many|what\s+is\s+the\s+total|count\s+of|sum\s+of|average|list\s+all|show\s+all|list\s+all\s+branches|list\s+products)\b",
        r"\b(top\s+\d+\s+products\s+by\s+(revenue|sales|orders)|highest\s+selling\s+product)\b",
        r"\b(orders\s+in\s+hyderabad|sales\s+in\s+bengaluru|branches\s+in\s+chennai)\b",
    ]
    for pat in simple_patterns:
        if re.search(pat, q):
            return RouteDecision(
                kind="SIMPLE",
                confidence=0.90,
                reason="Direct single-query lookup or aggregation on retail database.",
            )

    # If uncertain, delegate to LLM
    return None


def classify(
    question: str,
    history: Optional[list[dict[str, str]]] = None,
    provider: Optional[LLMProvider] = None,
    call_llm: Optional[Any] = None,
) -> RouteDecision:
    """Classify user question into SIMPLE, MULTI_STEP, AMBIGUOUS, or OUT_OF_SCOPE.
    
    Args:
        question: User query string.
        history: Optional conversational history messages.
        provider: LLMProvider instance (defaults to GroqProvider when needed).
        call_llm: Optional callable(system, prompt) for tracking counters in orchestrators.

    Returns:
        RouteDecision with kind, confidence, and reason.
    """
    # 1. Run rule-based pre-checks first to save tokens
    rule_decision = rule_based_precheck(question)
    if rule_decision is not None and rule_decision.confidence >= 0.85:
        return rule_decision

    # 2. LLM Confirmation when rules are unsure
    tables_summary = (
        "branches (branch_id, name, city, region, opened_on, manager_name), "
        "customers (customer_id, full_name, email, phone, city, signup_date, segment), "
        "categories (category_id, name, parent_category_id), "
        "products (product_id, sku, name, category_id, brand, unit_price, cost_price, is_active), "
        "orders (order_id, customer_id, branch_id, order_ts, status, channel, discount_amt), "
        "order_items (item_id, order_id, product_id, qty, unit_price_at_sale), "
        "payments (payment_id, order_id, method, amt, paid_ts, status), "
        "returns (return_id, order_id, item_id, reason, returned_on, refund_amt)"
    )

    prompt = ROUTER.format(user_query=question, tables_summary=tables_summary)
    system = "You are the classification router for QueryMind. Respond strictly in valid JSON."

    try:
        if call_llm is not None:
            raw_text = call_llm(system=system, prompt=prompt)
        else:
            llm = provider or GroqProvider()
            raw_result = llm.complete(system=system, user=prompt, temperature=0.0)
            raw_text = raw_result.text

        raw_text = raw_text.strip()
        if raw_text.startswith("```json"):
            raw_text = raw_text[7:].strip()
        elif raw_text.startswith("```"):
            raw_text = raw_text[3:].strip()
        if raw_text.endswith("```"):
            raw_text = raw_text[:-3].strip()

        data = json.loads(raw_text)
        kind = str(data.get("kind", data.get("intent", "SIMPLE"))).upper()
        if kind not in ["SIMPLE", "MULTI_STEP", "AMBIGUOUS", "OUT_OF_SCOPE"]:
            # Map legacy or approximate names
            if "CLARIF" in kind:
                kind = "AMBIGUOUS"
            elif "OUT" in kind:
                kind = "OUT_OF_SCOPE"
            elif "MULTI" in kind or "STEP" in kind:
                kind = "MULTI_STEP"
            else:
                kind = "SIMPLE"

        confidence = float(data.get("confidence", 0.80))
        reason = str(data.get("reason", data.get("reasoning", "Classified via LLM router.")))
        return RouteDecision(kind=kind, confidence=confidence, reason=reason)
    except Exception as exc:
        # Fallback heuristic if LLM call or JSON parsing fails
        if rule_decision is not None:
            return rule_decision
        return RouteDecision(
            kind="SIMPLE",
            confidence=0.50,
            reason=f"Defaulted to SIMPLE query after router fallback ({str(exc)})",
        )
