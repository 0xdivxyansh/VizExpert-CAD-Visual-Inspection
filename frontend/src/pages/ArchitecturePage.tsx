import { CheckCircle2, Clock, Compass, Cpu, Layers, Ruler, ScanLine } from 'lucide-react';

const IMPLEMENTED_STAGES = [
  { step: 'Stage A–C', title: 'Stencil Channel Parsing & Sliver Filtering', detail: 'Extracts BGR Red-channel stencil IDs, validates JSON association even on filename mismatch, and removes 1-2px z-buffer occlusion slivers.' },
  { step: 'Stage D', title: 'Structural Edge Chamfer Registration', detail: 'Coarse-to-fine distance-transform alignment masked to structural CAD boundaries, plus optional manual anchor points and SIFT+RANSAC fallback.' },
  { step: 'Stage E–F', title: 'Dual-Mode Hybrid Evidence & Decision Engine', detail: 'Evaluates boundary recall, radial interior core edges, Sobel gradient relief, and optional real-reference NCC/SSIM to emit PRESENT, ABSENT, UNCERTAIN, or NOT_VISIBLE.' },
  { step: 'Exp. 2D', title: 'Uncalibrated 2D Pixel Geometry', detail: 'Estimates gradient-template shift (dx, dy in px), relative bounding span delta (%), and axial orientation delta (°) strictly in pixel space.' },
];

const PROPOSED_ARCHITECTURE = [
  {
    icon: ScanLine,
    title: '1. Industrial Imaging & Controlled Lighting',
    points: [
      'Global-shutter industrial CMOS cameras (5–12 MP) with fixed focal length C-mount low-distortion lenses (< 0.2% TV distortion).',
      'Coaxial / dome diffused LED illumination + polarized filters to suppress metallic specular glare on machined fasteners.',
      'Rigid multi-view inspection cell (top + 45° oblique stations) so hidden rear/side fasteners become inspectable.',
    ],
  },
  {
    icon: Compass,
    title: '2. Intrinsic, Extrinsic & Scale Calibration',
    points: [
      'Intrinsic matrix K and radial/tangential distortion coefficients (k1, k2, p1, p2, k3) via Zhang checkerboard calibration (reprojection error < 0.25 px).',
      'Extrinsic camera-to-fixture pose [R | t] via AprilTag / ChArUco fiducial targets mounted on the inspection fixture.',
      'Known datum scale transfer converts calibrated metric plane coordinates (X, Y mm) rather than uncalibrated pixels.',
    ],
  },
  {
    icon: Layers,
    title: '3. 3D Depth & Point Cloud Registration',
    points: [
      'Structured-light 3D scanner or stereo/ToF depth sensor captures dense metric point cloud P_real.',
      'Sample CAD STL/STEP mesh into reference cloud P_cad; perform coarse RANSAC FPFH alignment followed by Point-to-Plane ICP.',
      'Enables Z-height standoff measurement (bolt seating height, cross-threaded or unseated fasteners) and true 6-DoF pose.',
    ],
  },
  {
    icon: Ruler,
    title: '4. Component Metrology & Tolerance Engine',
    points: [
      'X, Y, Z center displacement (mm) measured between ICP-transformed CAD datum and fitted real cylinder/hexagon primitives.',
      'Width, height, and pitch-circle diameter (mm) via sub-pixel Canny + least-squares circle/ellipse & hexagon fitting.',
      'Orientation angle (deg) via oriented bounding box / hex symmetry fitting, checked against GD&T engineering tolerances.',
    ],
  },
];

export function ArchitecturePage() {
  return (
    <div className="space-y-5">
      {/* Scope Banner */}
      <div className="rounded border border-[#245B78]/30 bg-white p-4">
        <div className="flex items-start gap-3">
          <Cpu className="mt-0.5 h-5 w-5 shrink-0 text-[#245B78]" aria-hidden="true" />
          <div>
            <h2 className="text-sm font-semibold text-[#172532]">
              Problem Statement 2 — Production Metrology & Geometric Inspection Architecture
            </h2>
            <p className="mt-1 text-xs leading-relaxed text-[#475569]">
              VizExpert strictly separates <strong>implemented baseline capabilities</strong> (working 2D CAD-to-real presence
              inspection and experimental pixel-space deviation estimates) from <strong>proposed calibrated metrology
              extensions</strong> required for physical millimetre (mm) tolerances and 3D pose verification.
            </p>
          </div>
        </div>
      </div>

      {/* Implemented vs Proposed Flow Diagram */}
      <div className="rounded border border-[#DCE3E9] bg-white p-4">
        <h3 className="text-sm font-semibold text-[#172532]">Implemented Pipeline vs. Proposed Calibrated 3D Metrology</h3>
        <div className="mt-3 grid grid-cols-1 gap-3 md:grid-cols-2">
          <div className="rounded border border-[#15803D]/25 bg-[#15803D]/5 p-3.5">
            <div className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wide text-[#15803D]">
              <CheckCircle2 className="h-4 w-4" aria-hidden="true" /> Implemented in VizExpert v1.0
            </div>
            <div className="mt-3 space-y-2.5">
              {IMPLEMENTED_STAGES.map((s) => (
                <div key={s.step} className="rounded border border-[#DCE3E9] bg-white p-2.5 text-xs">
                  <div className="font-semibold text-[#172532]">
                    <span className="font-mono text-[#245B78]">{s.step}</span> · {s.title}
                  </div>
                  <p className="mt-0.5 text-[#64748B]">{s.detail}</p>
                </div>
              ))}
            </div>
          </div>

          <div className="rounded border border-[#245B78]/25 bg-[#F8FAFC] p-3.5">
            <div className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wide text-[#245B78]">
              <Clock className="h-4 w-4" aria-hidden="true" /> Proposed Production Metrology Extension
            </div>
            <div className="mt-3 space-y-2.5">
              {PROPOSED_ARCHITECTURE.map(({ icon: Icon, title, points }) => (
                <div key={title} className="rounded border border-[#DCE3E9] bg-white p-2.5 text-xs">
                  <div className="flex items-center gap-1.5 font-semibold text-[#172532]">
                    <Icon className="h-3.5 w-3.5 text-[#245B78]" aria-hidden="true" />
                    {title}
                  </div>
                  <ul className="mt-1 list-disc space-y-0.5 pl-4 text-[#64748B]">
                    {points.map((pt) => (
                      <li key={pt}>{pt}</li>
                    ))}
                  </ul>
                </div>
              ))}
            </div>
          </div>
        </div>
      </div>

      {/* Measurement Table */}
      <div className="rounded border border-[#DCE3E9] bg-white p-4">
        <h3 className="text-sm font-semibold text-[#172532]">Geometric Measurement Specification & Calibration Dependency</h3>
        <div className="mt-3 overflow-x-auto">
          <table className="w-full border-collapse text-left text-xs">
            <thead className="border-b border-[#DCE3E9] bg-[#F8FAFC] text-[#64748B]">
              <tr>
                <th scope="col" className="px-3 py-2 font-medium">Parameter</th>
                <th scope="col" className="px-3 py-2 font-medium">Current Baseline Unit</th>
                <th scope="col" className="px-3 py-2 font-medium">Proposed Production Unit</th>
                <th scope="col" className="px-3 py-2 font-medium">Required Calibration / Sensor</th>
                <th scope="col" className="px-3 py-2 font-medium">Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#DCE3E9]">
              <tr>
                <td className="px-3 py-2 font-medium">X / Y Displacement</td>
                <td className="px-3 py-2 font-mono">dx, dy (px)</td>
                <td className="px-3 py-2 font-mono">ΔX, ΔY (mm)</td>
                <td className="px-3 py-2 text-[#64748B]">Intrinsic K + planar/fiducial homography + known datum</td>
                <td className="px-3 py-2 text-[#15803D] font-medium">Experimental 2D / Proposed mm</td>
              </tr>
              <tr>
                <td className="px-3 py-2 font-medium">Z Standoff / Seating</td>
                <td className="px-3 py-2 font-mono">Unavailable</td>
                <td className="px-3 py-2 font-mono">ΔZ (mm)</td>
                <td className="px-3 py-2 text-[#64748B]">Structured-light depth sensor or multi-view stereo + ICP</td>
                <td className="px-3 py-2 text-[#245B78] font-medium">Proposed</td>
              </tr>
              <tr>
                <td className="px-3 py-2 font-medium">Width / Height / Diameter</td>
                <td className="px-3 py-2 font-mono">Relative Δ (%) & px</td>
                <td className="px-3 py-2 font-mono">W, H, Ø (mm)</td>
                <td className="px-3 py-2 text-[#64748B]">Lens undistortion + metric Z depth / telecentric optics</td>
                <td className="px-3 py-2 text-[#15803D] font-medium">Experimental 2D / Proposed mm</td>
              </tr>
              <tr>
                <td className="px-3 py-2 font-medium">Orientation & Rotation</td>
                <td className="px-3 py-2 font-mono">Gradient axis Δ (°)</td>
                <td className="px-3 py-2 font-mono">Roll, Pitch, Yaw (°)</td>
                <td className="px-3 py-2 text-[#64748B]">Hexagon/feature fitting + 6-DoF CAD pose estimation</td>
                <td className="px-3 py-2 text-[#15803D] font-medium">Experimental 2D / Proposed 6-DoF</td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>

      {/* Limitations */}
      <div className="rounded border border-[#DCE3E9] bg-white p-4 text-xs text-[#475569]">
        <h3 className="text-sm font-semibold text-[#172532]">Disclosed Current Technical Limitations</h3>
        <ul className="mt-2 list-disc space-y-1 pl-5">
          <li>Uncontrolled consumer photographs lack camera intrinsic matrices and physical scale markers; exact millimetre dimensions cannot be derived without calibration.</li>
          <li>Single-view inspection cannot verify occluded rear/internal fasteners (<code>NOT_VISIBLE</code>); multi-view stations are required for full assembly certification.</li>
          <li>With only 5 real/test photographs across 2 assemblies, thresholds are engineered via explainable classical CV cues rather than statistically trained deep models.</li>
        </ul>
      </div>
    </div>
  );
}
