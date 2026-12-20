"""Optional offline image captioning. All model assets must already exist on the host."""
from functools import lru_cache
from io import BytesIO
import os
from pathlib import Path
import re
from threading import Lock

from PIL import Image

MODEL = "Salesforce/blip-image-captioning-base"
_inference = Lock()


def configured():
    weights = Path(os.getenv("TRIVENI_BLIP_MODEL_PATH", ""))
    config = Path(os.getenv("TRIVENI_BLIP_CONFIG_PATH") or weights)
    return (weights / "model.safetensors").is_file() and (config / "config.json").is_file()


@lru_cache(maxsize=1)
def load(weights, config):
    import torch
    from transformers import BlipConfig, BlipForConditionalGeneration, BlipProcessor
    torch.set_num_threads(min(4, os.cpu_count() or 1))
    processor = BlipProcessor.from_pretrained(config, local_files_only=True)
    architecture = BlipConfig.from_pretrained(config, local_files_only=True)
    model = BlipForConditionalGeneration.from_pretrained(
        weights, config=architecture, local_files_only=True, use_safetensors=True).eval()
    return processor, model


def assess_pixels(photo, base):
    from .model import VisualExtraction
    from .intelligence import desks
    if not configured():
        raise ValueError("Offline model files unavailable")
    import torch
    weights = os.environ["TRIVENI_BLIP_MODEL_PATH"]
    with _inference, torch.inference_mode(), Image.open(BytesIO(photo)) as image:
        processor, model = load(weights, os.getenv("TRIVENI_BLIP_CONFIG_PATH") or weights)
        tokens = model.generate(**processor(images=image.convert("RGB"), return_tensors="pt"),
                                do_sample=False, num_beams=3, max_new_tokens=32)
        caption = processor.decode(tokens[0], skip_special_tokens=True).strip()[:280]
    if not caption:
        raise ValueError("Offline model returned no caption")
    # The caption is inferred from pixels. An object alone does not establish a fault.
    candidates = [
        (r"\b(potholes?|damaged road|broken pavement|cracked road)\b", "road", "uneven road surface", "Possible road surface damage."),
        (r"\b(litter|trash|garbage|rubbish|waste)\b", "sanitation", "scattered waste", "Possible waste accumulation."),
        (r"\b(leaking pipe|water leak|burst pipe|broken water pipe)\b", "water", "visible pipe", "Possible water infrastructure fault."),
    ]
    category, observation, summary = base.category, "image inconclusive", "Nature of the issue is uncertain."
    for pattern, proposed, clue, description in candidates:
        if re.search(pattern, caption, re.I) and base.category in ("other", proposed) and not base.emergency_indicators:
            category, observation, summary = proposed, clue, description
            break
    if category == "sanitation" and re.search(r"\b(bin|bins|dumpster|container)\b", caption, re.I):
        observation, summary = "waste container", "Nature of the issue is uncertain."
    observations=[observation]
    if observation=="image inconclusive":
        if re.search(r"\b(road|street|pavement)\b",caption,re.I):observations.append("road or street in view")
        if re.search(r"\b(pipe|tube|tubing)\b",caption,re.I):observations.append("tubular object")
    routes = desks(category, base.location)
    data = base.model_dump()
    data.update(category=category, observations=observations, local_summary=summary,
                summary="Image model caption (unverified): " + caption,
                suggested_department=routes[0] if len(routes) == 1 else base.suggested_department,
                uncertainty=list(dict.fromkeys(["officer_visual_confirmation", *base.uncertainty]))[:6],
                missing_information=list(dict.fromkeys(["field_confirmation_of_condition", *base.missing_information]))[:5])
    return VisualExtraction.model_validate(data)
