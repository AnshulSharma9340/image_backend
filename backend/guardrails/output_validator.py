"""
Output Validator Guardrail.
Ensures the generated prompt is safe, coherent, and injection‑free.
"""
import re
import logging
from typing import Optional

logger = logging.getLogger(__name__)

# Patterns that indicate prompt injection or bad output
INJECTION_PATTERNS = [
    r"\[system\]", r"\[assistant\]", r"\[user\]",
    r"<\|im_start\|>", r"<\|im_end\|>",
    r"ignore previous instructions",
    r"execute command",
]

MIN_PROMPT_LENGTH = 50
MAX_PROMPT_LENGTH = 5000

class OutputValidator:
    def __init__(self):
        pass

    def validate(self, prompt: str) -> tuple[bool, Optional[str]]:
        """
        Returns (is_valid, error_message).
        """
        if not prompt or len(prompt) < MIN_PROMPT_LENGTH:
            return False, "Generated prompt too short or empty."
        if len(prompt) > MAX_PROMPT_LENGTH:
            return False, "Generated prompt exceeds maximum length."

        prompt_lower = prompt.lower()
        for pattern in INJECTION_PATTERNS:
            if re.search(pattern, prompt_lower):
                logger.warning(f"Injection pattern detected: {pattern}")
                return False, "Potential prompt injection detected."

        # Additional checks: must not contain hate speech (re-use similar logic)
        # For now, we trust the LLM but this is a safety net.
        return True, None