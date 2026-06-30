"""
FastAPI router for the Campaign Platform – Production Grade.
Endpoints:
- POST /generate-prompt          : single or batch prompt generation
- POST /creative-strategies      : generate 3 creative strategies
- POST /generate-image           : full pipeline (prompt + image)
- POST /score-prompt             : heuristic scoring (stub)
Includes guardrails, rate limiting, job tracking, and feature flags.
"""
import logging
import io
import uuid
from fastapi import APIRouter, HTTPException, Request, status
from .schemas import CampaignGenerateRequest
from .engine import PromptBuilderEngine
from .config import settings
from product_understanding.engine import ProductUnderstandingEngine
from image_storage.engine import ImageStorageEngine
from subject_consistency.engine import SubjectConsistencyEngine
from guardrails.input_safety import InputSafetyChecker
from guardrails.output_validator import OutputValidator
from guardrails.job_tracker import JobTracker
from image_generator.local_sd import LocalSDGenerator

logger = logging.getLogger(__name__)
router = APIRouter()

# Engines
engine = PromptBuilderEngine(use_llm=True)
product_engine = ProductUnderstandingEngine()
storage = ImageStorageEngine()
consistency_engine = SubjectConsistencyEngine()

# Image generator (local SD 1.5, 4GB‑optimised)
try:
    image_generator = LocalSDGenerator()
    logger.info("Local SD image generator loaded.")
except Exception as e:
    logger.warning(f"Could not load local image generator: {e}")
    image_generator = None

# Guardrails
input_safety = InputSafetyChecker()
output_validator = OutputValidator()
job_tracker = JobTracker()


# ──────────────────────────────────────────────────────────────
# Helpers
# ──────────────────────────────────────────────────────────────

async def _process_product_and_logo(request: CampaignGenerateRequest, job_id: str):
    """Decode and store product image + optional logo, return URLs."""
    product_meta = request.product_image_meta
    product_url = await storage.save_base64_image(
        base64_data=product_meta.base64_stream_preview,
        filename=product_meta.filename,
        content_type=product_meta.content_type,
    )
    logger.info(f"Job {job_id} - Product image saved at {product_url}")

    logo_url = None
    if request.brand_logo_meta:
        logo_url = await storage.save_base64_image(
            base64_data=request.brand_logo_meta.base64_stream_preview,
            filename=request.brand_logo_meta.filename,
            content_type=request.brand_logo_meta.content_type,
        )
        logger.info(f"Job {job_id} - Logo saved at {logo_url}")
    return product_url, logo_url


def _get_layout_description(request: CampaignGenerateRequest):
    """Extract layout instruction from request."""
    layout_template = request.engine_configuration.layout_template or "auto"
    if layout_template == "auto":
        return (
            "Choose the layout that best fits the campaign mood. "
            "Be creative with the spatial arrangement of headline, product, and CTA."
        )
    layout_desc = settings.LAYOUT_TEMPLATES.get(
        layout_template, settings.LAYOUT_TEMPLATES["standard"]
    )
    return f"Use this exact layout: {layout_desc}"


# ──────────────────────────────────────────────────────────────
# Endpoints
# ──────────────────────────────────────────────────────────────

@router.post("/generate-prompt")
async def generate_prompt(request: CampaignGenerateRequest, req: Request):
    """
    Generate marketing prompts + conditioning payload.
    Supports single or batch (via target_variations) and optional strategy_id.
    """
    job_id = job_tracker.generate_job_id()
    client_ip = req.client.host if req.client else "unknown"
    job_tracker.log_request(job_id, "/generate-prompt", client_ip)
    req.state.job_id = job_id

    if not input_safety.validate_brand_context(request.brand_context.dict()):
        logger.warning(f"Job {job_id} - Content policy violation.")
        raise HTTPException(status_code=400, detail="Content policy violation.")

    try:
        logger.info(f"Job {job_id} - Prompt generation request received.")
        zones = request.engine_configuration.layout_aware_v2_zones.dict()
        aspect_ratio = request.engine_configuration.spatial_aspect_ratio
        layout_instruction = _get_layout_description(request)

        product_url, logo_url = await _process_product_and_logo(request, job_id)

        product_features = await product_engine.analyze_product(product_url)
        category = request.category_override or product_features.category
        logger.info(f"Job {job_id} - Using category: {category}")

        num_variations = request.engine_configuration.target_variations
        if not settings.feature_flags.enable_batch_variation:
            num_variations = 1

        positive_prompts = engine.generate_prompts(
            context=request.brand_context,
            category=category,
            aspect_ratio=aspect_ratio,
            zones=zones,
            layout_instruction=layout_instruction,
            num_variations=num_variations,
            strategy_id=getattr(request, 'strategy_id', None),
        )

        negative_prompt = engine.generate_negative_prompt(zones=zones)

        for idx, prompt in enumerate(positive_prompts):
            is_valid, error_msg = output_validator.validate(prompt)
            if not is_valid:
                logger.error(f"Job {job_id} - Prompt {idx} validation failed: {error_msg}")
                raise HTTPException(status_code=500, detail="Generated content rejected by safety filter.")

        conditioning = consistency_engine.build_conditioning_payload(
            product_image_url=product_url,
            product_colors=product_features.dominant_colors,
            brand_logo_url=logo_url,
        )

        logger.info(f"Job {job_id} - Generated {len(positive_prompts)} prompt(s).")
        return {
            "status": "success",
            "job_id": job_id,
            "positive_prompts": positive_prompts,
            "negative_prompt": negative_prompt,
            "product_image_url": product_url,
            "product_features": {
                "category": product_features.category,
                "shape": product_features.shape,
                "dominant_colors": product_features.dominant_colors,
            },
            "conditioning_payload": conditioning,
        }

    except HTTPException:
        raise
    except Exception as exc:
        logger.exception(f"Job {job_id} - Prompt generation failed")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Internal error (reference ID: {job_id})",
        )


@router.post("/creative-strategies")
async def creative_strategies(request: CampaignGenerateRequest, req: Request):
    """
    Generate three distinct creative strategies for the campaign.
    """
    if not settings.feature_flags.enable_creative_strategy_agent:
        raise HTTPException(status_code=404, detail="Creative strategy agent is disabled.")

    job_id = job_tracker.generate_job_id()
    client_ip = req.client.host if req.client else "unknown"
    job_tracker.log_request(job_id, "/creative-strategies", client_ip)
    req.state.job_id = job_id

    if not input_safety.validate_brand_context(request.brand_context.dict()):
        logger.warning(f"Job {job_id} - Content policy violation.")
        raise HTTPException(status_code=400, detail="Content policy violation.")

    try:
        logger.info(f"Job {job_id} - Creative strategy request received.")
        zones = request.engine_configuration.layout_aware_v2_zones.dict()
        aspect_ratio = request.engine_configuration.spatial_aspect_ratio

        product_url, _ = await _process_product_and_logo(request, job_id)
        product_features = await product_engine.analyze_product(product_url)
        category = request.category_override or product_features.category

        strategies = engine.generate_creative_strategies(
            context=request.brand_context,
            category=category,
            aspect_ratio=aspect_ratio,
            zones=zones,
        )

        logger.info(f"Job {job_id} - Generated {len(strategies)} strategies.")
        return {
            "status": "success",
            "job_id": job_id,
            "strategies": strategies,
        }

    except HTTPException:
        raise
    except Exception as exc:
        logger.exception(f"Job {job_id} - Strategy generation failed")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Internal error (reference ID: {job_id})",
        )


@router.post("/generate-image")
async def generate_image(request: CampaignGenerateRequest, req: Request):
    """
    Full pipeline: generate prompt + generate image using local SD.
    Supports draft and high quality modes via generation_quality field.
    """
    if image_generator is None:
        raise HTTPException(status_code=500, detail="Image generator is not available.")

    job_id = job_tracker.generate_job_id()
    client_ip = req.client.host if req.client else "unknown"
    job_tracker.log_request(job_id, "/generate-image", client_ip)
    req.state.job_id = job_id

    if not input_safety.validate_brand_context(request.brand_context.dict()):
        logger.warning(f"Job {job_id} - Content policy violation.")
        raise HTTPException(status_code=400, detail="Content policy violation.")

    try:
        logger.info(f"Job {job_id} - Image generation request received.")
        zones = request.engine_configuration.layout_aware_v2_zones.dict()
        aspect_ratio = request.engine_configuration.spatial_aspect_ratio
        layout_instruction = _get_layout_description(request)

        product_url, logo_url = await _process_product_and_logo(request, job_id)

        product_features = await product_engine.analyze_product(product_url)
        category = request.category_override or product_features.category
        logger.info(f"Job {job_id} - Using category: {category}")

        positive_prompt = engine.generate_layout_aware_prompt(
            context=request.brand_context,
            category=category,
            aspect_ratio=aspect_ratio,
            zones=zones,
            layout_instruction=layout_instruction,
        )
        negative_prompt = engine.generate_negative_prompt(zones=zones)

        is_valid, error_msg = output_validator.validate(positive_prompt)
        if not is_valid:
            logger.error(f"Job {job_id} - Output validation failed: {error_msg}")
            raise HTTPException(status_code=500, detail="Generated content rejected by safety filter.")

        # Quality settings
                # Quality settings
        quality = request.engine_configuration.generation_quality
        if quality == "draft":
            base_size = 384
            num_steps = 15
        elif quality == "high":
            base_size = 512
            num_steps = 100
        else:  # ultra (best quality, ~5‑10 minutes)
            base_size = 512
            num_steps = 700

        # Determine image size based on aspect ratio
        if aspect_ratio == "1:1":
            width, height = base_size, base_size
        elif aspect_ratio == "16:9":
            width, height = int(base_size * 16 / 9), base_size
        elif aspect_ratio == "9:16":
            width, height = base_size, int(base_size * 16 / 9)
        else:
            width, height = base_size, base_size

        # Generate image
        logger.info(f"Job {job_id} - Running local SD generation (quality={quality}, steps={num_steps}, size={width}x{height})...")
        image = image_generator.generate(
            prompt=positive_prompt,
            negative_prompt=negative_prompt,
            width=width,
            height=height,
            num_inference_steps=num_steps,
        )

        # Save the generated image to storage
        img_bytes = io.BytesIO()
        image.save(img_bytes, format="PNG")
        img_bytes.seek(0)
        generated_image_url = await storage.save_image_bytes(
            file_data=img_bytes.read(),
            filename=f"generated_{uuid.uuid4()}.png",
            content_type="image/png",
        )
        logger.info(f"Job {job_id} - Image saved at {generated_image_url}")

        return {
            "status": "success",
            "job_id": job_id,
            "positive_prompt": positive_prompt,
            "negative_prompt": negative_prompt,
            "generated_image_url": generated_image_url,
        }

    except HTTPException:
        raise
    except Exception as exc:
        logger.exception(f"Job {job_id} - Image generation failed")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Internal error (reference ID: {job_id})",
        )


@router.post("/score-prompt")
async def score_prompt(request: dict, req: Request):
    """
    (Stub) Heuristic scoring of a generated prompt.
    """
    raise HTTPException(status_code=501, detail="Scoring service not yet implemented.")