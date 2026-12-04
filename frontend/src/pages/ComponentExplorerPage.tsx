import { useEffect, useMemo, useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { Eye, EyeOff, Search } from 'lucide-react';
import { useSearchParams } from 'react-router-dom';
import { api, resolveApiUrl } from '../services/api';
import type { DatasetComponentItem } from '../types/inspection';

export function ComponentExplorerPage() {
  const [searchParams] = useSearchParams();
  const [datasetId, setDatasetId] = useState(searchParams.get('dataset') || '');
  const [search, setSearch] = useState('');
  const [visFilter, setVisFilter] = useState<'ALL' | 'VISIBLE' | 'NOT_VISIBLE'>('ALL');
  const [catFilter, setCatFilter] = useState<string>('ALL');
  const [selected, setSelected] = useState<DatasetComponentItem | null>(null);

  const datasetsQ = useQuery({ queryKey: ['datasets'], queryFn: api.listDatasets });
  const datasets = datasetsQ.data || [];

  useEffect(() => {
    if (datasets.length > 0 && !datasets.some((d) => d.id === datasetId)) {
      setDatasetId(datasets[0].id);
    }
  }, [datasets, datasetId]);

  const detailQ = useQuery({
    queryKey: ['dataset-detail', datasetId],
    queryFn: () => api.getDataset(datasetId),
    enabled: Boolean(datasetId),
  });

  const detail = detailQ.data;

  const filtered = useMemo(() => {
    if (!detail) return [];
    const q = search.trim().toLowerCase();
    return detail.components.filter((c) => {
      if (visFilter !== 'ALL' && c.visibility_status !== visFilter) return false;
      if (catFilter !== 'ALL' && c.component_category !== catFilter) return false;
      if (q && !c.name.toLowerCase().includes(q) && !String(c.stencil_value).includes(q)) return false;
      return true;
    });
  }, [detail, search, visFilter, catFilter]);

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3 rounded border border-[#DCE3E9] bg-white p-3.5">
        <div className="flex flex-wrap items-center gap-3">
          <label className="text-xs font-medium text-[#172532]">
            Assembly:
            <select
              value={datasetId}
              onChange={(e) => {
                setDatasetId(e.target.value);
                setSelected(null);
              }}
              className="ml-2 rounded border border-[#DCE3E9] bg-white px-2.5 py-1.5 text-xs text-[#172532]"
            >
              {(datasetsQ.data || []).map((d) => (
                <option key={d.id} value={d.id}>
                  {d.name}
                </option>
              ))}
            </select>
          </label>

          <div className="relative">
            <Search className="pointer-events-none absolute left-2 top-2 h-3.5 w-3.5 text-[#64748B]" aria-hidden="true" />
            <input
              id="explorer-search"
              name="explorer_search"
              type="search"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search component or SV..."
              aria-label="Search CAD components"
              className="w-52 rounded border border-[#DCE3E9] py-1 pl-7 pr-2 text-xs"
            />
          </div>

          <select
            value={visFilter}
            onChange={(e) => setVisFilter(e.target.value as 'ALL' | 'VISIBLE' | 'NOT_VISIBLE')}
            aria-label="Filter visibility"
            className="rounded border border-[#DCE3E9] bg-white px-2 py-1 text-xs"
          >
            <option value="ALL">All Visibility</option>
            <option value="VISIBLE">Visible Only</option>
            <option value="NOT_VISIBLE">Not Visible / Occluded</option>
          </select>

          <select
            value={catFilter}
            onChange={(e) => setCatFilter(e.target.value)}
            aria-label="Filter category"
            className="rounded border border-[#DCE3E9] bg-white px-2 py-1 text-xs"
          >
            <option value="ALL">All Categories</option>
            <option value="structural">Structural</option>
            <option value="fastener">Fastener</option>
            <option value="washer">Washer</option>
            <option value="hardware">Other Hardware</option>
          </select>
        </div>

        {detail && (
          <div className="text-xs tabular-nums text-[#64748B]">
            Channel <strong>{detail.stencil_channel}</strong> ·{' '}
            <strong>{detail.visible_components}</strong> visible / <strong>{detail.not_visible_components}</strong> occluded
          </div>
        )}
      </div>

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
        <div className="grid grid-cols-1 gap-2.5 sm:grid-cols-2 lg:col-span-2">
          {filtered.map((c) => {
            const isVis = c.visibility_status === 'VISIBLE';
            const isSel = selected?.stencil_value === c.stencil_value;
            return (
              <button
                key={c.stencil_value}
                type="button"
                onClick={() => setSelected(c)}
                className={`flex items-center gap-3 rounded border p-3 text-left transition-colors ${
                  isSel ? 'border-[#245B78] bg-[#245B78]/5' : 'border-[#DCE3E9] bg-white hover:bg-slate-50'
                }`}
              >
                {c.thumbnail_url ? (
                  <img
                    src={resolveApiUrl(c.thumbnail_url)}
                    alt={c.name}
                    className="h-14 w-14 shrink-0 rounded border border-[#DCE3E9] bg-[#0B131B] object-contain"
                  />
                ) : (
                  <div className="flex h-14 w-14 shrink-0 items-center justify-center rounded border border-[#DCE3E9] bg-[#F4F6F8] text-[#64748B]">
                    <EyeOff className="h-5 w-5" aria-hidden="true" />
                  </div>
                )}
                <div className="min-w-0 flex-1">
                  <div className="flex items-center justify-between gap-2">
                    <span className="truncate text-xs font-semibold text-[#172532]">{c.name}</span>
                    <span className="font-mono text-[11px] text-[#64748B]">SV #{c.stencil_value}</span>
                  </div>
                  <div className="mt-1 flex items-center gap-2 text-[11px]">
                    <span
                      className={`inline-flex items-center gap-1 rounded px-1.5 py-0.5 font-medium ${
                        isVis ? 'bg-[#15803D]/10 text-[#15803D]' : 'bg-[#F4F6F8] text-[#64748B]'
                      }`}
                    >
                      {isVis ? <Eye className="h-3 w-3" aria-hidden="true" /> : <EyeOff className="h-3 w-3" aria-hidden="true" />}
                      {c.visibility_status}
                    </span>
                    <span className="capitalize text-[#64748B]">{c.component_category}</span>
                    <span className="ml-auto font-mono tabular-nums text-[#64748B]">
                      {c.clean_pixel_area.toLocaleString()} px
                    </span>
                  </div>
                </div>
              </button>
            );
          })}
        </div>

        <aside className="rounded border border-[#DCE3E9] bg-white p-4">
          <h2 className="border-b border-[#DCE3E9] pb-2 text-sm font-semibold text-[#172532]">
            CAD Component Specification
          </h2>
          {selected ? (
            <div className="mt-3 space-y-3 text-xs">
              <div>
                <div className="text-sm font-semibold text-[#172532]">{selected.name}</div>
                <div className="font-mono text-[#64748B]">StencilValue: {selected.stencil_value}</div>
              </div>
              {selected.thumbnail_url && (
                <img
                  src={resolveApiUrl(selected.thumbnail_url)}
                  alt={selected.name}
                  className="max-h-52 w-full rounded border border-[#DCE3E9] bg-[#0B131B] object-contain"
                />
              )}
              <div className="rounded border border-[#DCE3E9] bg-[#F8FAFC] p-2.5 text-[#475569]">
                {selected.visibility_reason}
              </div>
              <dl className="grid grid-cols-2 gap-y-1.5 tabular-nums">
                <dt className="text-[#64748B]">Category</dt>
                <dd className="capitalize font-medium">{selected.component_category}</dd>
                <dt className="text-[#64748B]">Clean Visible Area</dt>
                <dd className="font-mono">{selected.clean_pixel_area.toLocaleString()} px</dd>
                <dt className="text-[#64748B]">Raw Stencil Area</dt>
                <dd className="font-mono">{selected.raw_pixel_area.toLocaleString()} px</dd>
                <dt className="text-[#64748B]">Surviving Regions</dt>
                <dd className="font-mono">{selected.region_count}</dd>
                <dt className="text-[#64748B]">CAD BBox (x,y,w,h)</dt>
                <dd className="font-mono">{selected.bbox ? selected.bbox.join(', ') : 'None (occluded)'}</dd>
                <dt className="text-[#64748B]">Centroid</dt>
                <dd className="font-mono">{selected.centroid ? selected.centroid.join(', ') : 'None (occluded)'}</dd>
              </dl>
            </div>
          ) : (
            <div className="mt-3 space-y-2 text-xs text-[#64748B]">
              <p>Select any component card to inspect its extracted CAD mask geometry and occlusion status.</p>
              {detail && (
                <img
                  src={resolveApiUrl(detail.mask_preview_url)}
                  alt="Assembly stencil mask overview"
                  className="mt-2 w-full rounded border border-[#DCE3E9] bg-[#0B131B] object-contain"
                />
              )}
            </div>
          )}
        </aside>
      </div>
    </div>
  );
}
