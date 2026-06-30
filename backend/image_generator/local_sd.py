import torch
from diffusers import StableDiffusionPipeline
import logging

logger = logging.getLogger(__name__)

class LocalSDGenerator:
    def __init__(self):
        model_id = "prompthero/openjourney-v4"   # or your preferred fine‑tune
        self.pipe = StableDiffusionPipeline.from_pretrained(
            model_id,
            torch_dtype=torch.float16,
            safety_checker=None,
        )
        self.pipe.enable_attention_slicing()
        self.pipe.to("cuda")
        logger.info("OpenJourney v4 loaded (4 GB VRAM)")

    def generate(
        self,
        prompt: str,
        negative_prompt: str = "",
        width: int = 512,
        height: int = 512,
        num_inference_steps: int = 50,   # <-- steps for high quality
    ):
        image = self.pipe(
            prompt=prompt,
            negative_prompt=negative_prompt,
            num_inference_steps=num_inference_steps,
            guidance_scale=7.5,
            width=width,
            height=height,
        ).images[0]
        return image