import { useMemo, useRef, useState } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { ArrowUpDown, ExternalLink, Search, Trash2 } from 'lucide-react';
import { Link } from 'react-router-dom';
import { DecisionBadge } from '../components/StatusBadge';
import { api } from '../services/api';
import type { InspectionSummaryItem } from '../types/inspection';

export function InspectionHistoryPage() {
  const queryClient = useQueryClient();
  const [search, setSearch] = useState('');
  const [decisionFilter, setDecisionFilter] = useState('ALL');
  const [datasetFilter, setDatasetFilter] = useState('ALL');
  const [sortAsc, setSortAsc] = useState(false);
  const [pendingDelete, setPendingDelete] = useState<InspectionSummaryItem | null>(null);
  const dialogRef = useRef<HTMLDialogElement>(null);

  const listQ = useQuery({
    queryKey: ['inspections', search, decisionFilter, datasetFilter],
    queryFn: () => api.listInspections({ search, decision: decisionFilter, dataset_id: datasetFilter }),
  });

  const rows = useMemo(() => {
    const data = [...(listQ.data || [])];
    data.sort((a, b) => {
      const ta = new Date(a.created_at).getTime();
      const tb = new Date(b.created_at).getTime();
      return sortAsc ? ta - tb : tb - ta;
    });
    return data;
  }, [listQ.data, sortAsc]);

  const openConfirmDelete = (item: InspectionSummaryItem) => {
    setPendingDelete(item);
    dialogRef.current?.showModal();
  };

  const handleDeleteConfirm = async () => {
    if (!pendingDelete) return;
    await api.deleteInspection(pendingDelete.id);
    setPendingDelete(null);
    dialogRef.current?.close();
    queryClient.invalidateQueries({ queryKey: ['inspections'] });
    queryClient.invalidateQueries({ queryKey: ['overview'] });
  };

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3 rounded border border-[#DCE3E9] bg-white p-3.5">
        <div className="flex flex-wrap items-center gap-2.5">
          <div className="relative">
            <Search className="pointer-events-none absolute left-2 top-2 h-3.5 w-3.5 text-[#64748B]" aria-hidden="true" />
            <input
              id="history-search"
              name="history_search"
              type="search"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search ID, dataset, image..."
              aria-label="Search inspection history"
              className="w-56 rounded border border-[#DCE3E9] py-1 pl-7 pr-2 text-xs"
            />
          </div>

          <select
            value={decisionFilter}
            onChange={(e) => setDecisionFilter(e.target.value)}
            aria-label="Filter by decision"
            className="rounded border border-[#DCE3E9] bg-white px-2.5 py-1 text-xs"
          >
            <option value="ALL">All Decisions</option>
            <option value="PASS">PASS</option>
            <option value="REVIEW">REVIEW</option>
            <option value="FAIL">FAIL</option>
          </select>

          <select
            value={datasetFilter}
            onChange={(e) => setDatasetFilter(e.target.value)}
            aria-label="Filter by dataset"
            className="rounded border border-[#DCE3E9] bg-white px-2.5 py-1 text-xs"
          >
            <option value="ALL">All Datasets</option>
            <option value="assembly_1">Assembly 1</option>
            <option value="assembly_2">Assembly 2</option>
            <option value="custom_upload">Custom Upload</option>
          </select>
        </div>

        <button
          type="button"
          onClick={() => setSortAsc((s) => !s)}
          className="inline-flex items-center gap-1 rounded border border-[#DCE3E9] bg-white px-2.5 py-1 text-xs font-medium text-[#172532] hover:bg-slate-50"
        >
          <ArrowUpDown className="h-3.5 w-3.5" aria-hidden="true" />
          Date: {sortAsc ? 'Oldest First' : 'Newest First'}
        </button>
      </div>

      <div className="overflow-x-auto rounded border border-[#DCE3E9] bg-white">
        <table className="w-full border-collapse text-left text-xs">
          <thead className="border-b border-[#DCE3E9] bg-[#F8FAFC] text-[#64748B]">
            <tr>
              <th scope="col" className="px-3 py-2.5 font-medium">Inspection ID</th>
              <th scope="col" className="px-3 py-2.5 font-medium">Dataset & Image</th>
              <th scope="col" className="px-3 py-2.5 font-medium">Timestamp</th>
              <th scope="col" className="px-3 py-2.5 font-medium">Mode</th>
              <th scope="col" className="px-3 py-2.5 font-medium">Present</th>
              <th scope="col" className="px-3 py-2.5 font-medium">Missing</th>
              <th scope="col" className="px-3 py-2.5 font-medium">Review</th>
              <th scope="col" className="px-3 py-2.5 font-medium">Decision</th>
              <th scope="col" className="px-3 py-2.5 font-medium">Duration</th>
              <th scope="col" className="px-3 py-2.5 text-right font-medium">Actions</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-[#DCE3E9]">
            {rows.length === 0 ? (
              <tr>
                <td colSpan={10} className="px-3 py-8 text-center text-[#64748B]">
                  No persisted inspections match the current filters.
                </td>
              </tr>
            ) : (
              rows.map((item) => (
                <tr key={item.id} className="hover:bg-slate-50">
                  <td className="px-3 py-2.5 font-mono font-medium text-[#172532]">{item.id}</td>
                  <td className="px-3 py-2.5">
                    <div className="font-medium text-[#172532]">{item.test_image_name}</div>
                    <div className="text-[11px] text-[#64748B]">{item.dataset_name}</div>
                  </td>
                  <td className="px-3 py-2.5 tabular-nums text-[#64748B]">
                    {new Date(item.created_at).toLocaleString()}
                  </td>
                  <td className="px-3 py-2.5 text-[#64748B]">{item.inspection_mode}</td>
                  <td className="px-3 py-2.5 font-mono tabular-nums font-medium text-[#15803D]">{item.present_count}</td>
                  <td className="px-3 py-2.5 font-mono tabular-nums font-medium text-[#DC2626]">{item.absent_count}</td>
                  <td className="px-3 py-2.5 font-mono tabular-nums font-medium text-[#B7791F]">
                    {item.uncertain_count + item.anomaly_count}
                  </td>
                  <td className="px-3 py-2.5">
                    <DecisionBadge decision={item.overall_decision} />
                  </td>
                  <td className="px-3 py-2.5 font-mono tabular-nums text-[#64748B]">{item.duration_ms} ms</td>
                  <td className="px-3 py-2.5 text-right">
                    <div className="inline-flex items-center gap-2">
                      <Link
                        to={`/inspections/${item.id}`}
                        className="inline-flex items-center gap-1 rounded border border-[#245B78]/30 bg-[#245B78]/10 px-2 py-1 font-medium text-[#245B78] hover:bg-[#245B78]/20"
                      >
                        <ExternalLink className="h-3 w-3" aria-hidden="true" /> Open
                      </Link>
                      <button
                        type="button"
                        onClick={() => openConfirmDelete(item)}
                        className="rounded border border-[#DC2626]/25 p-1 text-[#DC2626] hover:bg-[#DC2626]/10"
                        aria-label={`Delete inspection ${item.id}`}
                      >
                        <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
                      </button>
                    </div>
                  </td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>

      {/* Native <dialog> delete confirmation per Modern Web Guidance */}
      <dialog
        ref={dialogRef}
        aria-labelledby="delete-dialog-title"
        className="w-full max-w-md rounded border border-[#DCE3E9] bg-white p-5 shadow-xl"
      >
        <h2 id="delete-dialog-title" className="text-base font-semibold text-[#172532]">
          Delete Inspection Record?
        </h2>
        <p className="mt-2 text-xs text-[#64748B]">
          This permanently removes SQLite record{' '}
          <span className="font-mono font-semibold text-[#172532]">{pendingDelete?.id}</span> and its generated
          annotations from local storage.
        </p>
        <div className="mt-4 flex justify-end gap-2">
          <button
            type="button"
            autoFocus
            onClick={() => {
              setPendingDelete(null);
              dialogRef.current?.close();
            }}
            className="rounded border border-[#DCE3E9] bg-white px-3 py-1.5 text-xs font-medium text-[#172532] hover:bg-slate-50"
          >
            Cancel
          </button>
          <button
            type="button"
            onClick={handleDeleteConfirm}
            className="rounded bg-[#DC2626] px-3 py-1.5 text-xs font-medium text-white hover:bg-red-700"
          >
            Delete Permanently
          </button>
        </div>
      </dialog>
    </div>
  );
}
