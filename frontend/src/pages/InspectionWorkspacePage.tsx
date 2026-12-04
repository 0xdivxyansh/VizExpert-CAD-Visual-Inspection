import { useEffect, useMemo, useRef, useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { AlertTriangle, FileDown, Info, Search } from 'lucide-react';
import { Link, useParams } from 'react-router-dom';
import { DualImageInspector } from '../components/DualImageInspector';
import { DecisionBadge, PresenceBadge } from '../components/StatusBadge';
import { api, resolveSessionUrl } from '../services/api';
import type { PresenceStatus } from '../types/inspection';

export function InspectionWorkspacePage() {
  const { id } = useParams<{ id: string }>();
  const [selectedStencil, setSelectedStencil] = useState<number | null>(null);
  const [statusFilter, setStatusFilter] = useState<'ALL' | PresenceStatus>('ALL');
  const [search, setSearch] = useState('');
  const rowRefs = useRef<Record<number, HTMLTableRowElement | null>>({});

  const detailQ = useQuery({
    queryKey: ['inspection', id],
    queryFn: () => api.getInspection(id!),
    enabled: Boolean(id),
  });

  const settingsQ = useQuery({ queryKey: ['settings'], queryFn: api.getSettings });

  const insp = detailQ.data;

  useEffect(() => {
    if (!insp?.components?.length) return;
    if (selectedStencil === null) {
      const firstDefective = insp.components.find(
        (c) => c.presence_status === 'ABSENT' || c.presence_status === 'UNCERTAIN' || c.anomalies.length > 0,
      );
      const firstVisible = insp.components.find((c) => c.visibility_status === 'VISIBLE');
      setSelectedStencil((firstDefective || firstVisible || insp.components[0]).stencil_value);
    }
  }, [insp, selectedStencil]);

  const handleSelectComponent = (sv: number) => {
    setSelectedStencil(sv);
    const el = rowRefs.current[sv];
    if (el) {
      el.scrollIntoView({ block: 'nearest', behavior: 'smooth' });
    }
  };

  const filteredComponents = useMemo(() => {
    if (!insp) return [];
    const q = search.trim().toLowerCase();
    const list = insp.components.filter((c) => {
      if (statusFilter !== 'ALL' && c.presence_status !== statusFilter) return false;
      if (q && !c.name.toLowerCase().includes(q) && !String(c.stencil_value).includes(q)) return false;
      return true;
    });
    const priority = (c: (typeof list)[number]) => {
      if (c.presence_status === 'ABSENT') return 0;
      if (c.presence_status === 'UNCERTAIN') return 1;
      if (c.presence_status === 'PRESENT' && c.anomalies.length > 0) return 2;
      if (c.presence_status === 'PRESENT') return 3;
      return 4;
    };
    return [...list].sort((a, b) => priority(a) - priority(b) || a.stencil_value - b.stencil_value);
  }, [insp, statusFilter, search]);

  const selectedComp = useMemo(
    () => insp?.components.find((c) => c.stencil_value === selectedStencil) || null,
    [insp, selectedStencil],
  );

  if (detailQ.isLoading) {
    return <div className="rounded border border-[#DCE3E9] bg-white p-8 text-sm text-[#64748B]">Loading inspection workspace...</div>;
  }

  if (detailQ.isError || !insp) {
    return (
      <div className="rounded border border-[#DC2626]/30 bg-white p-6 text-sm text-[#DC2626]">
        Unable to load inspection record. <Link to="/history" className="underline">Return to history</Link>.
      </div>
    );
  }

  const reg = insp.registration || {};

  return (
    <div className="space-y-4">
      {/* Top Inspection Header Strip */}
      <section className="rounded border border-[#DCE3E9] bg-white p-3.5">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex flex-wrap items-center gap-3">
            <DecisionBadge decision={insp.overall_decision} />
            <div>
              <div className="flex flex-wrap items-center gap-2">
                <span className="font-mono text-sm font-semibold text-[#172532]">{insp.id}</span>
                <span className="text-sm font-medium text-[#172532]">· {insp.test_image_name}</span>
                <span className="rounded border border-[#245B78]/25 bg-[#245B78]/10 px-2 py-0.5 text-xs font-medium text-[#245B78]">
                  {insp.inspection_mode === 'reference_assisted' ? 'Mode 2: Reference-Assisted' : 'Mode 1: CAD-to-Real'}
                </span>
              </div>
              <div className="mt-0.5 text-xs text-[#64748B]">{insp.dataset_name} · {insp.decision_summary}</div>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2 text-xs">
            <a
              href={resolveSessionUrl(`/api/inspections/${insp.id}/report/pdf`)}
              className="inline-flex items-center gap-1.5 rounded bg-[#245B78] px-3 py-1.5 font-medium text-white hover:bg-[#1C4860]"
            >
              <FileDown className="h-3.5 w-3.5" aria-hidden="true" /> PDF Report
            </a>
            <a
              href={resolveSessionUrl(`/api/inspections/${insp.id}/report/csv`)}
              className="inline-flex items-center gap-1 rounded border border-[#DCE3E9] bg-white px-2.5 py-1.5 font-medium text-[#172532] hover:bg-slate-50"
            >
              CSV
            </a>
            <a
              href={resolveSessionUrl(`/api/inspections/${insp.id}/report/json`)}
              className="inline-flex items-center gap-1 rounded border border-[#DCE3E9] bg-white px-2.5 py-1.5 font-medium text-[#172532] hover:bg-slate-50"
            >
              JSON
            </a>
          </div>
        </div>

        {/* Metrics Bar */}
        <div className="mt-3 grid grid-cols-2 gap-2 border-t border-[#DCE3E9] pt-3 text-xs sm:grid-cols-3 lg:grid-cols-6">
          <div className="rounded bg-[#F8FAFC] px-2.5 py-1.5">
            <div className="text-[#64748B]">Present</div>
            <div className="font-semibold tabular-nums text-[#15803D]">{insp.present_count}</div>
          </div>
          <div className="rounded bg-[#F8FAFC] px-2.5 py-1.5">
            <div className="text-[#64748B]">Absent</div>
            <div className="font-semibold tabular-nums text-[#DC2626]">{insp.absent_count}</div>
          </div>
          <div className="rounded bg-[#F8FAFC] px-2.5 py-1.5">
            <div className="text-[#64748B]">Uncertain / Anomalies</div>
            <div className="font-semibold tabular-nums text-[#B7791F]">
              {insp.uncertain_count} / {insp.anomaly_count}
            </div>
          </div>
          <div className="rounded bg-[#F8FAFC] px-2.5 py-1.5">
            <div className="text-[#64748B]">Not Visible (Excluded)</div>
            <div className="font-semibold tabular-nums text-[#64748B]">{insp.not_visible_components}</div>
          </div>
          <div className="rounded bg-[#F8FAFC] px-2.5 py-1.5">
            <div className="text-[#64748B]">Registration Score</div>
            <div className="font-mono font-semibold tabular-nums text-[#172532]">
              {(reg.quality_score ?? 0).toFixed(3)} ({reg.shift_x_px ?? 0}, {reg.shift_y_px ?? 0} px)
            </div>
          </div>
          <div className="rounded bg-[#F8FAFC] px-2.5 py-1.5">
            <div className="text-[#64748B]">Processing Time</div>
            <div className="font-mono font-semibold tabular-nums text-[#172532]">{insp.duration_ms} ms</div>
          </div>
        </div>
      </section>

      {/* Dual Synchronized Image Inspector */}
      {insp.artifacts.cad_original && insp.artifacts.real_original && (
        <DualImageInspector
          cadImageUrl={resolveSessionUrl(insp.artifacts.cad_original)}
          realImageUrl={resolveSessionUrl(insp.artifacts.real_original)}
          cadDownloadUrl={insp.artifacts.cad_annotated ? resolveSessionUrl(insp.artifacts.cad_annotated) : undefined}
          realDownloadUrl={insp.artifacts.real_annotated ? resolveSessionUrl(insp.artifacts.real_annotated) : undefined}
          imageWidth={insp.image_dimensions.width || 4032}
          imageHeight={insp.image_dimensions.height || 3024}
          components={insp.components}
          selectedStencil={selectedStencil}
          onSelectComponent={handleSelectComponent}
          defaultOpacity={settingsQ.data?.overlay_opacity ?? 0.55}
          defaultAnnotationType={settingsQ.data?.default_annotation_type ?? 'both'}
        />
      )}

      {/* Component Results Table + Selected Component Details */}
      <div className="grid grid-cols-1 gap-4 xl:grid-cols-3">
        {/* Component Results Table */}
        <div className="rounded border border-[#DCE3E9] bg-white xl:col-span-2">
          <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[#DCE3E9] px-3 py-2.5">
            <h2 className="text-sm font-semibold text-[#172532]">Component-Wise Inspection Results</h2>
            <div className="flex flex-wrap items-center gap-2">
              <div className="relative">
                <Search className="pointer-events-none absolute left-2 top-2 h-3.5 w-3.5 text-[#64748B]" aria-hidden="true" />
                <input
                  id="workspace-comp-search"
                  name="workspace_comp_search"
                  type="search"
                  value={search}
                  onChange={(e) => setSearch(e.target.value)}
                  placeholder="Filter name or SV..."
                  aria-label="Filter components"
                  className="w-44 rounded border border-[#DCE3E9] py-1 pl-7 pr-2 text-xs text-[#172532]"
                />
              </div>
              <select
                id="workspace-status-filter"
                name="workspace_status_filter"
                value={statusFilter}
                onChange={(e) => setStatusFilter(e.target.value as 'ALL' | PresenceStatus)}
                aria-label="Filter by presence status"
                className="rounded border border-[#DCE3E9] bg-white px-2 py-1 text-xs text-[#172532]"
              >
                <option value="ALL">All ({insp.components.length})</option>
                <option value="PRESENT">Present ({insp.present_count})</option>
                <option value="ABSENT">Absent ({insp.absent_count})</option>
                <option value="UNCERTAIN">Uncertain ({insp.uncertain_count})</option>
                <option value="NOT_VISIBLE">Not Visible ({insp.not_visible_components})</option>
              </select>
            </div>
          </div>

          <div className="max-h-[460px] overflow-auto">
            <table className="w-full border-collapse text-left text-xs">
              <thead className="sticky top-0 z-10 bg-[#F8FAFC] text-[#64748B]">
                <tr className="border-b border-[#DCE3E9]">
                  <th scope="col" className="px-3 py-2 font-medium">SV</th>
                  <th scope="col" className="px-3 py-2 font-medium">Component</th>
                  <th scope="col" className="px-3 py-2 font-medium">Status</th>
                  <th scope="col" className="px-3 py-2 font-medium">Evidence</th>
                  <th scope="col" className="px-3 py-2 font-medium">Area (px)</th>
                  <th scope="col" className="px-3 py-2 font-medium">Anomalies</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#DCE3E9]">
                {filteredComponents.map((c) => {
                  const active = selectedStencil === c.stencil_value;
                  return (
                    <tr
                      key={c.stencil_value}
                      ref={(el) => {
                        rowRefs.current[c.stencil_value] = el;
                      }}
                      onClick={() => setSelectedStencil(c.stencil_value)}
                      className={`cursor-pointer transition-colors ${
                        active ? 'bg-[#245B78]/10' : 'hover:bg-slate-50'
                      }`}
                    >
                      <td className="px-3 py-2 font-mono tabular-nums text-[#64748B]">#{c.stencil_value}</td>
                      <td className="px-3 py-2 font-medium text-[#172532]">{c.name}</td>
                      <td className="px-3 py-2">
                        <PresenceBadge status={c.presence_status} anomalies={c.anomalies} />
                      </td>
                      <td className="px-3 py-2 font-mono tabular-nums text-[#172532]">
                        {c.visibility_status === 'VISIBLE' ? c.evidence_score.toFixed(3) : '—'}
                      </td>
                      <td className="px-3 py-2 font-mono tabular-nums text-[#64748B]">
                        {c.clean_pixel_area.toLocaleString()}
                      </td>
                      <td className="px-3 py-2 text-[#9A6316]">
                        {c.anomalies.length > 0 ? c.anomalies.join(', ') : '—'}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </div>

        {/* Component Details Inspector Panel */}
        <aside className="rounded border border-[#DCE3E9] bg-white p-4">
          <h2 className="border-b border-[#DCE3E9] pb-2 text-sm font-semibold text-[#172532]">
            Component Details
          </h2>
          {selectedComp ? (
            <div className="mt-3 space-y-3 text-xs">
              <div className="flex items-start justify-between gap-2">
                <div>
                  <div className="text-sm font-semibold text-[#172532]">{selectedComp.name}</div>
                  <div className="font-mono text-[#64748B]">
                    Stencil #{selectedComp.stencil_value} · {selectedComp.component_category}
                  </div>
                </div>
                <PresenceBadge status={selectedComp.presence_status} anomalies={selectedComp.anomalies} />
              </div>

              {/* Actual Pipeline Crops */}
              {selectedComp.visibility_status === 'VISIBLE' && selectedComp.cad_crop_url && selectedComp.real_crop_url && (
                <div className="grid grid-cols-2 gap-2">
                  <div>
                    <div className="mb-1 text-[11px] font-medium text-[#64748B]">CAD Crop</div>
                    <img
                      src={resolveSessionUrl(selectedComp.cad_crop_url)}
                      alt={`CAD crop of ${selectedComp.name}`}
                      className="aspect-square w-full rounded border border-[#DCE3E9] bg-[#0B131B] object-contain"
                    />
                  </div>
                  <div>
                    <div className="mb-1 text-[11px] font-medium text-[#64748B]">Real Crop</div>
                    <img
                      src={resolveSessionUrl(selectedComp.real_crop_url)}
                      alt={`Real crop of ${selectedComp.name}`}
                      className="aspect-square w-full rounded border border-[#DCE3E9] bg-[#0B131B] object-contain"
                    />
                  </div>
                </div>
              )}

              <div className="rounded border border-[#DCE3E9] bg-[#F8FAFC] p-2.5">
                <div className="font-medium text-[#172532]">Detection Explanation</div>
                <p className="mt-1 text-[#475569]">{selectedComp.detection_explanation}</p>
                {selectedComp.anomalies.length > 0 && (
                  <div className="mt-2 flex flex-wrap gap-1">
                    {selectedComp.anomalies.map((a) => (
                      <span
                        key={a}
                        className="inline-flex items-center gap-1 rounded bg-[#B7791F]/15 px-1.5 py-0.5 text-[11px] font-medium text-[#9A6316]"
                      >
                        <AlertTriangle className="h-3 w-3" aria-hidden="true" /> {a}
                      </span>
                    ))}
                  </div>
                )}
              </div>

              <dl className="grid grid-cols-2 gap-x-3 gap-y-1.5 tabular-nums">
                <dt className="text-[#64748B]">Visibility</dt>
                <dd className="font-medium text-[#172532]">{selectedComp.visibility_status}</dd>
                <dt className="text-[#64748B]">Evidence Score (uncalibrated)</dt>
                <dd className="font-mono font-medium text-[#172532]">{selectedComp.evidence_score.toFixed(3)}</dd>
                <dt className="text-[#64748B]">CAD BBox (x,y,w,h)</dt>
                <dd className="font-mono text-[#172532]">
                  {selectedComp.cad_bbox ? selectedComp.cad_bbox.join(', ') : '—'}
                </dd>
                <dt className="text-[#64748B]">Real BBox (x,y,w,h)</dt>
                <dd className="font-mono text-[#172532]">
                  {selectedComp.real_bbox ? selectedComp.real_bbox.join(', ') : '—'}
                </dd>
                <dt className="text-[#64748B]">Boundary Edge Recall</dt>
                <dd className="font-mono text-[#172532]">{selectedComp.features.ring_edge_recall ?? '—'}</dd>
                <dt className="text-[#64748B]">Core Edge Density</dt>
                <dd className="font-mono text-[#172532]">{selectedComp.features.core50_edge_density ?? '—'}</dd>
                <dt className="text-[#64748B]">Core Gradient (Sobel)</dt>
                <dd className="font-mono text-[#172532]">{selectedComp.features.core_grad_mean ?? '—'}</dd>
                {selectedComp.features.ref_ncc !== null && selectedComp.features.ref_ncc !== undefined && (
                  <>
                    <dt className="text-[#64748B]">Ref NCC / SSIM</dt>
                    <dd className="font-mono text-[#172532]">
                      {selectedComp.features.ref_ncc} / {selectedComp.features.ref_ssim}
                    </dd>
                  </>
                )}
              </dl>

              {/* Experimental 2D Geometry Block */}
              <div className="rounded border border-[#DCE3E9] p-2.5">
                <div className="flex items-center gap-1.5 font-medium text-[#172532]">
                  <Info className="h-3.5 w-3.5 text-[#245B78]" aria-hidden="true" />
                  Experimental 2D Geometry ({selectedComp.measurement_availability})
                </div>
                {selectedComp.measurement_availability === 'AVAILABLE' ? (
                  <dl className="mt-1.5 grid grid-cols-2 gap-x-3 gap-y-1 tabular-nums text-[11px]">
                    <dt className="text-[#64748B]">2D Shift (dx, dy)</dt>
                    <dd className="font-mono">
                      {selectedComp.geometry.dx_px} px, {selectedComp.geometry.dy_px} px
                    </dd>
                    <dt className="text-[#64748B]">Displacement</dt>
                    <dd className="font-mono">{selectedComp.geometry.displacement_px} px</dd>
                    <dt className="text-[#64748B]">Relative Size Delta</dt>
                    <dd className="font-mono">{selectedComp.geometry.size_deviation_pct}%</dd>
                    <dt className="text-[#64748B]">Orientation Delta</dt>
                    <dd className="font-mono">
                      {selectedComp.geometry.orientation_delta_deg != null
                        ? `${selectedComp.geometry.orientation_delta_deg}°`
                        : '—'}
                    </dd>
                  </dl>
                ) : (
                  <p className="mt-1 text-[11px] text-[#64748B]">{selectedComp.geometry.availability_reason}</p>
                )}
                <p className="mt-1.5 text-[10px] text-[#64748B]">
                  Uncalibrated pixel/percentage metrics only — physical mm measurement requires intrinsic/extrinsic calibration.
                </p>
              </div>
            </div>
          ) : (
            <p className="mt-4 text-xs text-[#64748B]">Select a component row or image highlight.</p>
          )}
        </aside>
      </div>
    </div>
  );
}
