# BookHunter

**Discreet thrift book valuation system** — camera-driven identification, price signal aggregation, and haptic feedback for low-attention rare/vintage book hunting in thrift stores and bins.

Designed as cognitive augmentation for polymath bibliophiles who want to maximize signal while minimizing time, attention, and social friction.

## Vision

Current workflow (Google Lens + manual checks) is slow and attracts unwanted attention. BookHunter flips this:

- Launch camera (phone or wireless button camera)
- Auto-extract ISBN/title/author/edition/condition signals via on-device OCR + barcode
- Query price signals (sold comps where possible from eBay/AbeBooks/Amazon proxies)
- Instant haptic verdict: **3 short bursts = good (worth it)** | **1 long = pass**
- Silent logging for later review/export

Future: Truly invisible operation via pocket-clip ESP32-CAM + BLE trigger + device-mounted haptic motor. Phone stays in pocket.

## Current Status

**Phase 0/1 complete** (this repo):
- Complete first-principles architecture & data models
- Runnable Python prototype for OCR/extraction/valuation logic (test on your real thrift photos)
- Flutter cross-platform skeletons (Android + iOS) with ML Kit on-device vision, haptic patterns, mock valuation

**Next**: Backend for real price aggregation, BLE external trigger support, hardware prototype.

## Quick Start

### Python Prototype (validate core logic immediately)

```bash
git clone https://github.com/IAmM3ta/BookHunter.git
cd BookHunter/python

# Install deps (Ubuntu/Debian example; tesseract binary required)
# sudo apt install tesseract-ocr
pip install pillow pytesseract numpy

python book_scanner_prototype.py /path/to/your/thrift_book_photo.jpg [optional_threshold_usd]
```

It will:
- Preprocess image (contrast, resize)
- Run Tesseract OCR with book-optimized config
- Extract ISBN (priority), title, author, year, edition keywords via regex
- Estimate yellowing as condition signal
- Mock valuation with edition/year/ISBN heuristics
- Output JSON + simulate haptic pattern

Tune the OCR config and regex for your typical finds (old fonts, specific publishers). This is the "brain" — ported directly to the Flutter ML Kit service.

### Flutter App (MVP phone-camera version)

1. `flutter create book_hunter_app`
2. Copy contents of `flutter/` from this repo into your new project (merge `pubspec_additions.yaml` into `pubspec.yaml`, add permissions to AndroidManifest.xml / Info.plist)
3. `flutter pub get`
4. Run on physical device (better camera + haptics)

Key files:
- `lib/screens/camera_scan_screen.dart` — Minimal UI trigger + camera preview
- `lib/services/ml_vision_service.dart` — Google ML Kit barcode (ISBN) + Text Recognition v2 + extraction heuristics
- `lib/services/haptic_service.dart` — Precise 3-short / 1-long vibration patterns
- `lib/services/valuation_service.dart` — Mock decision engine (replace with backend HTTP call)
- `lib/models/scan_result.dart` — Structured output matching Python

**Discreet usage**: Tap scan (or map volume key), pocket phone, feel the verdict. No screen staring needed for basic flow.

See `DESIGN.md` for full integration notes and BLE extension plan.

## Architecture (High-Level)

**Layers**:
1. **Acquisition** — Phone camera (MVP) or external wireless camera module. Triggered capture only.
2. **Perception (on-device)** — ML Kit barcode + OCR. Region priority (spine/cover/back). Regex post-processing for ISBN, years, "First Edition", signed, etc. Basic condition signals (yellowing).
3. **Cognition / Valuation** — ISBN → Google Books canonical metadata. Price signals (eBay sold proxies via backend scraping, AbeBooks/Amazon listed, buyback floors). Decision rules with user threshold + rare-flag overrides.
4. **Actuation** — Haptic patterns only (no visual noise). Local logging (sqflite/hive) + optional backend sync.
5. **Hardware Extension (Phase 4)** — ESP32-S3 + OV2640 camera + button + vibration motor. BLE GATT: button notify → phone processes → haptic command write back to device. Pocketable, ~$15-25 BOM.

**Key Constraints & Truths**:
- eBay sold listings API deprecated/restricted (Marketplace Insights behind approval). Practical path: careful backend scraping of sold pages as "market signal" (not gospel). One strong comp often > average for rare books.
- Condition grading is expert/subjective. App flags high-value or rare-signal books for manual inspection. Future on-device classifier trained on your finds.
- Privacy-first: On-device ML Kit preferred. Only metadata/ISBN leaves device.

Full first-principles breakdown, data models (JSON), implementation phases, hardware protocol (GATT services), and mitigation strategies in `DESIGN.md`.

## Haptic Patterns

- **3 short bursts**: Good / worth review (median value above threshold OR rare signals like stated 1st edition)
- **1 long vibration**: Pass

Configurable threshold and rules in settings (future).

## Roadmap

- **Phase 2**: FastAPI backend with cached price aggregation (eBay sold scrape + Abe/Amazon). Rate limiting, ethics notes.
- **Phase 3**: Polish (multi-frame guidance, TFLite condition model, CSV export for listers, battery opts).
- **Phase 4**: Wireless button camera hardware (ESP32 firmware, 3D-printable clip, BLE integration in Flutter).
- **Phase 5**: Advanced (on-device vision for cover type/condition, listing automation hooks).

## Tech Stack

- **Mobile**: Flutter + google_ml_kit (on-device OCR/barcode), camera, flutter_blue_plus (BLE), vibration/sqflite.
- **Prototype**: Python + Pillow + pytesseract + numpy.
- **Backend (planned)**: FastAPI, requests + beautifulsoup4 for scraping (your server only).
- **Hardware**: ESP32-S3 / ESP-IDF or MicroPython, OV2640, BLE GATT custom service.

## Data Model (Simplified)

See `DESIGN.md` for complete JSON schema (scan_id, extracted metadata, valuation with median/range/comps/rare_flags, decision, haptic_pattern).

## License

MIT License. Use freely for personal research and building. If you extend the hardware or backend scraping, add appropriate disclaimers around ToS/legal research intent.

## Acknowledgments

Built as part of ongoing cognitive augmentation work with Grok for Metta (IAmM3ta). Bridges sustainable mobility/OPEV interests with practical bibliophile tooling.

---

**Next immediate action**: Clone, test the Python prototype on your latest thrift finds, then stand up the Flutter MVP. The model is yours — every constraint, trade-off, and extension point is explicit so you can own and evolve it autonomously.

For backend code, hardware firmware sketches, or refinements: open an issue or continue the conversation.