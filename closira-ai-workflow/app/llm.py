"""
llm.py
------
Responsibility: Thin, reusable wrapper around the Anthropic Messages API.
All LLM calls in the project go through LLMClient — keeping model choice,
defaults, and error handling in one place.
"""

import anthropic

from app.config import ANTHROPIC_API_KEY, ANTHROPIC_MODEL, MAX_TOKENS, TEMPERATURE


class LLMClient:
    """Synchronous, non-streaming Claude client."""

    def __init__(self) -> None:
        self._client = anthropic.Anthropic(api_key=ANTHROPIC_API_KEY)

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def chat(
        self,
        system_prompt: str,
        messages: list[dict],
        max_tokens: int | None = None,
        temperature: float | None = None,
    ) -> str:
        """
        Send a multi-turn conversation to Claude and return the reply.

        Args:
            system_prompt: Sets the assistant's role and grounding context.
            messages:      List of {"role": "user"|"assistant", "content": str}.
            max_tokens:    Override MAX_TOKENS from config.
            temperature:   Override TEMPERATURE from config.

        Returns:
            The assistant's reply as a stripped plain string.

        Raises:
            RuntimeError: On any Anthropic API error.
        """
        try:
            response = self._client.messages.create(
                model=ANTHROPIC_MODEL,
                max_tokens=max_tokens if max_tokens is not None else MAX_TOKENS,
                temperature=temperature if temperature is not None else TEMPERATURE,
                system=system_prompt,
                messages=messages,
            )
            return response.content[0].text.strip()
        except anthropic.APIError as exc:
            raise RuntimeError(f"Anthropic API error: {exc}") from exc

    def simple_completion(self, prompt: str, system_prompt: str = "") -> str:
        """
        Single-turn convenience wrapper around chat().

        Args:
            prompt:        The user message.
            system_prompt: Optional system-level context.

        Returns:
            The assistant's reply as a stripped plain string.
        """
        return self.chat(
            system_prompt=system_prompt,
            messages=[{"role": "user", "content": prompt}],
        )
