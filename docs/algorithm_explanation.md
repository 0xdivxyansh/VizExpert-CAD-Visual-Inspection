# Computer Vision Algorithm Explanation

## 1. Why Hybrid Classical Computer Vision?

Only **5 real/test photographs** across **2 assemblies** are provided (`BG_00.png`, `BG_00_TestImage.png`, `BG_00_TestImage2.png`, `BG_00_TestImage3.png` for Assembly 1; `BG_00.png` for Assembly 2). Deep object detectors or learned segmentation networks require hundreds to thousands of labelled samples per assembly variant and fail silently under domain shift. By contrast, a hybrid geometric + structural CV pipeline grounded in exact CAD stencil masks is:
- **Zero-shot** on new CAD assemblies (requires only `FG_00`, `Mask_00_00`, and `0000.json`).
- **Fully explainable** via boundary edge recall, interior relief, and alignment diagnostics.
- **Honest under uncertainty** (`UNCERTAIN` when registration degrades, `NOT_VISIBLE` when occluded).

---

## 2. Pipeline Stages (A–H)

1. **Stage A — Validation (`preprocessing.py`, `mask_parser.py`):** Verifies image decodability, dimension equality across CAD/Real/Mask, JSON syntax, unique integer `StencilValue` IDs, and channel alignment. Associates mismatched JSON mask keys (e.g., `"0000_00.bmp"` vs `"Mask_00_00.bmp"` in Assembly 2) with explicit warnings.
2. **Stage B — Non-Destructive Preprocessing (`preprocessing.py`):** Preserves raw BGR inputs separately; computes grayscale, light Gaussian smoothing (`3×3`, \(\sigma=0.75\)), CLAHE-normalized luminance, Canny edges (`40, 120`), and Sobel gradient magnitude.
3. **Stage C — CAD Mask Processing (`component_extraction.py`):** Extracts the Red stencil channel (`mask[:, :, 2]`), then filters out 1–2 px z-buffer silhouette slivers using connected-component area (`>= 200 px` configurable) and Euclidean distance-transform core thickness (`>= 3.0 px`). Components failing this check are marked `NOT_VISIBLE`.
4. **Stage D — Structural Edge Chamfer Registration (`registration.py`):** Combines stencil boundary gradients with smoothed CAD edges inside large structural parts (`>= 50,000 px`), excluding cluttered real backgrounds and small potentially-missing fasteners. Performs coarse-to-fine distance-transform chamfer minimization (plus optional manual anchor homography or masked SIFT+RANSAC fallback). Low quality (`< threshold`) degrades inspectable decisions to `UNCERTAIN`.
5. **Stage E — Multi-Cue Feature Extraction (`feature_extraction.py`):** Computes:
   - `ring_edge_recall`: fraction of CAD boundary edges matched within tolerance on the real image.
   - `core50_edge_density`: edge density in the inner 45% distance-transform core (distinguishes protruding 3D fasteners from blank plates and empty circular mounting holes).
   - `core_grad_mean`, `core_std`, `local_contrast`, and `grad_orientation_corr`.
   - In **Mode 2 (Reference-Assisted)**, aligns the test photo to the defect-free real reference via SIFT+RANSAC and adds `ref_ncc`, `ref_ssim`, and `ref_grad_ratio`.
6. **Stage F — Decision Engine (`presence_detection.py`):** Separates presence (`PRESENT` / `ABSENT` / `UNCERTAIN` / `NOT_VISIBLE`) from appearance/geometric anomalies (`POSSIBLE_DAMAGE`, `POSSIBLE_MISALIGNMENT`, `POSSIBLE_ORIENTATION_DEVIATION`, `POSSIBLE_SIZE_DEVIATION`). Emits uncalibrated similarity/evidence scores `[0, 1]` and overall `PASS` / `REVIEW` / `FAIL`.
7. **Stage G–H — Visualization & Structured Outputs (`visualization.py`, `pipeline.py`):** Generates annotated CAD/Real images, component crops, vector contours, and single-view-scoped summaries.

---

## 3. Future Deep Learning Integration Path

Once production runs accumulate labelled inspection crops (thousands of verified `PRESENT`, `ABSENT`, `DAMAGED`, and `CROSS_THREADED` instances), a lightweight ROI classifier (e.g., ConvNeXt-Tiny or DINOv2 linear/LoRA head) or CAD-guided SAM2 mask refiner can be plugged into Stage E alongside classical edge/chamfer checks—using the classical geometric alignment as a deterministic prior and safety guardrail.
