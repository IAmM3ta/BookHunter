#!/usr/bin/env python3
"""
BookHunter Core Prototype (Python)
=================================
Testable perception + cognition pipeline for thrift book valuation.
Uses: Pillow, pytesseract, numpy, requests (for future backend).
Run: python book_scanner_prototype.py /path/to/your/book_photo.jpg

For real thrift photos with variable lighting/angles. Tune OCR config for your typical finds.
This is the "brain" — port key logic (extraction, heuristics) to Dart/Flutter ML Kit later.
"""

import sys
import re
import json
from pathlib import Path
from typing import Optional, Dict, Any, List, Tuple
from dataclasses import dataclass, asdict
from datetime import datetime
import uuid

import numpy as np
from PIL import Image, ImageEnhance, ImageFilter, ImageOps
import pytesseract
import requests  # For future real API calls to backend/Google Books


@dataclass
class ExtractedMetadata:
    isbn: Optional[str] = None
    title: Optional[str] = None
    author: Optional[str] = None
    publisher: Optional[str] = None
    year: Optional[int] = None
    edition: Optional[str] = None  # "First Edition", "1st", etc.
    cover_type: str = "unknown"  # hardcover | trade_pb | mass_market | unknown
    ocr_confidence: float = 0.0
    raw_text: str = ""
    condition_signals: Dict[str, Any] = None  # yellowing, wear, etc.


@dataclass
class Valuation:
    median_est_usd: Optional[float] = None
    range_low_high: Optional[Tuple[float, float]] = None
    comps_count: int = 0
    source_notes: str = "mock / prototype"
    rare_flags: List[str] = None
    confidence: float = 0.5


@dataclass
class ScanResult:
    scan_id: str
    timestamp: str
    image_path: str
    extracted: ExtractedMetadata
    valuation: Valuation
    decision: str  # "good" | "pass" | "review"
    haptic_pattern: str  # "3short" | "1long"


class ImagePreprocessor:
    """Basic image hygiene for OCR under thrift conditions (glare, low contrast, skew)."""
    
    @staticmethod
    def load_and_preprocess(path: str, target_width: int = 1200) -> Image.Image:
        img = Image.open(path).convert("RGB")
        
        # Resize for speed/OCR consistency (preserve aspect)
        if img.width > target_width:
            ratio = target_width / img.width
            new_h = int(img.height * ratio)
            img = img.resize((target_width, new_h), Image.Resampling.LANCZOS)
        
        # Auto contrast + slight sharpen for faded text
        enhancer = ImageEnhance.Contrast(img)
        img = enhancer.enhance(1.3)
        img = img.filter(ImageFilter.SHARPEN)
        
        # Optional: Deskew stub (advanced: use Hough or projection profile)
        # For MVP: Assume user roughly aligns; real app uses ML Kit or OpenCV equiv.
        return img

    @staticmethod
    def estimate_yellowing(img: Image.Image) -> float:
        """Simple proxy for paper aging/foxing. 0=clean white, 1=heavy yellow/brown."""
        arr = np.array(img)
        # Focus on "paper" areas: low saturation, mid-high value
        # Rough: mean of red channel dominance in non-white areas
        r, g, b = arr[:,:,0].astype(float), arr[:,:,1], arr[:,:,2]
        # Yellow-ish: high r+g, low b relative
        yellow_score = np.clip((r + g - 2*b) / (r + g + b + 1e-6), 0, 1)
        # Mask bright/white areas
        brightness = (r + g + b) / 3
        mask = brightness < 220  # ignore pure white margins
        if mask.sum() < 100:
            return 0.0
        return float(np.median(yellow_score[mask]))


class BookExtractor:
    """OCR + regex extraction. Prioritize ISBN, then title/author blocks."""
    
    ISBN_REGEX = re.compile(r'(?:ISBN(?:-1[03])?[:\s]*)?((?:97[89][-\s]?)?\d{1,5}[-\s]?\d{1,7}[-\s]?\d{1,7}[-\s]?[\dX])', re.I)
    YEAR_REGEX = re.compile(r'\b(1[89]\d{2}|20[0-2]\d)\b')
    EDITION_KEYWORDS = ["first edition", "1st edition", "first printing", "1st printing", 
                        "limited edition", "signed", "inscribed", "proof", "arc"]
    
    def __init__(self, tesseract_cmd: Optional[str] = None):
        if tesseract_cmd:
            pytesseract.pytesseract.tesseract_cmd = tesseract_cmd
        # Good config for books: assume mostly horizontal, sparse text, good for spines/covers
        self.ocr_config = r'--oem 3 --psm 6 -c tessedit_char_whitelist=ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789.,;:!?\'"-()[] '

    def extract(self, img: Image.Image) -> ExtractedMetadata:
        # OCR full image (in real: do spine region first, then cover, then back for ISBN)
        raw_text = pytesseract.image_to_string(img, config=self.ocr_config)
        data = pytesseract.image_to_data(img, output_type=pytesseract.Output.DICT)
        confs = [int(c) for c in data['conf'] if int(c) > 0]
        avg_conf = sum(confs) / len(confs) if confs else 0.0
        
        meta = ExtractedMetadata(
            raw_text=raw_text,
            ocr_confidence=round(avg_conf / 100.0, 3),
            condition_signals={"yellowing": round(ImagePreprocessor.estimate_yellowing(img), 2)}
        )
        
        # ISBN (highest priority — often on back cover or copyright)
        isbn_match = self.ISBN_REGEX.search(raw_text.replace(" ", "").replace("-", ""))
        if isbn_match:
            meta.isbn = self._normalize_isbn(isbn_match.group(1))
        
        # Year
        years = self.YEAR_REGEX.findall(raw_text)
        if years:
            # Take most recent plausible (copyright or pub year)
            meta.year = max(int(y) for y in years if 1800 < int(y) < 2027)
        
        # Edition signals
        text_lower = raw_text.lower()
        for kw in self.EDITION_KEYWORDS:
            if kw in text_lower:
                meta.edition = kw.title()
                break
        
        # Naive title/author extraction: Take first few non-ISBN lines as title block
        lines = [l.strip() for l in raw_text.splitlines() if l.strip() and len(l.strip()) > 3]
        if lines:
            # Heuristic: Title often first substantial line(s)
            meta.title = lines[0][:120] if not meta.isbn or len(lines[0]) > 10 else (lines[1] if len(lines) > 1 else None)
            # Author often follows or has "by "
            for i, line in enumerate(lines[:5]):
                if "by " in line.lower() and i > 0:
                    meta.author = line.split("by ", 1)[-1].strip()[:80]
                    break
                if meta.author is None and i == 1 and len(line) < 60:  # likely author
                    meta.author = line[:80]
        
        # Cover type stub (single image hard; in real app use multi-frame or ML classifier)
        # Placeholder: If thick spine visible or "hardcover" word, but for now unknown
        meta.cover_type = "unknown"
        
        return meta

    @staticmethod
    def _normalize_isbn(raw: str) -> str:
        cleaned = re.sub(r'[^0-9X]', '', raw.upper())
        if len(cleaned) == 10:
            return f"ISBN-10: {cleaned}"
        elif len(cleaned) == 13:
            return f"ISBN-13: {cleaned}"
        return cleaned


class ValuationEngine:
    """Price aggregation + decision. Mock for prototype; replace with backend calls."""
    
    def __init__(self, backend_url: Optional[str] = None):
        self.backend_url = backend_url  # e.g. http://localhost:8000/lookup
    
    def get_valuation(self, meta: ExtractedMetadata) -> Valuation:
        if meta.isbn:
            # In real: Call backend or Google Books + price sources
            # Here: Mock realistic values based on signals
            base = 8.0  # common thrift baseline
            if meta.edition and "first" in meta.edition.lower():
                base *= 4.5
            if meta.year and meta.year < 1970:
                base *= 2.2
            if meta.condition_signals and meta.condition_signals.get("yellowing", 0) > 0.6:
                base *= 0.6  # worn
            
            median = round(base * np.random.uniform(0.8, 1.6), 2)  # simulate variance
            return Valuation(
                median_est_usd=median,
                range_low_high=(round(median*0.6, 2), round(median*1.8, 2)),
                comps_count=np.random.randint(3, 12),
                source_notes="MOCK: eBay sold proxy + AbeBooks listed (prototype)",
                rare_flags=["possible_first_edition"] if meta.edition and "first" in meta.edition.lower() else [],
                confidence=0.65 if meta.isbn else 0.4
            )
        else:
            # No ISBN: Lower confidence, title/author search harder
            return Valuation(
                median_est_usd=12.0,
                range_low_high=(5.0, 25.0),
                comps_count=2,
                source_notes="MOCK: Title/author fuzzy match (low confidence)",
                rare_flags=[],
                confidence=0.35
            )
    
    def decide(self, val: Valuation, meta: ExtractedMetadata, user_threshold: float = 25.0) -> Tuple[str, str]:
        """Simple rule: Good if median > threshold AND decent confidence."""
        if val.median_est_usd and val.median_est_usd >= user_threshold and val.confidence > 0.5:
            return "good", "3short"
        elif val.rare_flags:
            return "review", "3short"  # Rare signal worth second look
        else:
            return "pass", "1long"


class HapticSimulator:
    """Simulate device haptics. In Flutter: Use real vibrator with patterns."""
    
    @staticmethod
    def trigger(pattern: str):
        if pattern == "3short":
            print("\u1f539 HAPTIC: \u2022 \u2022 \u2022  (3 short bursts — GOOD / review)")
        elif pattern == "1long":
            print("\u1f538 HAPTIC: ———  (1 long vibration — PASS)")
        else:
            print(f"HAPTIC: {pattern}")


def main(image_path: str, threshold: float = 25.0):
    print(f"\n=== BookHunter Prototype Scan ===\nImage: {image_path}")
    
    preprocessor = ImagePreprocessor()
    extractor = BookExtractor()
    val_engine = ValuationEngine()
    
    try:
        img = preprocessor.load_and_preprocess(image_path)
        meta = extractor.extract(img)
        val = val_engine.get_valuation(meta)
        decision, haptic = val_engine.decide(val, meta, threshold)
        
        result = ScanResult(
            scan_id=str(uuid.uuid4()),
            timestamp=datetime.utcnow().isoformat() + "Z",
            image_path=image_path,
            extracted=meta,
            valuation=val,
            decision=decision,
            haptic_pattern=haptic
        )
        
        print("\n--- Extracted Metadata ---")
        print(json.dumps(asdict(meta), indent=2, default=str))
        print("\n--- Valuation ---")
        print(json.dumps(asdict(val), indent=2, default=str))
        print(f"\nDecision: {decision.upper()} | Haptic: {haptic}")
        
        HapticSimulator.trigger(haptic)
        
        # In real app: Save to local DB, optional photo save, backend log
        out_path = Path(image_path).with_suffix(".scan.json")
        with open(out_path, "w") as f:
            json.dump(asdict(result), f, indent=2, default=str)
        print(f"\nSaved structured result \u2192 {out_path}")
        
    except Exception as e:
        print(f"ERROR: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python book_scanner_prototype.py /path/to/book_image.jpg [threshold_usd]")
        print("Example: python book_scanner_prototype.py ~/Downloads/thrift_find.jpg 30")
        sys.exit(1)
    
    img_path = sys.argv[1]
    thresh = float(sys.argv[2]) if len(sys.argv) > 2 else 25.0
    main(img_path, thresh)
