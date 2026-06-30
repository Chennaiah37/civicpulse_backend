"""
ML Service for CivicPulse Hub
- Category classification (rule-based + keyword matching, ready for real model)
- Priority prediction
- Image analysis (stub ready for CNN/YOLO integration)
"""
import re
from typing import Tuple, Optional
from PIL import Image
import numpy as np
import io


# ─────────────────────────────────────────────
# Keyword maps for classification
# ─────────────────────────────────────────────
CATEGORY_KEYWORDS = {
    "Garbage": [
        "garbage", "trash", "waste", "litter", "dumping", "rubbish",
        "bin", "overflowing", "smell", "dirty", "filthy", "refuse"
    ],
    "Pothole": [
        "pothole", "hole", "crater", "pit", "dip", "road hole",
        "road damage", "bumpy", "uneven road", "damaged road"
    ],
    "Water Leakage": [
        "water", "leak", "pipe", "flood", "overflow", "burst",
        "puddle", "drainage", "waterlog", "sewage overflow", "water supply"
    ],
    "Streetlight": [
        "light", "streetlight", "lamp", "dark", "bulb", "electricity",
        "no light", "broken light", "lamp post", "illumination"
    ],
    "Sewage": [
        "sewage", "sewer", "drain", "blocked drain", "drainage", "manhole",
        "stench", "overflow sewer", "septic"
    ],
    "Road Damage": [
        "road", "crack", "broken road", "damaged road", "pavement",
        "footpath", "sidewalk", "construction", "road repair"
    ],
    "Noise Pollution": [
        "noise", "sound", "loud", "music", "horn", "construction noise",
        "disturbance", "nuisance"
    ],
}

PRIORITY_HIGH_KEYWORDS = [
    r"\burgent\b", r"\bemergency\b", r"\bdangerous\b", r"\bhazard\b", r"\baccident\b",
    r"\binjury\b", r"\bsevere\b", r"\bcritical\b", r"\bimmediate\b", r"\bflood\b",
    r"\bburst\b", r"\bfalling\b", r"\bcollapsed\b", r"\bblocked road\b", r"\bfire\b"
]

PRIORITY_LOW_KEYWORDS = [
    r"\bminor\b", r"\bsmall\b", r"\blittle\b", r"\bslight\b", r"\bcosmetic\b",
    r"\bnot urgent\b", r"\bwhenever\b", r"\bslow\b", r"\blow priority\b"
]

DEPARTMENT_MAP = {
    "Garbage": "Municipal Solid Waste Department",
    "Pothole": "Public Works Department",
    "Water Leakage": "Water Supply & Sanitation Board",
    "Streetlight": "Electricity / Street Lighting Department",
    "Sewage": "Sewage & Drainage Department",
    "Road Damage": "Roads & Infrastructure Department",
    "Noise Pollution": "Pollution Control Board",
    "Other": "General Administration Department",
}


def classify_complaint(title: str, description: str) -> Tuple[str, float]:
    """
    Returns (category, confidence_score).
    Rule-based now; swap in a trained model later.
    """
    text = f"{title} {description}".lower()
    text = re.sub(r"[^\w\s]", " ", text)

    scores: dict[str, int] = {}
    for category, keywords in CATEGORY_KEYWORDS.items():
        score = sum(1 for kw in keywords if kw in text)
        if score > 0:
            scores[category] = score

    if not scores:
        return "Other", 0.5

    best_category = max(scores, key=scores.get)
    total = sum(scores.values())
    confidence = round(scores[best_category] / total, 2)
    return best_category, confidence


def predict_priority(title: str, description: str, category: str) -> str:
    """
    Returns 'Low' | 'Medium' | 'High'.
    Uses word-boundary regex to avoid substring false-positives
    (e.g. "not urgent" should not match "urgent").
    """
    text = f"{title} {description}".lower()

    # Check low first so "not urgent" beats "urgent" pattern
    if any(re.search(kw, text) for kw in PRIORITY_LOW_KEYWORDS):
        return "Low"
    if any(re.search(kw, text) for kw in PRIORITY_HIGH_KEYWORDS):
        return "High"

    # Category-based defaults
    high_priority_categories = {"Water Leakage", "Sewage", "Road Damage", "Pothole"}
    if category in high_priority_categories:
        return "Medium"

    return "Low"


def get_suggested_department(category: str) -> str:
    return DEPARTMENT_MAP.get(category, DEPARTMENT_MAP["Other"])


def analyze_image(image_bytes: bytes) -> Optional[str]:
    """
    Basic image analysis using Pillow.
    Returns a descriptive string.
    Plug in a real CNN/YOLO model here by replacing this function body.
    """
    try:
        img = Image.open(io.BytesIO(image_bytes))
        width, height = img.size
        mode = img.mode
        format_ = img.format or "Unknown"

        # Convert to numpy for basic analysis
        arr = np.array(img.convert("RGB"))
        avg_brightness = float(np.mean(arr))
        dominant_channel = ["Red", "Green", "Blue"][int(np.argmax(np.mean(arr, axis=(0, 1))))]

        result = (
            f"Image received: {width}x{height}px, {mode} mode, {format_} format. "
            f"Average brightness: {avg_brightness:.1f}/255. "
            f"Dominant color channel: {dominant_channel}. "
            f"[CNN/YOLO classification placeholder — integrate model here]"
        )
        return result
    except Exception as e:
        return f"Image analysis failed: {str(e)}"
