# BookHunter: Discreet Thrift Book Valuation System
## Architecture, Implementation Plan & Code Skeletons

**Version:** 0.1 MVP Draft  
**Date:** 2026-05-22  
**Author:** Grok (polymath augmentation for Metta)  
**Goal:** Autonomous, low-attention book scanning + valuation for rare/vintage/antique flip potential in thrift environments. Haptic yes/no feedback. Extensible to wireless button camera hardware.

---

## 1. First-Principles Constraints & Requirements

### Core Problem Decomposition
- **Acquisition:** Capture high-quality images of book cover/spine/back with minimal user motion/visibility. Phone camera visible = attention. → External or minimized acquisition.
- **Perception (CV):** Extract structured data from images under variable lighting/angles (thrift bins poor conditions):
  - Primary key: ISBN/EAN (barcode) or textual title/author/publisher/year/edition.
  - Secondary: Cover type (hardcover vs paperback), approximate condition signals.
  - Challenges: Perspective distortion, glare, partial occlusion, old fonts, no ISBN (pre-1970 books), multi-volume sets.
- **Cognition (Valuation):** Map extracted metadata → estimated market value (realized sold prices preferred over listed).
  - Constraints: No public high-fidelity sold-price API for eBay (findCompletedItems deprecated; Marketplace Insights restricted). Amazon PA API approval-gated. AbeBooks scraping fragile.
  - Solution: Hybrid — ISBN → canonical metadata (Google Books), then multi-source price signals (current offers + scraped sold proxies) + user-configurable threshold logic. Flag high-variance/rare editions for manual review.
- **Actuation:** Discreet feedback (haptic patterns) + persistent logging (photo + metadata + valuation + timestamp + location optional) for later review/batching listings.
- **Discretion Layer:** Zero or minimal phone screen interaction. External BLE trigger + optional custom hardware (camera + vibrator on device).

### Non-Functional
- Cross-platform: Android + iOS (Flutter).
- Privacy: Prefer on-device ML (Google ML Kit). Images processed locally where possible; only metadata/ISBN sent to lookup services.
- Performance: < 3-5s end-to-end per book for flow state.
- Offline graceful: Cache recent lookups, basic OCR always works.
- Legal/ToS: Document scraping risks; prefer APIs; rate-limit aggressively; provide proxy backend option.

---

## 2. System Architecture

### Layers (Data Flow)
1. **Acquisition Layer**
   - Phone camera (MVP) or external wireless camera module.
   - Trigger: App button / BLE HID shutter / physical button on custom device.
   - Multi-capture: Optional burst or guided (cover → spine → back) for better OCR/condition.

2. **Perception Layer (On-Device)**
   - Image preprocessing: Auto-rotate/deskew (OpenCV or PIL equiv in Dart), contrast enhance, region proposals (cover vs spine).
   - Barcode/ISBN detection (ML Kit).
   - OCR Text Recognition v2 (ML Kit) — prioritized regions + full image fallback. Post-process with regex for ISBN, years, "First Edition", "Signed", publisher names.
   - Cover type classifier: Heuristic (spine width proxy if multi-frame or known book sizes; simple CNN later) or user confirm.
   - Condition signals: Rudimentary (yellowing via HSV, edge density for tears/wear, text clarity). High uncertainty → "Inspect manually" flag. Future: Fine-tuned vision transformer or CLIP embedding similarity to graded examples.

3. **Cognition / Valuation Layer**
   - Metadata normalization: ISBN lookup → Google Books API (free, robust for editions).
   - Price aggregation engine:
     - Primary signals: Recent sold comps (eBay scraped or restricted API).
     - Secondary: Current lowest/highest listed (AbeBooks, Amazon, Etsy via scrape or API).
     - Tertiary: Buyback aggregator (BookScouter-like) as floor price.
     - Output: {median_sold_est, range_low_high, num_comps, confidence, notes (e.g. "1st ed detected — premium") }
   - Decision engine: User-configurable rules → "Good" (3 short haptics) vs "Pass" (1 long). E.g.:
     - If median_est > $25 AND condition_conf > 0.6 → Good (adjustable).
     - Or simple presence of rare signals.
   - Logging: Local SQLite/Hive DB. Export CSV/JSON for listing tools.

4. **Actuation & Feedback Layer**
   - Haptic patterns via phone vibrator (precise timing via platform channels or vibration package).
   - Optional: BLE command to external device vibrator.
   - Visual (optional, for non-discreet mode): Subtle overlay or notification.
   - History review screen: List of scanned books with photos, values, export.

5. **Hardware Extension Layer (Phase 4)**
   - Custom device: ESP32-S3 or nRF52840 + OV2640/OV5640 camera + button + vibration motor + LiPo.
   - Comms: BLE (low power for trigger + command) + optional WiFi for image push (faster JPEG transfer).
   - Protocol: Simple GATT services — Button press notify → phone processes → write to "haptic" characteristic (pattern enum: 0=pass, 1=good).
   - Power: Small form factor for pocket/clip/bin mount. ~2-4h active use.

### Tech Stack
- **Mobile:** Flutter 3.22+ (Dart). Reasons: Mature camera + ML Kit plugins, single codebase for iOS/Android, excellent BLE (flutter_blue_plus or reactive_ble), built-in haptics extensibility, performant for on-device CV, hot reload for rapid iteration.
  - Key packages: `camera`, `google_ml_kit` (text + barcode), `flutter_blue_plus`, `sqflite` or `hive`, `http`, `path_provider`, vibration/haptic via `flutter_vibration` or custom.
- **Backend (recommended for Phase 2+):** FastAPI (Python) or Express. Handles rate-limited scraping, caching (Redis), Google Books proxy, aggregation logic. Deploy to Fly.io / Render / VPS (~$5/mo). Mobile calls it; never direct scrape from device (CORS, ToS, IP bans).
- **CV Prototyping:** Python + Pillow + pytesseract + numpy (this sandbox has them). Validate heuristics before porting to Dart/Flutter.
- **Hardware:** ESP-IDF or Arduino-ESP32 core. MicroPython for faster dev if performance allows.
- **Data Model (simplified):**
  ```json
  {
    "scan_id": "uuid",
    "timestamp": "ISO",
    "image_paths": ["cover.jpg", "spine.jpg"],
    "extracted": {
      "isbn": "978-... or null",
      "title": "...",
      "author": "...",
      "publisher": "...",
      "year": 1967,
      "edition": "First Edition" | null,
      "cover_type": "hardcover" | "trade_pb" | "mass_market" | "unknown",
      "condition_signals": {"yellowing": 0.2, "wear_score": 0.4, "notes": "..."},
      "ocr_confidence": 0.85
    },
    "valuation": {
      "median_est_usd": 42.50,
      "range": [28, 65],
      "comps_count": 7,
      "source_notes": "eBay sold proxy + Abe listed",
      "rare_flags": ["possible_first_edition"]
    },
    "decision": "good" | "pass",
    "thrift_price_paid": null | 3.50  // user optional input
  }
  ```

---

## 3. Implementation Phases & Roadmap

**Phase 0 (Now — this interaction):** Full design + Python prototype for perception/cognition core (testable locally with your thrift photos). Flutter skeletons.

**Phase 1 (1-2 weeks):** Flutter MVP — Phone camera capture on button press (or volume key), ML Kit OCR + barcode, Google Books lookup, mock valuation + phone haptic patterns, local history. Test in thrift store with low stakes.

**Phase 2 (2-4 weeks):** Backend price engine. Implement careful eBay sold scraping (or note limitation + use listed as proxy + user education). Add AbeBooks/Amazon current price. Caching, logging. App calls backend.

**Phase 3:** Polish — Multi-frame capture guidance, better condition heuristics or simple TFLite model, settings for thresholds, export to CSV for eBay lister, dark mode, battery optimization (background processing limited).

**Phase 4 (Hardware):** Design/build wireless button camera + haptic puck. BLE protocol spec. Firmware. App support for external trigger + remote haptic. 3D printable case optional.

**Phase 5 (Advanced):** On-device small vision model for cover/condition (TensorFlow Lite). Integration with listing automation (your ig-automator style or eBay API). UAP-adjacent? No, but metamaterial dust jacket jokes optional.

---

## 4. Key Challenges & Mitigations (Truth-Seeking)

- **eBay Sold Data Access:** API deprecated/restricted. Mitigation: (a) Scrape eBay "Sold" listings pages with heavy throttling + rotating UA/proxies (your backend only; legal gray area — document as "research tool for personal use", respect robots.txt rate). (b) Use as "market signal" not gospel; show "est. from recent comps" with low confidence if few. (c) For rare books, one good comp > average. (d) Alternative signals: AbeBooks "sold history" if visible, or vialibri/ other meta-search.
- **Condition Grading:** Highly subjective/expert. App cannot replace human inspection for $100+ books. Mitigation: Strong "manual review recommended" for high est. value or detected rare signals. Provide confidence scores. Future: Train on public graded book image datasets (if exist) or your own labeled thrift finds.
- **OCR Accuracy on Old Books:** Variable fonts, foxing, faded ink. Mitigation: Multi-region OCR (spine priority for title/author, back for ISBN), confidence thresholding, fuzzy matching to Google Books, user edit/confirm UI (quick thumb).
- **Edition Matching:** "First Edition" stated vs. actual (points, issue). OCR can catch stated; true verification needs expert or points check (hard in bin). Flag as "stated 1st — verify".
- **Attention/Detection:** External hardware solves best. Phone-only: Use "always listening" volume-down long-press as trigger (no screen wake if possible), process in isolate, haptic only.
- **Power/Heat:** Continuous camera bad. Triggered capture only.
- **Scalability/Legal:** If you open source or share, add disclaimers. For personal use: Fine.

---

## 5. Python Prototype (Core Logic — Test Here)

See `python/book_scanner_prototype.py`. Implements:
- Image load + basic preprocess.
- Tesseract OCR with custom config for books.
- Simple regex extraction for ISBN, year, edition keywords.
- Heuristic cover/condition stubs (extend with your labeled data).
- Mock price aggregator (replace with real backend calls).
- Decision + "haptic" simulation (print patterns).

Run with your photos: `python book_scanner_prototype.py /path/to/book_cover.jpg`

---

## 6. Flutter Code Skeletons

See `flutter/` directory structure below. Key files to create in a new Flutter project (`flutter create book_hunter`):

- `pubspec.yaml` additions.
- `lib/main.dart`
- `lib/screens/camera_scan_screen.dart` (core)
- `lib/services/ml_vision_service.dart` (ML Kit wrapper)
- `lib/services/valuation_service.dart` (http to backend or mock)
- `lib/services/haptic_service.dart`
- `lib/services/ble_service.dart` (for Phase 3+)
- `lib/models/scan_result.dart`

**Haptic Patterns (example):**
```dart
// 3 short bursts = good
Future<void> goodHaptic() async {
  for (int i = 0; i < 3; i++) {
    await HapticFeedback.vibrate(); // or precise duration via platform channel
    await Future.delayed(const Duration(milliseconds: 120));
  }
}
// 1 long = pass
Future<void> passHaptic() async {
  // Longer vibration or specific pattern
}
```

For precise patterns on iOS/Android, use `vibration` package or implement `MethodChannel` to native vibrator APIs (Android: VibrationEffect.createWaveform; iOS: CoreHaptics or AudioServicesPlaySystemSound with kSystemSoundID_Vibrate variants).

---

## 7. Wireless Button Camera Hardware Spec (Phase 4 Sketch)

**Minimal Viable Device:**
- MCU: ESP32-S3 (dual core, enough RAM for JPEG, BLE 5 + WiFi)
- Camera: OV2640 (cheap, 2MP) or better OV5640 if focus needed. Mount with wide angle or fixed focus tuned to ~20-40cm bin distance.
- Trigger: Tactile button (momentary) + optional capacitive for "hover detect".
- Feedback: Small ERM vibration motor (or LRA for better haptics) driven by MOSFET or DRV2605 driver.
- Power: 500-1000mAh LiPo + TP4056 charger + boost if needed. Target < 50mA active.
- Enclosure: 3D print or project box, clip or lanyard. Camera lens exposed, button accessible by thumb while "browsing" bins.
- Firmware flow:
  1. On boot: BLE advertise as "BookHunterCam-XXXX", WiFi AP optional fallback.
  2. Phone pairs, subscribes to button characteristic.
  3. Button ISR → capture JPEG (QVGA or VGA for speed/bandwidth) → if BLE only: chunked notify (slow ~1-2s); if WiFi: HTTP POST or WebSocket push to phone IP.
  4. Phone processes → writes to haptic characteristic (byte: 0x01=good 3short, 0x00=pass long).
  5. Device: On write, play vibration pattern via timer or library.
- Power optimization: Deep sleep between, wake on button or BLE.
- Cost: ~$15-25 BOM for prototype.

**Protocol (simple GATT):**
- Service: 0xB00K (custom 128-bit or short)
- Char Button Press: Notify (uint8 count or timestamp)
- Char Haptic Command: Write (uint8 pattern_id)
- Optional: Char Battery Level, Image Transfer (if large, use larger MTU or L2CAP CoC)

Test with nRF Connect app first.

---

## 8. Next Immediate Actions for You

1. Set up Flutter dev environment (Android Studio + Xcode or VS Code + emulators/simulators). Test on physical device (better haptics/camera).
2. `flutter create book_hunter_app` then overlay the skeletons from `flutter/` here.
3. Test Python prototype on 5-10 real thrift book photos (varying age/condition). Tune OCR config, add your regex for common publishers.
4. Decide on backend: Start with mock, then implement FastAPI skeleton (I can provide in next iteration).
5. For eBay scraping: Research current "sold listings" HTML structure (it changes); use `requests` + `beautifulsoup4` + `fake-useragent`. Add `time.sleep(random.uniform(1.5, 3.5))` and respect eBay ToS. Consider legal entity or personal use only.
6. Hardware: Order ESP32-CAM dev board + button + vibe motor + level shifter if needed. Prototype firmware with Arduino IDE first.

This design maximizes truth density: explicit assumptions (e.g., scraping as proxy), clear separation of concerns, extensible without bloat. Each layer can be upgraded independently (e.g., swap mock valuation for real backend without touching camera code).

Files generated in this session:
- `python/book_scanner_prototype.py` — runnable core logic.
- `flutter/pubspec.yaml` (additions)
- `flutter/lib/main.dart`
- `flutter/lib/models/scan_result.dart`
- `flutter/lib/services/ml_vision_service.dart`
- `flutter/lib/services/haptic_service.dart`
- `flutter/lib/screens/camera_scan_screen.dart` (partial)

Run `tree` or `ls` in artifacts to see. I can expand any file or add backend code on request.

This gives you a runnable foundation and clear path to the discreet wireless version. The epistemic goal: You own the model — understand every constraint, trade-off, and extension point.