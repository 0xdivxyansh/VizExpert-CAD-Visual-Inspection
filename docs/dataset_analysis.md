# Dataset Analysis Report — VizExpert

## 1. Dataset Inventory & File Organization

All 11 original dataset files were located in the local workspace and preserved unmodified, with organized working copies placed under `data/assembly_1/` and `data/assembly_2/` (kept locally and excluded from public Git tracking).

### Assembly 1 (`data/assembly_1/`)

| File | Role | Resolution (W × H) | Channels / Dtype | Size (bytes) |
| :--- | :--- | :--- | :--- | ---: |
| `FG_00.png` | CAD foreground render | 4032 × 3024 | 4 (BGRA, `uint8`, alpha=255) | 4,756,494 |
| `BG_00.png` | Real assembly photo (complete reference) | 4032 × 3024 | 4 (BGRA, `uint8`) | 6,317,610 |
| `Mask_00_00.bmp` | CAD component stencil mask | 4032 × 3024 | 3 (BGR, `uint8`) | 48,771,126 |
| `0000.json` | Component-to-stencil mapping | — | JSON (top key: `Mask_00_00.bmp`, 32 entries) | 2,832 |
| `BG_00_TestImage.png` | Defective real test image 1 | 4032 × 3024 | 4 (BGRA, `uint8`) | 5,424,269 |
| `BG_00_TestImage2.png` | Defective/modified real test image 2 | 4032 × 3024 | 4 (BGRA, `uint8`) | 5,512,418 |
| `BG_00_TestImage3.png` | Defective/damaged real test image 3 | 4032 × 3024 | 4 (BGRA, `uint8`) | 7,236,647 |

### Assembly 2 (`data/assembly_2/`)

| File | Role | Resolution (W × H) | Channels / Dtype | Size (bytes) |
| :--- | :--- | :--- | :--- | ---: |
| `FG_00.png` | CAD foreground render | 2902 × 2176 | 4 (BGRA, `uint8`, alpha=255) | 2,854,266 |
| `BG_00.png` | Real assembly photo (2 upper fasteners absent) | 2902 × 2176 | 4 (BGRA, `uint8`) | 5,790,228 |
| `Mask_00_00.bmp` | CAD component stencil mask | 2902 × 2176 | 3 (BGR, `uint8`) | 25,259,062 |
| `0000.json` | Component-to-stencil mapping | — | JSON (top key: `0000_00.bmp`, 32 entries) | 2,505 |

> **Important Schema & Filename Discrepancy:** In Assembly 2, `0000.json` uses the top-level JSON key `"0000_00.bmp"` rather than the actual mask filename `"Mask_00_00.bmp"`. The inspection parser must associate the uploaded/bundled mask with the JSON component list regardless of key-name mismatch (while validating stencil ID overlap).

---

## 2. Mask Encoding & Channel Verification

Programmatic inspection of `Mask_00_00.bmp` in OpenCV BGR order confirmed:

- **Assembly 1 (`Mask_00_00.bmp`, 4032 × 3024 × 3):**
  - Channel B (`[:, :, 0]`): 1 unique value `[0]`
  - Channel G (`[:, :, 1]`): 1 unique value `[0]`
  - Channel R (`[:, :, 2]`): 30 unique values `[0, 1..28, 32]` (0 = background covering 76.08% / 9,276,427 px; 29 non-zero IDs matching 29/32 JSON `StencilValue` entries)
- **Assembly 2 (`Mask_00_00.bmp`, 2902 × 2176 × 3):**
  - Channel B (`[:, :, 0]`): 1 unique value `[0]`
  - Channel G (`[:, :, 1]`): 1 unique value `[0]`
  - Channel R (`[:, :, 2]`): 23 unique values `[0, 2, 4, 5, 7, 8, 9, 11, 14, 15, 16, 17, 19, 21, 22, 23, 24, 25, 28, 29, 30, 31, 32]` (0 = background covering 63.70% / 4,022,494 px; 22 non-zero IDs matching 22/32 JSON `StencilValue` entries)

**Engineering Consequence:** Naive grayscale conversion (`cv2.IMREAD_GRAYSCALE`) scales the Red channel by `0.299`, destroying integer stencil IDs. The mask parser must extract the active stencil channel directly (`mask[:, :, 2]` in BGR, with dynamic verification against JSON `StencilValue` ranges).

---

## 3. Occlusion & Sub-Pixel Stencil Sliver Discovery

Connected-component and distance-transform analysis revealed a critical renderer artifact: several occluded internal/rear components have non-zero stencil pixels solely due to 1–2 px z-buffer/silhouette edge bleeding along foreground edges.

For example:
- In **Assembly 1**, `side_cover` (`SV=1`) has 4,333 px fragmented into **925 disconnected 1-px slivers** across the box (`max_reg=181 px`, interior distance-transform core = 0 px), and `slanted_plate` (`SV=3`) has 358 px in 262 fragments (`max_reg=12 px`).
- In **Assembly 2**, `Small_Washer_2` (`SV=8`) has 1,513 px fragmented into **263 slivers** spanning `1839 × 1324 px` (`max_reg=30 px`), and `Bolts_M10_4` (`SV=16`) has 1,746 px in **366 slivers**.

Filtering out disconnected sub-pixel slivers (retaining connected regions with `area >= 150 px` and max Euclidean distance-transform radius `>= 3.0 px`) cleanly separates truly **visible & inspectable** components from **occluded / non-visible** components (`NOT_VISIBLE`):

### Assembly 1 — Component Visibility Breakdown (32 JSON entries)

- **Inspectable Visible Components (14):**
  - Structural: `box` (`SV=2`, 2,672,169 px)
  - Large washers: `large_washer_5` (`SV=6`, 13,905 px), `large_washer_4` (`SV=7`, 25,289 px), `large_washer_3` (`SV=8`, 12,537 px), `large_washer_2` (`SV=9`, 17,071 px), `large_washer_1` (`SV=10`, 23,418 px)
  - Front hex nuts: `hex nut ...1.019` (`SV=22`, 20,258 px), `hex nut ...1.020` (`SV=23`, 24,811 px), `hex nut ...1.021` (`SV=24`, 30,683 px), `hex nut ...1.017` (`SV=25`, 31,493 px), `hex nut ...1.018` (`SV=26`, 20,102 px)
  - Inner/side fasteners visible in view: `M8_nuts_3` (`SV=16`, 6,480 px), `hex nut ...1.003` (`SV=27`, 3,107 px), `hex nut ...1.028` (`SV=32`, 5,565 px)
- **Not Visible / Occluded Only (18):**
  - 3 completely absent from mask (`area = 0`): `SV=29`, `SV=30`, `SV=31`
  - 15 sub-pixel occlusion slivers only (`core = 0`): `SV=1`, `3`, `4`, `5`, `11`, `12`, `13`, `14`, `15`, `17`, `18`, `19`, `20`, `21`, `28`

### Assembly 2 — Component Visibility Breakdown (32 JSON entries)

- **Inspectable Visible Components (8):**
  - Structural: `Side cover-1` (`SV=2`, 543,870 px), `Box` (`SV=32`, 1,683,406 px)
  - Front mounting plate bolts: `Bolts_M8_4` (`SV=28`, 11,900 px), `Bolts_M8_3` (`SV=29`, 11,580 px), `Bolts_M8_2` (`SV=30`, 12,172 px), `Bolts_M8_1` (`SV=31`, 12,333 px)
  - Left-side protruding bolts: `Bolts_M10_5` (`SV=15`, 4,079 px), `Bolts_M10_1` (`SV=19`, 4,715 px)
- **Not Visible / Occluded Only (24):**
  - 10 completely absent from mask (`area = 0`): `SV=1`, `3`, `6`, `10`, `12`, `13`, `18`, `20`, `26`, `27`
  - 14 sub-pixel occlusion slivers only (`core = 0`): `SV=4`, `5`, `7`, `8`, `9`, `11`, `14`, `16`, `17`, `21`, `22`, `23`, `24`, `25`

### Annotated Mask Visualizations (Generated Locally)

- Assembly 1: `docs/assets/assembly_1_annotated_mask.png` (local-only, excluded from public Git)
- Assembly 2: `docs/assets/assembly_2_annotated_mask.png` (local-only, excluded from public Git)

---

## 4. CAD vs. Real Domain Characteristics & Alignment

1. **Photometric & Background Gap:**
   - Assembly 1 `FG_00.png` has mean BGR `[13.7, 12.1, 7.1]` against a pure black `[0, 0, 0]` background, whereas `BG_00.png` has mean BGR `[133.9, 147.8, 152.6]` against a textured patterned cloth background.
   - Assembly 2 `FG_00.png` has mean BGR `[30.4, 27.1, 24.9]` (color-coded CAD: blue box, magenta cover, yellow bolts) against black, whereas `BG_00.png` has mean BGR `[112.0, 123.6, 141.4]` (painted gray metal) against a room wall and patterned cushion.
   - Because of this domain shift and cluttered background, naive full-image SIFT matching between `FG_00.png` and `BG_00.png` fails (only 5 RANSAC inliers in Assembly 1, producing degenerate warps).
2. **Camera Viewpoint Alignment:**
   - Both datasets are already rendered from the approximate camera pose of `BG_00.png`:
     - Assembly 1 residual shift measured by masked ECC / edge alignment: `~1.5–3.5 px`.
     - Assembly 2 residual shift measured by chamfer edge alignment on CAD foreground edges: `(-2, +9) px` (mean edge distance `5.21 px`).
   - Masked structural edge chamfer registration (restricted to the CAD foreground mask) accurately refines alignment without being pulled by cluttered real backgrounds.

---

## 5. Observed Characteristics of Test Images

### Assembly 1 Test Suite
- **`BG_00.png`:** Complete reference assembly; all 14 inspectable components present (`SV=2, 6..10, 16, 22..27, 32`).
- **`BG_00_TestImage.png`:** Mean absolute difference vs `BG_00.png` is `0.20` overall, localized to the top-right fastener (`SV=24 hex nut ...1.021` and `SV=10 large_washer_1`), which are completely absent (`core_edge_density ~ 0.000`, `ring_edge_recall = 0.00`, `core_std = 0.2–1.0`).
- **`BG_00_TestImage2.png`:** Top-right fastener (`SV=24` and `SV=10`) is **present** (`ring_edge_recall = 0.69–0.75`, `core_grad = 12.9–28.9`), but rotated/slightly shifted relative to `BG_00.png` (`NCC = 0.22–0.67` vs `1.00` on unchanged fasteners).
- **`BG_00_TestImage3.png`:** Top-left hex nut (`SV=25 hex nut ...1.017`) and adjacent `SV=7 large_washer_4` are **present**, with visible surface damage/obscuration over the bolt head core (`NCC = 0.29` vs `BG_00.png`, core gradient dropped from `34.8` to `16.7`, while outer boundary edge recall remains `0.49`).

### Assembly 2 Real Image
- **`BG_00.png`:** Compared with `FG_00.png` CAD reference, the two lower M8 bolts (`SV=28 Bolts_M8_4`, `SV=29 Bolts_M8_3`) and two left-side M10 bolts (`SV=15 Bolts_M10_5`, `SV=19 Bolts_M10_1`) are **present** (`edge_recall = 0.81–0.89`, `core50_edge = 0.064–0.249`), whereas the two upper M8 mounting bolts (`SV=30 Bolts_M8_2`, `SV=31 Bolts_M8_1`) are **absent**, leaving empty circular mounting holes (`edge_recall = 0.33–0.54`, `core50_edge = 0.000–0.039`, flat uniform gray hole centers with `core50_std = 2.4–11.3`).
