# Advanced Geometric Inspection & Metrology Architecture (Problem Statement 2)

## 1. Why Uncalibrated Photographs Cannot Yield Millimetre Dimensions

Standard photographs exhibit unknown focal length, lens radial/tangential distortion, unknown camera-to-part standoff distance \(Z\), and perspective foreshortening. Without camera intrinsic calibration and a metric scale reference, pixel displacements \(\Delta u, \Delta v\) cannot be converted reliably into physical millimetres (\(\text{mm}\)). Accordingly, VizExpert v1.0 reports experimental 2D deviations strictly in **pixels (px)** and **relative percentages (%)**, while defining the production metrology architecture below.

---

## 2. Proposed Production Inspection Cell Architecture

```mermaid
flowchart TD
  CAM["Industrial Global-Shutter Cameras + Telecentric/Low-Distortion Optics"] --> CAL["Intrinsic (K, dist) + Extrinsic ([R|t]) Calibration"]
  LIGHT["Diffused Dome / Coaxial Polarized LED Illumination"] --> CAM
  DEPTH["Structured-Light 3D Scanner / RGB-D Sensor"] --> PC["Real Point Cloud P_real"]
  CAD["3D CAD Assembly (STEP/IGES)"] --> MESH["Sampled CAD Cloud P_cad + Nominal GD&T Datums"]
  CAL --> REG3D["Coarse FPFH + Point-to-Plane ICP Registration"]
  PC --> REG3D
  MESH --> REG3D
  REG3D --> SEG["Component-Level 2D/3D Segmentation"]
  SEG --> MEAS["Metric Geometry Extraction (ΔX, ΔY, ΔZ, W, H, Ø, θ)"]
  MEAS --> TOL["GD&T Engineering Tolerance Evaluator (PASS / REVIEW / FAIL)"]
```

---

## 3. Calibration Workflow

1. **Intrinsic Camera Calibration (Offline):** Capture 15–25 views of a precision ChArUco or ceramic checkerboard target across the full field of view; solve Zhang's method (`cv2.calibrateCamera`) for camera matrix \(K\) and distortion vector \((k_1, k_2, p_1, p_2, k_3)\), targeting RMS reprojection error \(< 0.25\text{ px}\).
2. **Lens Undistortion:** Rectify every captured inspection frame using `cv2.initUndistortRectifyMap` before any geometric measurement.
3. **Extrinsic & Metric Scale Calibration:** Mount fixed AprilTag/ChArUco fiducial markers on the assembly fixture datum plane. Solving PnP (`cv2.solvePnPRansac`) recovers rigid pose \([R \mid t]\) in fixture coordinates (mm) on every cycle, compensating for fixture/camera thermal drift.

---

## 4. Multi-View & 3D Depth Inspection

- **Multi-View Station Design:** Combine an overhead camera with 45° oblique stations so fasteners hidden in a single view (`NOT_VISIBLE`, such as rear nuts or slanted plates) are observed and verified.
- **3D Point Cloud Registration:** Sample the CAD B-Rep/STL into a dense point cloud \(P_{\text{cad}}\), align coarsely to \(P_{\text{real}}\) using Fast Point Feature Histograms (FPFH) + RANSAC, and refine with Point-to-Plane Iterative Closest Point (ICP).
- **Z-Height & Seating Verification:** Measure perpendicular signed distance between the mounting plate plane and each fastener head plane to detect unseated, cross-threaded, or wrong-length bolts that look identical in 2D top-down views.

---

## 5. Component-Level Geometric Measurement Methods

| Measurement | 2D Experimental (Implemented) | 3D/Calibrated Production (Proposed) |
| :--- | :--- | :--- |
| **X, Y Position** | Gradient-template peak shift `(dx_px, dy_px)` within projected mask ROI | Centroid of fitted circle/hexagon in undistorted fixture plane `(ΔX, ΔY mm)` |
| **Z Position** | Unavailable (monocular 2D input) | Median plane-to-plane height offset from ICP-aligned depth cloud `(ΔZ mm)` |
| **Width & Height** | 2nd–98th percentile observed edge span vs CAD bbox `(%)` | Minimum oriented bounding box in calibrated metric coordinates `(mm)` |
| **Diameter** | Not reported as physical diameter | Sub-pixel edge extraction + algebraic/Taubin circle or ellipse fit `(Ø mm)` |
| **Orientation Angle** | Double-angle Sobel gradient mean `(0–180°)` | 6-fold symmetric hexagon edge fitting / 3D CAD local-frame ICP `(Roll, Pitch, Yaw °)` |
| **Shape Deviation** | Boundary chamfer recall & core relief | Symmetric Hausdorff / point-to-mesh RMS surface deviation `(mm)` |

---

## 6. Recommended Production Hardware & Deployment Strategy

- **Cameras:** 2–4× 5 MP–12 MP Sony IMX250/IMX253 global-shutter monochrome or RGB GigE Vision cameras with 16–25 mm C-mount lenses (< 0.2% distortion).
- **3D Sensor (optional for Z-seating):** Structured-light industrial projector/stereo bar (0.05 mm Z-repeatability at 500 mm working distance).
- **Lighting:** Coaxial + low-angle darkfield ring LEDs with linear polarizers to eliminate metallic specular glare.
- **Rollout Phases:** (1) Shadow-mode 2D presence logging alongside manual QA; (2) Calibrated fixture + fiducial 2D metrology; (3) Multi-view + structured-light 3D ICP rollout with PLC pass/reject interlock.
