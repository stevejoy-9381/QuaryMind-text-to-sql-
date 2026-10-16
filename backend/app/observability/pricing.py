"""Pricing table and token cost estimation for LLM completion requests.

Values copied and verified from official provider pricing documentation:
- Groq official pricing: https://groq.com/pricing/
  - Llama 3.3 70B Versatile: $0.59 / 1M prompt tokens, $0.79 / 1M completion tokens
  - Llama 3.1 70B Versatile: $0.59 / 1M prompt tokens, $0.79 / 1M completion tokens
  - Llama 3.1 8B Instant: $0.05 / 1M prompt tokens, $0.08 / 1M completion tokens
  - Llama 3 70B (8192): $0.59 / 1M prompt tokens, $0.79 / 1M completion tokens
  - Llama 3 8B (8192): $0.05 / 1M prompt tokens, $0.08 / 1M completion tokens
  - Mixtral 8x7B (32768): $0.24 / 1M prompt tokens, $0.24 / 1M completion tokens
  - Gemma 2 9B: $0.20 / 1M prompt tokens, $0.20 / 1M completion tokens
- OpenAI official API pricing: https://openai.com/api/pricing/
  - GPT-4o: $2.50 / 1M input tokens, $10.00 / 1M output tokens
  - GPT-4o-mini: $0.15 / 1M input tokens, $0.60 / 1M output tokens
"""

from typing import Any, Optional


# Price per 1,000,000 tokens (USD)
# Editable lookup table mapping normalized model identifier to (input_per_m, output_per_m)
PRICE_TABLE: dict[str, dict[str, float]] = {
    # Groq Llama 3.3 70B (Default for QueryMind) - source: https://groq.com/pricing/
    "llama-3.3-70b-versatile": {
        "input_per_million": 0.59,
        "output_per_million": 0.79,
    },
    # Groq Llama 3.1 70B - source: https://groq.com/pricing/
    "llama-3.1-70b-versatile": {
        "input_per_million": 0.59,
        "output_per_million": 0.79,
    },
    # Groq Llama 3.1 8B Instant - source: https://groq.com/pricing/
    "llama-3.1-8b-instant": {
        "input_per_million": 0.05,
        "output_per_million": 0.08,
    },
    # Groq legacy aliases
    "llama3-70b-8192": {
        "input_per_million": 0.59,
        "output_per_million": 0.79,
    },
    "llama3-8b-8192": {
        "input_per_million": 0.05,
        "output_per_million": 0.08,
    },
    # Groq Mixtral - source: https://groq.com/pricing/
    "mixtral-8x7b-32768": {
        "input_per_million": 0.24,
        "output_per_million": 0.24,
    },
    # Groq Gemma 2 9B - source: https://groq.com/pricing/
    "gemma2-9b-it": {
        "input_per_million": 0.20,
        "output_per_million": 0.20,
    },
    # OpenAI GPT-4o - source: https://openai.com/api/pricing/
    "gpt-4o": {
        "input_per_million": 2.50,
        "output_per_million": 10.00,
    },
    # OpenAI GPT-4o-mini - source: https://openai.com/api/pricing/
    "gpt-4o-mini": {
        "input_per_million": 0.15,
        "output_per_million": 0.60,
    },
}

# Default rates if model is unknown or blank (uses Llama 3.3 70B Versatile)
DEFAULT_RATES = {
    "input_per_million": 0.59,
    "output_per_million": 0.79,
}


def get_model_rates(model: Optional[str]) -> dict[str, float]:
    """Retrieve input and output per-million rates for a model identifier.
    
    Args:
        model: Model name string (e.g. 'llama-3.3-70b-versatile').
        
    Returns:
        Dictionary with 'input_per_million' and 'output_per_million' floats.
    """
    if not model:
        return DEFAULT_RATES
    clean_key = model.lower().strip()
    return PRICE_TABLE.get(clean_key, DEFAULT_RATES)


def calculate_run_cost(
    model: Optional[str],
    input_tokens: int,
    output_tokens: int,
) -> float:
    """Compute estimated USD cost for an execution run based on token consumption.
    
    Args:
        model: Model name string.
        input_tokens: Prompt/input token count.
        output_tokens: Completion/output token count.
        
    Returns:
        Estimated USD cost rounded to 6 decimal places.
    """
    rates = get_model_rates(model)
    in_cost = (max(0, input_tokens) / 1_000_000.0) * rates["input_per_million"]
    out_cost = (max(0, output_tokens) / 1_000_000.0) * rates["output_per_million"]
    return round(in_cost + out_cost, 6)
