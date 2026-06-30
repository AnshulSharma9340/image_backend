"""
Input Content Safety Guardrail.
Rejects requests containing harmful or offensive brand inputs.
"""
import re
import logging
from typing import Dict, Optional
from pathlib import Path

logger = logging.getLogger(__name__)

# Load word lists from environment / default
BLOCKED_WORDS = [
    "kill", "murder", "terrorist", "nazi", "racist",
    "fuck", "shit", "porn", "xxx", "nsfw",
    # Add more as needed
]

BLOCKED_PATTERNS = [
    r"\b(hate|violence|abuse)\s*(speech|content)\b",
    r"\b(adult|sexual)\s*content\b",
]

class InputSafetyChecker:
    def __init__(self, custom_blocklist: Optional[list] = None):
        self.blocked_words = set(BLOCKED_WORDS + (custom_blocklist or []))

    def validate(self, text: str) -> bool:
        """Returns True if text is safe."""
        if not text:
            return True
        text_lower = text.lower()
        for word in self.blocked_words:
            if word in text_lower:
                logger.warning(f"Blocked word found: {word}")
                return False
        for pattern in BLOCKED_PATTERNS:
            if re.search(pattern, text_lower):
                logger.warning(f"Blocked pattern matched: {pattern}")
                return False
        return True

    def validate_brand_context(self, context: Dict[str, str]) -> bool:
        """Checks all brand context fields."""
        fields = [
            context.get("tagline", ""),
            context.get("brand_description", ""),
            context.get("campaign_description", ""),
        ]
        for field in fields:
            if not self.validate(field):
                return False
        return True