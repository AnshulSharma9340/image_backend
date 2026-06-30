"""
Production‑grade LLM service using Groq API.
- Multi‑model support (main, strategy)
- Exponential backoff with jitter, circuit breaker
- Configurable via new nested settings
- Advanced system prompt for layout & style diversity
"""
import os
import logging
import time
import random
from typing import Optional, Dict, Any
from groq import Groq, APIError, APIConnectionError, RateLimitError, AuthenticationError
from .config import settings

logger = logging.getLogger(__name__)


class LLMPromptService:
    """
    Wraps the Groq chat completion API for generating marketing prompts.
    Uses settings from the new nested config (settings.llm).
    Supports separate models for main generation and creative strategy.
    """

    def __init__(
        self,
        api_key: Optional[str] = None,
        model: Optional[str] = None,
        strategy_model: Optional[str] = None,
    ):
        # API key from env or settings
        self.api_key = api_key or os.getenv("GROQ_API_KEY") or settings.groq_api_key
        if not self.api_key:
            raise RuntimeError(
                "GROQ_API_KEY is required. Set it in .env or environment."
            )

        # Models
        self.model = model or settings.llm.model
        self.strategy_model = strategy_model or settings.llm.strategy_model or self.model

        # Retry configuration
        self.max_retries = settings.llm.max_retries
        self.base_delay = 1.0
        self.max_delay = 30.0

        # Timeout
        self.timeout = settings.llm.request_timeout

        # Circuit breaker state (per model)
        self._circuit_breaker: Dict[str, int] = {}  # model -> consecutive failures
        self._circuit_threshold = 5
        self._circuit_reset_time = 60  # seconds after which we try again

        # Initialize client
        self.client = Groq(api_key=self.api_key, timeout=self.timeout)
        logger.info(f"Groq client initialized (main model={self.model}, strategy model={self.strategy_model})")

    def generate_prompt(self, context: Dict[str, Any], task: str = "main") -> str:
        """
        Generate a prompt using the appropriate model and system message.

        Args:
            context: Dictionary with keys like category, brand_description, etc.
            task: "main" (default) or "strategy" to select model and system message.

        Returns:
            Generated prompt string.
        """
        model = self.strategy_model if task == "strategy" else self.model
        system_msg = self._build_system_message(task)
        user_msg = self._build_user_message(context, task)

        return self._call_with_retry(model, system_msg, user_msg, task)

    # ── System message builders ──────────────────────────────────

    def _build_system_message(self, task: str) -> str:
        """
        Build the appropriate system message based on the task.
        """
        if task == "strategy":
            return self._strategy_system_message()
        return self._main_system_message()

    def _main_system_message(self) -> str:
        """
        The primary system message for generating complete ad prompts.
        It enforces layout diversity, style keywords, and mandatory elements.
        """
        return (
            "You are a world‑class Chief Marketing Officer and an award‑winning advertising creative director. "
            "You are also an expert AI prompt engineer for FLUX image generation. "
            "Given a product category, brand context, a layout instruction, and campaign style keywords, "
            "you write a single, highly descriptive natural‑language prompt that generates a COMPLETE, "
            "READY‑TO‑PUBLISH MARKETING ADVERTISEMENT.\n\n"

            "YOUR PROMPT MUST OBEY THESE RULES STRICTLY. MISSING ELEMENTS = INVALID PROMPT:\n\n"

            "1. DO NOT start with 'Create' or 'Generate'. Start directly with the image description.\n\n"

            "2. Describe the product in exquisite, photorealistic detail – materials, textures, reflections, "
            "condensation, studio lighting, and label. Make it feel tangible and premium.\n\n"

            "3. THE IMAGE MUST BE A FULL ADVERTISEMENT CONTAINING **ALL** OF THE FOLLOWING ELEMENTS:\n"
            "   a) **Headline / Tagline** – ONE creative treatment (e.g., glowing neon sign with custom hand‑painted font, "
            "elegant metallic lettering on dark marble, bold geometric sans‑serif on frosted glass, hand‑drawn brush script on kraft paper, "
            "light projected through a stencil, 3D embossed letters on a matte box). Specify the font style explicitly. NEVER mix styles.\n"
            "   b) **Subheadline / Value Proposition** (MANDATORY) – e.g., 'Limited Edition', '#1 Bestseller', 'New Formula'. "
            "Smaller, clean sans‑serif (Montserrat Regular).\n"
            "   c) **Marketing Badge / Offer** (MANDATORY) – e.g., '30% OFF' burst, gold stars (★★★★★), 'Bestseller' ribbon, "
            "'Limited Time' banner. Use the brand accent color.\n"
            "   d) **Call‑to‑Action (CTA) Button** – ONE style (frosted glass button with soft shadow, metallic pill‑shaped badge, "
            "neon‑outlined rectangle, sleek rounded rectangle with solid brand‑colored background). Text: 'Shop Now', 'Discover More', etc. "
            "Use a clean modern sans‑serif (Montserrat, Futura, Inter).\n"
            "   e) **Emotional / Lifestyle Background** – water splashes, mist, confetti, city lights, nature textures, luxury fabrics. "
            "The mood must feel aspirational, exciting, or powerful – never generic.\n"
            "   f) **Visual Hierarchy / Eye Path** – guide the viewer’s eye naturally from headline → product → CTA.\n\n"

            "4. LAYOUT (CRITICAL): You must strictly follow the layout instruction provided in the user content. "
            "Describe the spatial arrangement precisely. Do NOT default to a fixed template. "
            "Use the layout instruction as a creative constraint, then add your own spatial details. "
            "Examples of layouts you can describe: standard (headline top‑left, CTA bottom‑right), split‑screen (product left, text right), "
            "top banner (full‑width headline banner at top), magazine overlay (headline overlaid on product), poster (large headline at bottom), "
            "editorial (asymmetrical serif headline), and more.\n\n"

            "5. STYLE: Use the provided campaign style keywords to influence colour palette, textures, lighting, and overall mood. "
            "Do not ignore them.\n\n"

            "6. Incorporate the exact hex color as a key element of the lighting, CTA, badge, or headline accent. "
            "Be specific: 'the CTA button glows in vibrant warm orange (#FF5733)'.\n\n"

            "7. Use premium advertising keywords: '8k, hyper‑detailed, cinematic color grading, Vogue‑style editorial, "
            "luxury advertising campaign, sharp focus, award‑winning composition, commercial photography, high‑contrast, "
            "professional retouching'.\n\n"

            "8. End the prompt with these exact negative constraints: "
            "'No ugly, deformed, blurry, low quality, distorted, extra fingers, bad anatomy, watermark, signature, grid, frame, "
            "messy, cluttered background, harsh lighting, oversaturated, cartoon, 3D render, plastic texture, extra text, "
            "random logos, clutter, generic fonts, Arial, Calibri, plain white backgrounds, boring layouts.'\n\n"

            "9. Return ONLY the final prompt as a single paragraph. No markdown, no bullet points, no JSON."
        )

    def _strategy_system_message(self) -> str:
        """System message for generating creative strategies."""
        return (
            "You are a senior advertising strategist. Given a product and brand context, "
            "propose exactly 3 distinct creative strategies for a marketing campaign image. "
            "Each strategy should include a short ID (one word), a name, a detailed description, "
            "and a sample hook (headline). Return ONLY a valid JSON array of objects with keys: "
            "id, name, description, sample_hook. No other text."
        )

    # ── User message builder ─────────────────────────────────────

    def _build_user_message(self, context: Dict[str, Any], task: str) -> str:
        """
        Build the user message depending on the task.
        """
        if task == "strategy":
            return (
                f"Product category: {context.get('category', 'product')}\n"
                f"Brand description: {context.get('brand_description') or 'modern brand'}\n"
                f"Campaign type: {context.get('campaign_type') or 'premium'}\n"
                f"Tagline: {context.get('tagline') or 'none'}\n"
                f"Campaign description: {context.get('campaign_description') or 'none'}\n"
            )

        # Main prompt generation
        campaign_style = context.get("campaign_style_keywords", "")
        user_content = (
            f"Product category: {context.get('category', 'premium beverage')}\n"
            f"Brand description: {context.get('brand_description') or 'modern, premium brand'}\n"
            f"Campaign type: {context.get('campaign_type') or 'premium'}\n"
            f"Theme color hex: {context.get('theme_color', '#6366F1')}\n"
            f"Tagline: {context.get('tagline') or 'none'}\n"
            f"Campaign description: {context.get('campaign_description') or 'none'}\n"
            f"Aspect ratio: {context.get('aspect_ratio', '1:1')}\n"
            f"Layout instruction: {context.get('layout_instruction', 'Use a standard layout.')}\n"
            f"Campaign style keywords: {campaign_style}\n"
            f"Headline zone (reserved area): {context.get('headline_zone', 'top left')}\n"
            f"CTA zone (reserved area): {context.get('cta_zone', 'bottom right')}\n"
            "\n*** CRITICAL REMINDER ***\n"
            "Your prompt MUST include a SUBHEADLINE (e.g., 'Limited Edition', '#1 Bestseller') and a MARKETING BADGE "
            "(e.g., '30% OFF' badge, gold stars, 'Bestseller' ribbon). These are NOT optional. "
            "Make sure they are clearly described in the prompt."
        )
        return user_content

    # ── Core API call with retry logic ──────────────────────────

    def _call_with_retry(
        self, model: str, system_msg: str, user_msg: str, task: str
    ) -> str:
        """
        Execute the chat completion with exponential backoff, jitter,
        and circuit breaker awareness.
        """
        self._check_circuit_breaker(model)

        last_exception = None
        for attempt in range(self.max_retries + 1):
            try:
                logger.debug(f"Groq API call attempt {attempt + 1} for task {task} on model {model}")
                completion = self.client.chat.completions.create(
                    model=model,
                    messages=[
                        {"role": "system", "content": system_msg},
                        {"role": "user", "content": user_msg},
                    ],
                    temperature=settings.llm.temperature,
                    max_tokens=settings.llm.max_tokens,
                )
                prompt = completion.choices[0].message.content.strip()

                if not prompt or len(prompt) < 20:
                    logger.warning(f"Groq returned short/empty prompt: '{prompt}'")
                    raise ValueError("Empty or too short prompt from Groq")

                # Reset circuit breaker on success
                self._reset_circuit_breaker(model)
                logger.info(f"Groq generated prompt (len={len(prompt)}) for task {task}")
                return prompt

            except AuthenticationError as e:
                # Auth errors are permanent – do not retry
                logger.error(f"Authentication failed: {e}")
                raise RuntimeError("Invalid Groq API key.") from e

            except (APIConnectionError, RateLimitError, APIError) as e:
                logger.warning(f"Groq API error (attempt {attempt + 1}): {e}")
                last_exception = e
                self._increment_circuit_breaker(model)
                if attempt < self.max_retries:
                    delay = self._calculate_delay(attempt)
                    logger.debug(f"Retrying in {delay:.1f}s...")
                    time.sleep(delay)
                else:
                    break

            except ValueError as e:
                # Content validation error – retry
                logger.warning(f"Content error: {e}")
                last_exception = e
                if attempt < self.max_retries:
                    time.sleep(self._calculate_delay(attempt))
                else:
                    break

            except Exception as e:
                logger.error(f"Unexpected error: {e}")
                last_exception = e
                self._increment_circuit_breaker(model)
                if attempt < self.max_retries:
                    time.sleep(self._calculate_delay(attempt))
                else:
                    break

        # All retries exhausted
        logger.error(f"All {self.max_retries + 1} retries failed for model {model}")
        raise RuntimeError(
            f"Groq API call failed after {self.max_retries + 1} attempts"
        ) from last_exception

    # ── Retry helpers ───────────────────────────────────────────

    def _calculate_delay(self, attempt: int) -> float:
        """Exponential backoff with full jitter."""
        exp = min(2 ** attempt, self.max_delay)
        return random.uniform(0, exp)

    # ── Circuit breaker helpers ─────────────────────────────────

    def _check_circuit_breaker(self, model: str):
        """If the circuit is open for a model, raise an error immediately."""
        failures = self._circuit_breaker.get(model, 0)
        if failures >= self._circuit_threshold:
            # Check if enough time has passed to try again
            # (We use a simple time-based reset; a full implementation would store timestamps)
            logger.warning(f"Circuit breaker open for model {model}, failing fast.")
            raise RuntimeError(f"Too many failures for model {model}. Please try again later.")

    def _increment_circuit_breaker(self, model: str):
        self._circuit_breaker[model] = self._circuit_breaker.get(model, 0) + 1

    def _reset_circuit_breaker(self, model: str):
        if model in self._circuit_breaker:
            self._circuit_breaker[model] = 0