"""Unified LLM interface for model swapping, retry backoff, caching, and observability.

This module provides an abstract LLMProvider, an in-memory SHA-256 cache for deterministic
evaluation runs, a GroqProvider implementation with exponential backoff on rate limits,
and a FakeProvider for offline testing without external network calls.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass
import hashlib
import os
import time
from typing import Any, Optional

from groq import Groq, RateLimitError


@dataclass
class LLMResult:
    """Standardized response payload from any LLM provider invocation.
    
    Attributes:
        text: Generated textual response.
        input_tokens: Prompt token consumption count.
        output_tokens: Completion token generation count.
        latency_ms: Execution duration in milliseconds.
        model: Identifies the underlying model name/version used.
    """
    text: str
    input_tokens: int
    output_tokens: int
    latency_ms: float
    model: str


class InMemoryLLMCache:
    """In-memory key-value cache keyed by SHA-256 hash of (system, user, temperature).
    
    Used during deterministic evaluation runs to eliminate duplicate inference cost
    and network latency.
    """

    def __init__(self) -> None:
        self._cache: dict[str, LLMResult] = {}

    @staticmethod
    def compute_key(system: str, user: str, temperature: float) -> str:
        """Compute deterministic SHA-256 hash for prompt tuple (system, user, temperature)."""
        payload = f"{system}__QM_SEP__{user}__QM_SEP__{temperature:.4f}"
        return hashlib.sha256(payload.encode("utf-8")).hexdigest()

    def get(self, system: str, user: str, temperature: float) -> Optional[LLMResult]:
        """Retrieve cached LLMResult if present, else None."""
        key = self.compute_key(system, user, temperature)
        return self._cache.get(key)

    def set(self, system: str, user: str, temperature: float, result: LLMResult) -> None:
        """Store an LLMResult indexed by the computed hash key."""
        key = self.compute_key(system, user, temperature)
        self._cache[key] = result

    def clear(self) -> None:
        """Purge all cached entries."""
        self._cache.clear()

    def __len__(self) -> int:
        return len(self._cache)

    def __contains__(self, item: tuple[str, str, float]) -> bool:
        system, user, temperature = item
        return self.compute_key(system, user, temperature) in self._cache


class LLMProvider(ABC):
    """Abstract interface wrapping LLM completion providers."""

    def __init__(self, cache: Optional[InMemoryLLMCache] = None) -> None:
        self.cache = cache

    @abstractmethod
    def complete(
        self,
        system: str,
        user: str,
        temperature: float = 0.0,
        max_tokens: int = 1024,
    ) -> LLMResult:
        """Execute a completion call.
        
        Args:
            system: System instructions and persona constraints.
            user: User input query or prompt payload.
            temperature: Sampling temperature (0.0 for deterministic outputs).
            max_tokens: Upper bound on completion tokens.

        Returns:
            LLMResult containing response text, token counts, latency, and model name.
        """
        pass


class GroqProvider(LLMProvider):
    """Groq API provider with exponential backoff on HTTP 429 rate-limit errors."""

    DEFAULT_MODEL = "llama-3.3-70b-versatile"
    MAX_RETRIES = 3

    def __init__(
        self,
        api_key: Optional[str] = None,
        model: Optional[str] = None,
        cache: Optional[InMemoryLLMCache] = None,
        max_retries: int = MAX_RETRIES,
        initial_backoff_sec: float = 1.0,
        client: Optional[Any] = None,
    ) -> None:
        """Initialize GroqProvider reading environment variables by default.
        
        Args:
            api_key: Groq API key, defaults to GROQ_API_KEY environment variable.
            model: Model name identifier, defaults to GROQ_MODEL or DEFAULT_MODEL.
            cache: Optional InMemoryLLMCache for eval caching.
            max_retries: Maximum consecutive retries on rate limits (default 3).
            initial_backoff_sec: Base sleep duration before exponential doubling.
            client: Optional preconfigured Groq client (useful for unit testing).
        """
        super().__init__(cache=cache)
        self.api_key = api_key if api_key is not None else os.getenv("GROQ_API_KEY", "")
        self.model = model if model is not None else os.getenv("GROQ_MODEL", self.DEFAULT_MODEL)
        self.max_retries = max_retries
        self.initial_backoff_sec = initial_backoff_sec
        self._client = client

    def _get_client(self) -> Groq:
        """Lazily initialize the Groq client or return the injected test client."""
        if self._client is not None:
            return self._client
        if not self.api_key:
            raise ValueError(
                "GROQ_API_KEY is not set. Please provide it via constructor or environment variable."
            )
        self._client = Groq(api_key=self.api_key)
        return self._client

    def complete(
        self,
        system: str,
        user: str,
        temperature: float = 0.0,
        max_tokens: int = 1024,
    ) -> LLMResult:
        """Execute Groq chat completion with rate-limit retry and optional caching."""
        # Check cache if configured
        if self.cache is not None:
            cached_result = self.cache.get(system, user, temperature)
            if cached_result is not None:
                return cached_result

        client = self._get_client()
        attempt = 0
        backoff = self.initial_backoff_sec

        while True:
            try:
                start_time = time.perf_counter()
                response = client.chat.completions.create(
                    messages=[
                        {"role": "system", "content": system},
                        {"role": "user", "content": user},
                    ],
                    model=self.model,
                    temperature=temperature,
                    max_tokens=max_tokens,
                )
                latency_ms = (time.perf_counter() - start_time) * 1000.0

                text = ""
                if response.choices and len(response.choices) > 0:
                    text = response.choices[0].message.content or ""

                input_tokens = 0
                output_tokens = 0
                if hasattr(response, "usage") and response.usage:
                    input_tokens = getattr(response.usage, "prompt_tokens", 0) or 0
                    output_tokens = getattr(response.usage, "completion_tokens", 0) or 0

                result = LLMResult(
                    text=text,
                    input_tokens=input_tokens,
                    output_tokens=output_tokens,
                    latency_ms=round(latency_ms, 2),
                    model=self.model,
                )

                if self.cache is not None:
                    self.cache.set(system, user, temperature, result)

                return result

            except RateLimitError as exc:
                attempt += 1
                if attempt > self.max_retries:
                    raise exc
                time.sleep(backoff)
                backoff *= 2.0


class FakeProvider(LLMProvider):
    """Deterministic canned response provider for offline unit tests and eval runs."""

    def __init__(
        self,
        canned_response: str = "SELECT 1;",
        model: str = "fake-provider-v1",
        cache: Optional[InMemoryLLMCache] = None,
        simulated_latency_ms: float = 15.0,
        simulated_input_tokens: int = 40,
        simulated_output_tokens: int = 20,
    ) -> None:
        """Initialize FakeProvider with controllable canned outputs.
        
        Args:
            canned_response: Static text returned by complete().
            model: Simulated model name.
            cache: Optional InMemoryLLMCache.
            simulated_latency_ms: Canned latency metric.
            simulated_input_tokens: Canned prompt token count.
            simulated_output_tokens: Canned output token count.
        """
        super().__init__(cache=cache)
        self.canned_response = canned_response
        self.model = model
        self.simulated_latency_ms = simulated_latency_ms
        self.simulated_input_tokens = simulated_input_tokens
        self.simulated_output_tokens = simulated_output_tokens
        self.call_history: list[dict[str, Any]] = []

    def complete(
        self,
        system: str,
        user: str,
        temperature: float = 0.0,
        max_tokens: int = 1024,
    ) -> LLMResult:
        """Return canned LLMResult and log invocation parameters."""
        if self.cache is not None:
            cached_result = self.cache.get(system, user, temperature)
            if cached_result is not None:
                return cached_result

        self.call_history.append({
            "system": system,
            "user": user,
            "temperature": temperature,
            "max_tokens": max_tokens,
        })

        result = LLMResult(
            text=self.canned_response,
            input_tokens=self.simulated_input_tokens,
            output_tokens=self.simulated_output_tokens,
            latency_ms=self.simulated_latency_ms,
            model=self.model,
        )

        if self.cache is not None:
            self.cache.set(system, user, temperature, result)

        return result
