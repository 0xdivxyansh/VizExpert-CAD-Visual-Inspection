import { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { Download, FileCode, FileSpreadsheet, FileText, Image as ImageIcon } from 'lucide-react';
import { Link } from 'react-router-dom';
import { DecisionBadge } from '../components/StatusBadge';
import { api, resolveSessionUrl } from '../services/api';

export function ReportsPage() {
  const listQ = useQuery({ queryKey: ['inspections'], queryFn: () => api.listInspections() });
  const completed = (listQ.data || []).filter((i) => i.status === 'completed');
  const [selectedId, setSelectedId] = useState<string>('');

  const activeId = selectedId || completed[0]?.id || '';
  const detailQ = useQuery({
    queryKey: ['inspection', activeId],
    queryFn: () => api.getInspection(activeId),
    enabled: Boolean(activeId),
  });

  const detail = detailQ.data;

  if (completed.length === 0) {
    return (
      <div className="rounded border border-[#DCE3E9] bg-white p-8 text-center">
        <FileText className="mx-auto h-9 w-9 text-[#245B78]" aria-hidden="true" />
        <h2 className="mt-3 text-base font-semibold text-[#172532]">No Completed Inspections Available for Export</h2>
        <p className="mt-1 text-xs text-[#64748B]">Run an inspection first to generate PDF, CSV, JSON, and image exports.</p>
        <Link to="/new" className="mt-4 inline-block rounded bg-[#245B78] px-4 py-2 text-xs font-medium text-white">
          New Inspection
        </Link>
      </div>
    );
  }

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3 rounded border border-[#DCE3E9] bg-white p-4">
        <label className="text-xs font-medium text-[#172532]">
          Select Completed Inspection:
          <select
            value={activeId}
            onChange={(e) => setSelectedId(e.target.value)}
            className="ml-2 rounded border border-[#DCE3E9] bg-white px-3 py-1.5 text-xs text-[#172532]"
          >
            {completed.map((c) => (
              <option key={c.id} value={c.id}>
                {c.id} — {c.test_image_name} ({c.overall_decision})
              </option>
            ))}
          </select>
        </label>

        {detail && (
          <div className="flex items-center gap-2">
            <DecisionBadge decision={detail.overall_decision} />
            <Link to={`/inspections/${detail.id}`} className="text-xs font-medium text-[#245B78] hover:underline">
              Open in Workspace
            </Link>
          </div>
        )}
      </div>

      {detail && (
        <>
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-5">
            <a
              href={resolveSessionUrl(`/api/inspections/${detail.id}/report/pdf`)}
              className="flex items-center gap-3 rounded border border-[#245B78]/30 bg-white p-4 hover:bg-slate-50"
            >
              <FileText className="h-6 w-6 shrink-0 text-[#245B78]" aria-hidden="true" />
              <div>
                <div className="text-xs font-semibold text-[#172532]">PDF Inspection Report</div>
                <div className="text-[11px] text-[#64748B]">Full formal deliverable</div>
              </div>
              <Download className="ml-auto h-4 w-4 text-[#64748B]" aria-hidden="true" />
            </a>

            <a
              href={resolveSessionUrl(`/api/inspections/${detail.id}/report/csv`)}
              className="flex items-center gap-3 rounded border border-[#DCE3E9] bg-white p-4 hover:bg-slate-50"
            >
              <FileSpreadsheet className="h-6 w-6 shrink-0 text-[#15803D]" aria-hidden="true" />
              <div>
                <div className="text-xs font-semibold text-[#172532]">Component CSV</div>
                <div className="text-[11px] text-[#64748B]">32-row tabular export</div>
              </div>
              <Download className="ml-auto h-4 w-4 text-[#64748B]" aria-hidden="true" />
            </a>

            <a
              href={resolveSessionUrl(`/api/inspections/${detail.id}/report/json`)}
              className="flex items-center gap-3 rounded border border-[#DCE3E9] bg-white p-4 hover:bg-slate-50"
            >
              <FileCode className="h-6 w-6 shrink-0 text-[#172532]" aria-hidden="true" />
              <div>
                <div className="text-xs font-semibold text-[#172532]">Structured JSON</div>
                <div className="text-[11px] text-[#64748B]">API & pipeline schema</div>
              </div>
              <Download className="ml-auto h-4 w-4 text-[#64748B]" aria-hidden="true" />
            </a>

            {detail.artifacts.cad_annotated && (
              <a
                href={resolveSessionUrl(detail.artifacts.cad_annotated)}
                download={`vizexpert_${detail.id}_cad_annotated.jpg`}
                className="flex items-center gap-3 rounded border border-[#DCE3E9] bg-white p-4 hover:bg-slate-50"
              >
                <ImageIcon className="h-6 w-6 shrink-0 text-[#245B78]" aria-hidden="true" />
                <div>
                  <div className="text-xs font-semibold text-[#172532]">Annotated CAD</div>
                  <div className="text-[11px] text-[#64748B]">JPG overlay export</div>
                </div>
                <Download className="ml-auto h-4 w-4 text-[#64748B]" aria-hidden="true" />
              </a>
            )}

            {detail.artifacts.real_annotated && (
              <a
                href={resolveSessionUrl(detail.artifacts.real_annotated)}
                download={`vizexpert_${detail.id}_real_annotated.jpg`}
                className="flex items-center gap-3 rounded border border-[#DCE3E9] bg-white p-4 hover:bg-slate-50"
              >
                <ImageIcon className="h-6 w-6 shrink-0 text-[#DC2626]" aria-hidden="true" />
                <div>
                  <div className="text-xs font-semibold text-[#172532]">Annotated Real</div>
                  <div className="text-[11px] text-[#64748B]">JPG defect highlight</div>
                </div>
                <Download className="ml-auto h-4 w-4 text-[#64748B]" aria-hidden="true" />
              </a>
            )}
          </div>

          <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
            {detail.artifacts.cad_annotated && (
              <div className="rounded border border-[#DCE3E9] bg-white p-3">
                <div className="mb-2 text-xs font-semibold text-[#172532]">Annotated CAD Reference Preview</div>
                <img
                  src={resolveSessionUrl(detail.artifacts.cad_annotated)}
                  alt="Annotated CAD export preview"
                  className="aspect-[4/3] w-full rounded border border-[#DCE3E9] bg-[#0B131B] object-contain"
                />
              </div>
            )}
            {detail.artifacts.real_annotated && (
              <div className="rounded border border-[#DCE3E9] bg-white p-3">
                <div className="mb-2 text-xs font-semibold text-[#172532]">Annotated Physical Photograph Preview</div>
                <img
                  src={resolveSessionUrl(detail.artifacts.real_annotated)}
                  alt="Annotated real photograph export preview"
                  className="aspect-[4/3] w-full rounded border border-[#DCE3E9] bg-[#0B131B] object-contain"
                />
              </div>
            )}
          </div>
        </>
      )}
    </div>
  );
}
