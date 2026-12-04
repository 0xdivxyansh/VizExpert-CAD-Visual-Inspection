import { useQuery } from '@tanstack/react-query';
import { ArrowRight, CheckCircle2, Database, FileSearch, PlaySquare, ShieldAlert } from 'lucide-react';
import { Link } from 'react-router-dom';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { DecisionBadge } from '../components/StatusBadge';
import { api } from '../services/api';

export function OverviewPage() {
  const overviewQ = useQuery({ queryKey: ['overview'], queryFn: api.overview });
  const datasetsQ = useQuery({ queryKey: ['datasets'], queryFn: api.listDatasets });

  const overview = overviewQ.data;
  const datasets = datasetsQ.data || [];

  const nonZeroStatus = (overview?.status_distribution || []).filter((d) => d.value > 0);

  return (
    <div className="space-y-5">
      {/* KPI Summary Strip */}
      <section aria-label="Inspection summary metrics" className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        <div className="rounded border border-[#DCE3E9] bg-white p-4">
          <div className="text-xs font-medium uppercase tracking-wide text-[#64748B]">Total Inspections</div>
          <div className="mt-1 text-2xl font-semibold tabular-nums text-[#172532]">
            {overview?.total_inspections ?? 0}
          </div>
          <div className="mt-1 text-xs text-[#64748B] tabular-nums">
            {overview?.total_components_evaluated ?? 0} visible parts evaluated
          </div>
        </div>

        <div className="rounded border border-[#DCE3E9] bg-white p-4">
          <div className="flex items-center justify-between text-xs font-medium uppercase tracking-wide text-[#64748B]">
            <span>Passed</span>
            <CheckCircle2 className="h-4 w-4 text-[#15803D]" aria-hidden="true" />
          </div>
          <div className="mt-1 text-2xl font-semibold tabular-nums text-[#15803D]">
            {overview?.passed_count ?? 0}
          </div>
          <div className="mt-1 text-xs text-[#64748B] tabular-nums">
            {overview?.total_present_findings ?? 0} present components
          </div>
        </div>

        <div className="rounded border border-[#DCE3E9] bg-white p-4">
          <div className="flex items-center justify-between text-xs font-medium uppercase tracking-wide text-[#64748B]">
            <span>Failed (Missing Parts)</span>
            <ShieldAlert className="h-4 w-4 text-[#DC2626]" aria-hidden="true" />
          </div>
          <div className="mt-1 text-2xl font-semibold tabular-nums text-[#DC2626]">
            {overview?.failed_count ?? 0}
          </div>
          <div className="mt-1 text-xs text-[#64748B] tabular-nums">
            {overview?.total_absent_findings ?? 0} absent component findings
          </div>
        </div>

        <div className="rounded border border-[#DCE3E9] bg-white p-4">
          <div className="flex items-center justify-between text-xs font-medium uppercase tracking-wide text-[#64748B]">
            <span>Requires Review</span>
            <FileSearch className="h-4 w-4 text-[#B7791F]" aria-hidden="true" />
          </div>
          <div className="mt-1 text-2xl font-semibold tabular-nums text-[#B7791F]">
            {overview?.review_count ?? 0}
          </div>
          <div className="mt-1 text-xs text-[#64748B] tabular-nums">
            {overview?.total_anomaly_findings ?? 0} anomalies · {overview?.total_uncertain_findings ?? 0} uncertain
          </div>
        </div>
      </section>

      {/* Empty State vs Charts */}
      {overviewQ.isLoading ? (
        <div className="rounded border border-[#DCE3E9] bg-white p-6 text-xs text-[#64748B]">
          Loading persisted inspection metrics...
        </div>
      ) : !overview || overview.total_inspections === 0 ? (
        <div className="rounded border border-[#DCE3E9] bg-white p-8 text-center">
          <PlaySquare className="mx-auto h-9 w-9 text-[#245B78]" aria-hidden="true" />
          <h2 className="mt-3 text-base font-semibold text-[#172532]">No Completed Inspections Recorded Yet</h2>
          <p className="mx-auto mt-1 max-w-lg text-sm text-[#64748B]">
            Run an inspection on one of the bundled mechanical assemblies or upload your own CAD render, mask, JSON
            mapping, and physical photograph to populate real SQLite metrics.
          </p>
          <div className="mt-4">
            <Link
              to="/new"
              className="inline-flex items-center gap-2 rounded bg-[#245B78] px-4 py-2 text-sm font-medium text-white hover:bg-[#1C4860]"
            >
              Start First Inspection
              <ArrowRight className="h-4 w-4" aria-hidden="true" />
            </Link>
          </div>
        </div>
      ) : (
        <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
          <div className="rounded border border-[#DCE3E9] bg-white p-4">
            <h2 className="text-sm font-semibold text-[#172532]">Component Findings Distribution</h2>
            <p className="text-xs text-[#64748B]">Aggregated across all persisted inspections in SQLite</p>
            <div className="mt-3 h-56 w-full">
              {nonZeroStatus.length > 0 ? (
                <ResponsiveContainer width="100%" height="100%">
                  <PieChart>
                    <Pie
                      data={nonZeroStatus}
                      dataKey="value"
                      nameKey="name"
                      innerRadius={52}
                      outerRadius={82}
                      paddingAngle={2}
                    >
                      {nonZeroStatus.map((entry) => (
                        <Cell key={entry.name} fill={entry.color} />
                      ))}
                    </Pie>
                    <Tooltip />
                  </PieChart>
                </ResponsiveContainer>
              ) : (
                <div className="flex h-full items-center justify-center text-xs text-[#64748B]">No findings yet</div>
              )}
            </div>
            <div className="mt-2 flex flex-wrap justify-center gap-4 text-xs">
              {nonZeroStatus.map((d) => (
                <span key={d.name} className="inline-flex items-center gap-1.5 tabular-nums">
                  <span className="h-2.5 w-2.5 rounded-sm" style={{ backgroundColor: d.color }} aria-hidden="true" />
                  {d.name}: <strong>{d.value}</strong>
                </span>
              ))}
            </div>
          </div>

          <div className="rounded border border-[#DCE3E9] bg-white p-4">
            <h2 className="text-sm font-semibold text-[#172532]">Findings by Assembly Dataset</h2>
            <p className="text-xs text-[#64748B]">Present vs. absent vs. anomalous component counts</p>
            <div className="mt-3 h-64 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={overview?.defect_by_dataset || []} margin={{ top: 10, right: 16, left: -12, bottom: 5 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                  <XAxis dataKey="dataset" tick={{ fontSize: 12, fill: '#475569' }} />
                  <YAxis tick={{ fontSize: 12, fill: '#475569' }} />
                  <Tooltip />
                  <Bar dataKey="present" name="Present" fill="#15803D" radius={[2, 2, 0, 0]} />
                  <Bar dataKey="absent" name="Absent" fill="#DC2626" radius={[2, 2, 0, 0]} />
                  <Bar dataKey="anomalies" name="Anomalies" fill="#B7791F" radius={[2, 2, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </div>
        </div>
      )}

      {/* Bundled Datasets & Recent History */}
      <div className="grid grid-cols-1 gap-4 xl:grid-cols-3">
        <div className="rounded border border-[#DCE3E9] bg-white p-4 xl:col-span-1">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-semibold text-[#172532]">Bundled Assembly Datasets</h2>
            <Database className="h-4 w-4 text-[#64748B]" aria-hidden="true" />
          </div>
          <div className="mt-3 space-y-3">
            {datasets.map((ds) => (
              <div key={ds.id} className="rounded border border-[#DCE3E9] bg-[#F8FAFC] p-3">
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <div className="flex flex-wrap items-center gap-1.5">
                      <span className="text-sm font-medium text-[#172532]">{ds.name}</span>
                      {ds.is_synthetic && (
                        <span className="rounded border border-[#245B78]/30 bg-[#245B78]/10 px-1.5 py-0.5 text-[10px] font-semibold uppercase tracking-wide text-[#245B78]">
                          Synthetic Demo
                        </span>
                      )}
                    </div>
                    <div className="mt-0.5 text-xs text-[#64748B] tabular-nums">
                      {ds.resolution} · {ds.visible_components}/{ds.total_json_components} visible · Channel {ds.stencil_channel}
                    </div>
                  </div>
                </div>
                <div className="mt-2.5 flex flex-wrap gap-2">
                  <Link
                    to={`/new?dataset=${encodeURIComponent(ds.id)}`}
                    className="rounded bg-[#245B78] px-2.5 py-1 text-xs font-medium text-white hover:bg-[#1C4860]"
                  >
                    Inspect
                  </Link>
                  <Link
                    to={`/explorer?dataset=${encodeURIComponent(ds.id)}`}
                    className="rounded border border-[#DCE3E9] bg-white px-2.5 py-1 text-xs font-medium text-[#172532] hover:bg-slate-50"
                  >
                    Explore Components
                  </Link>
                </div>
              </div>
            ))}
          </div>
        </div>

        <div className="rounded border border-[#DCE3E9] bg-white p-4 xl:col-span-2">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-semibold text-[#172532]">Recent Inspections</h2>
            <Link to="/history" className="text-xs font-medium text-[#245B78] hover:underline">
              View All History
            </Link>
          </div>
          <div className="mt-3 overflow-x-auto">
            <table className="w-full border-collapse text-left text-xs">
              <thead>
                <tr className="border-b border-[#DCE3E9] text-[#64748B]">
                  <th scope="col" className="py-2 pr-3 font-medium">ID</th>
                  <th scope="col" className="py-2 pr-3 font-medium">Dataset / Image</th>
                  <th scope="col" className="py-2 pr-3 font-medium">Mode</th>
                  <th scope="col" className="py-2 pr-3 font-medium">Present / Absent</th>
                  <th scope="col" className="py-2 pr-3 font-medium">Decision</th>
                  <th scope="col" className="py-2 text-right font-medium">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#DCE3E9]">
                {(overview?.recent_inspections || []).length === 0 ? (
                  <tr>
                    <td colSpan={6} className="py-6 text-center text-[#64748B]">
                      No inspection records yet.
                    </td>
                  </tr>
                ) : (
                  overview?.recent_inspections.map((item) => (
                    <tr key={item.id} className="hover:bg-slate-50">
                      <td className="py-2 pr-3 font-mono tabular-nums text-[#172532]">{item.id}</td>
                      <td className="py-2 pr-3">
                        <div className="font-medium text-[#172532]">{item.test_image_name}</div>
                        <div className="text-[11px] text-[#64748B]">{item.dataset_name}</div>
                      </td>
                      <td className="py-2 pr-3 text-[#64748B]">{item.inspection_mode}</td>
                      <td className="py-2 pr-3 tabular-nums">
                        <span className="text-[#15803D] font-medium">{item.present_count}</span> /{' '}
                        <span className="text-[#DC2626] font-medium">{item.absent_count}</span>
                      </td>
                      <td className="py-2 pr-3">
                        <DecisionBadge decision={item.overall_decision} />
                      </td>
                      <td className="py-2 text-right">
                        <Link
                          to={`/inspections/${item.id}`}
                          className="font-medium text-[#245B78] hover:underline"
                        >
                          Open
                        </Link>
                      </td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>
        </div>
      </div>
    </div>
  );
}
