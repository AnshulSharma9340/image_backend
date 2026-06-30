"""
Subject Consistency Engine – prepares IP‑Adapter/ControlNet conditioning.
Uses hardcoded product/logo URLs for now.
"""
import logging
from typing import Optional

logger = logging.getLogger(__name__)

class SubjectConsistencyEngine:
    def __init__(self):
        self.ip_adapter_scale = 0.85
        self.controlnet_depth_scale = 0.65

    def build_conditioning_payload(
        self,
        product_image_url: str,
        product_colors: list,
        brand_logo_url: Optional[str] = None,
    ) -> dict:
        """
        Returns a conditioning dict ready for the GPU worker.
        """
        reference_images = [
            {
                "url": product_image_url,
                "role": "product_subject",
                "ip_adapter_weight": self.ip_adapter_scale,
                "controlnet_depth_weight": self.controlnet_depth_scale,
                "preserve_colors": product_colors,
            }
        ]
        if brand_logo_url:
            reference_images.append({
                "url": brand_logo_url,
                "role": "brand_logo",
                "ip_adapter_weight": 0.4,
                "preserve_colors": True,
            })

        return {
            "reference_images": reference_images,
            "subject_masking": True,
            "global_style_strength": 0.7,
        }