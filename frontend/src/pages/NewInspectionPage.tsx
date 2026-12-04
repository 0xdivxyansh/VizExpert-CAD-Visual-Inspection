import { useEffect, useState } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { AlertCircle, CheckCircle2, Loader2, Play, Upload } from 'lucide-react';
import { useNavigate, useSearchParams } from 'react-router-dom';
import { api, resolveApiUrl as apiResolve } from '../services/api';

const PIPELINE_STAGES = [
  { key: 'validating', label: 'Validating inputs & mask encoding' },
  { key: 'extracting', label: 'Extracting CAD stencil components' },
  { key: 'registering', label: 'Registering CAD to physical photo' },
  { key: 'comparing', label: 'Evaluating component evidence' },
  { key: 'annotating', label: 'Rendering annotations & crops' },
  { key: 'finalizing', label: 'Finalizing decision & saving' },
];

export function NewInspectionPage() {
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const [searchParams] = useSearchParams();

  const datasetsQ = useQuery({ queryKey: ['datasets'], queryFn: api.listDatasets });
  const settingsQ = useQuery({ queryKey: ['settings'], queryFn: api.getSettings });

  const [sourceTab, setSourceTab] = useState<'sample' | 'upload'>('sample');
  const [datasetId, setDatasetId] = useState<string>(searchParams.get('dataset') || '');
  const [testCaseId, setTestCaseId] = useState<string>('');
  const [inspectionMode, setInspectionMode] = useState<'cad_to_real' | 'reference_assisted'>('cad_to_real');
  const [sensitivity, setSensitivity] = useState<number>(0.5);

  const [cadFile, setCadFile] = useState<File | null>(null);
  const [realFile, setRealFile] = useState<File | null>(null);
  const [maskFile, setMaskFile] = useState<File | null>(null);
  const [jsonFile, setJsonFile] = useState<File | null>(null);
  const [refFile, setRefFile] = useState<File | null>(null);

  const [activeJobId, setActiveJobId] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const datasets = datasetsQ.data || [];
  const selectedDataset = datasets.find((d) => d.id === datasetId) || datasets[0];

  useEffect(() => {
    if (datasets.length > 0 && !datasets.some((d) => d.id === datasetId)) {
      setDatasetId(datasets[0].id);
    }
  }, [datasets, datasetId]);

  useEffect(() => {
    if (settingsQ.data) {
      setSensitivity(settingsQ.data.detection_sensitivity);
      setInspectionMode(settingsQ.data.default_inspection_mode);
    }
  }, [settingsQ.data]);

  useEffect(() => {
    if (selectedDataset && !selectedDataset.test_cases.some((t) => t.id === testCaseId)) {
      setTestCaseId(selectedDataset.test_cases[0]?.id || 'bg_00');
    }
    if (selectedDataset && !selectedDataset.has_reference_real && inspectionMode === 'reference_assisted') {
      setInspectionMode('cad_to_real');
    }
  }, [selectedDataset, testCaseId, inspectionMode]);

  const statusQ = useQuery({
    queryKey: ['inspection-status', activeJobId],
    queryFn: () => api.getInspectionStatus(activeJobId!),
    enabled: Boolean(activeJobId),
    refetchInterval: 350,
  });

  useEffect(() => {
    const st = statusQ.data;
    if (!st || !activeJobId) return;
    if (st.status === 'completed') {
      queryClient.invalidateQueries({ queryKey: ['overview'] });
      queryClient.invalidateQueries({ queryKey: ['inspections'] });
      navigate(`/inspections/${activeJobId}`);
    } else if (st.status === 'failed') {
      setErrorMsg(st.error_message || 'Inspection pipeline failed.');
      setActiveJobId(null);
      setSubmitting(false);
    }
  }, [statusQ.data, activeJobId, navigate, queryClient]);

  const selectedTestCase = selectedDataset?.test_cases.find((t) => t.id === testCaseId);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setErrorMsg(null);

    const fd = new FormData();
    fd.append('inspection_mode', inspectionMode);
    fd.append('sensitivity', String(sensitivity));

    if (sourceTab === 'sample') {
      if (!selectedDataset) return;
      fd.append('dataset_id', selectedDataset.id);
      fd.append('test_case_id', testCaseId);
    } else {
      if (!cadFile || !realFile || !maskFile || !jsonFile) {
        setErrorMsg('Please attach CAD image, real photograph, stencil mask (.bmp/.png), and JSON mapping.');
        return;
      }
      fd.append('cad_image', cadFile);
      fd.append('real_image', realFile);
      fd.append('mask_image', maskFile);
      fd.append('component_json', jsonFile);
      if (refFile && inspectionMode === 'reference_assisted') {
        fd.append('reference_image', refFile);
      }
    }

    try {
      setSubmitting(true);
      const job = await api.createInspection(fd);
      setActiveJobId(job.id);
    } catch (err) {
      setSubmitting(false);
      setErrorMsg(err instanceof Error ? err.message : 'Failed to start inspection.');
    }
  };

  const currentPct = statusQ.data?.progress_pct ?? 0;
  const currentStage = statusQ.data?.progress_stage ?? 'queued';

  return (
    <div className="mx-auto max-w-6xl space-y-5">
      <div className="grid grid-cols-1 gap-5 lg:grid-cols-3">
        {/* Left Form */}
        <form onSubmit={handleSubmit} className="space-y-4 rounded border border-[#DCE3E9] bg-white p-5 lg:col-span-2">
          <div className="flex items-center justify-between border-b border-[#DCE3E9] pb-3">
            <div>
              <h2 className="text-sm font-semibold text-[#172532]">Inspection Source & Parameters</h2>
              <p className="text-xs text-[#64748B]">Select a bundled assembly case or upload custom CAD & real inspection files.</p>
            </div>
            <div className="flex rounded border border-[#DCE3E9] bg-[#F4F6F8] p-0.5 text-xs">
              <button
                type="button"
                onClick={() => setSourceTab('sample')}
                className={`rounded px-3 py-1 font-medium ${
                  sourceTab === 'sample' ? 'bg-white text-[#172532] shadow-sm' : 'text-[#64748B]'
                }`}
              >
                Bundled Assemblies
              </button>
              <button
                type="button"
                onClick={() => setSourceTab('upload')}
                className={`rounded px-3 py-1 font-medium ${
                  sourceTab === 'upload' ? 'bg-white text-[#172532] shadow-sm' : 'text-[#64748B]'
                }`}
              >
                Custom Upload
              </button>
            </div>
          </div>

          {sourceTab === 'sample' ? (
            <div className="space-y-4">
              <div>
                <label htmlFor="dataset-select" className="block text-xs font-medium text-[#172532]">
                  Assembly Dataset
                </label>
                <select
                  id="dataset-select"
                  value={datasetId}
                  onChange={(e) => setDatasetId(e.target.value)}
                  className="mt-1 w-full rounded border border-[#DCE3E9] bg-white px-3 py-2 text-sm text-[#172532]"
                >
                  {datasets.map((d) => (
                    <option key={d.id} value={d.id}>
                      {d.name} ({d.resolution} · {d.visible_components} visible components)
                    </option>
                  ))}
                </select>
                {selectedDataset?.filename_mismatch_warning && (
                  <p className="mt-1.5 rounded border border-[#B7791F]/30 bg-[#B7791F]/10 px-2.5 py-1.5 text-xs text-[#9A6316]">
                    {selectedDataset.filename_mismatch_warning}
                  </p>
                )}
              </div>

              <div>
                <span className="block text-xs font-medium text-[#172532]">Physical Test Photograph</span>
                <div className="mt-1.5 grid grid-cols-1 gap-2 sm:grid-cols-2">
                  {(selectedDataset?.test_cases || []).map((tc) => (
                    <label
                      key={tc.id}
                      className={`flex cursor-pointer items-start gap-2.5 rounded border p-2.5 text-xs ${
                        testCaseId === tc.id
                          ? 'border-[#245B78] bg-[#245B78]/5'
                          : 'border-[#DCE3E9] bg-white hover:bg-slate-50'
                      }`}
                    >
                      <input
                        type="radio"
                        name="test_case"
                        value={tc.id}
                        checked={testCaseId === tc.id}
                        onChange={() => setTestCaseId(tc.id)}
                        className="mt-0.5 accent-[#245B78]"
                      />
                      <div>
                        <div className="font-medium text-[#172532]">{tc.name}</div>
                        <div className="mt-0.5 text-[#64748B]">{tc.description}</div>
                      </div>
                    </label>
                  ))}
                </div>
              </div>
            </div>
          ) : (
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
              <label className="block rounded border border-dashed border-[#DCE3E9] bg-[#F8FAFC] p-3 text-xs">
                <span className="flex items-center gap-1.5 font-medium text-[#172532]">
                  <Upload className="h-3.5 w-3.5 text-[#245B78]" aria-hidden="true" /> CAD Render Image *
                </span>
                <input
                  type="file"
                  accept=".png,.jpg,.jpeg,.bmp"
                  onChange={(e) => setCadFile(e.target.files?.[0] || null)}
                  className="mt-2 block w-full text-xs text-[#64748B]"
                />
              </label>

              <label className="block rounded border border-dashed border-[#DCE3E9] bg-[#F8FAFC] p-3 text-xs">
                <span className="flex items-center gap-1.5 font-medium text-[#172532]">
                  <Upload className="h-3.5 w-3.5 text-[#245B78]" aria-hidden="true" /> Real Assembly Image *
                </span>
                <input
                  type="file"
                  accept=".png,.jpg,.jpeg,.bmp"
                  onChange={(e) => setRealFile(e.target.files?.[0] || null)}
                  className="mt-2 block w-full text-xs text-[#64748B]"
                />
              </label>

              <label className="block rounded border border-dashed border-[#DCE3E9] bg-[#F8FAFC] p-3 text-xs">
                <span className="flex items-center gap-1.5 font-medium text-[#172532]">
                  <Upload className="h-3.5 w-3.5 text-[#245B78]" aria-hidden="true" /> CAD Stencil Mask (.bmp/.png) *
                </span>
                <input
                  type="file"
                  accept=".bmp,.png"
                  onChange={(e) => setMaskFile(e.target.files?.[0] || null)}
                  className="mt-2 block w-full text-xs text-[#64748B]"
                />
              </label>

              <label className="block rounded border border-dashed border-[#DCE3E9] bg-[#F8FAFC] p-3 text-xs">
                <span className="flex items-center gap-1.5 font-medium text-[#172532]">
                  <Upload className="h-3.5 w-3.5 text-[#245B78]" aria-hidden="true" /> Component Stencil JSON *
                </span>
                <input
                  type="file"
                  accept=".json"
                  onChange={(e) => setJsonFile(e.target.files?.[0] || null)}
                  className="mt-2 block w-full text-xs text-[#64748B]"
                />
              </label>
            </div>
          )}

          {/* Mode & Sensitivity */}
          <div className="grid grid-cols-1 gap-4 border-t border-[#DCE3E9] pt-4 sm:grid-cols-2">
            <div>
              <span className="block text-xs font-medium text-[#172532]">Inspection Mode</span>
              <div className="mt-1.5 space-y-2">
                <label className="flex cursor-pointer items-start gap-2 rounded border border-[#DCE3E9] p-2.5 text-xs">
                  <input
                    type="radio"
                    name="mode"
                    value="cad_to_real"
                    checked={inspectionMode === 'cad_to_real'}
                    onChange={() => setInspectionMode('cad_to_real')}
                    className="mt-0.5 accent-[#245B78]"
                  />
                  <div>
                    <div className="font-medium text-[#172532]">Mode 1: CAD-to-Real Inspection</div>
                    <div className="text-[#64748B]">Works without any golden real photograph.</div>
                  </div>
                </label>

                <label
                  className={`flex items-start gap-2 rounded border border-[#DCE3E9] p-2.5 text-xs ${
                    sourceTab === 'sample' && !selectedDataset?.has_reference_real
                      ? 'cursor-not-allowed opacity-50'
                      : 'cursor-pointer'
                  }`}
                >
                  <input
                    type="radio"
                    name="mode"
                    value="reference_assisted"
                    disabled={sourceTab === 'sample' && !selectedDataset?.has_reference_real}
                    checked={inspectionMode === 'reference_assisted'}
                    onChange={() => setInspectionMode('reference_assisted')}
                    className="mt-0.5 accent-[#245B78]"
                  />
                  <div>
                    <div className="font-medium text-[#172532]">Mode 2: Reference-Assisted Inspection</div>
                    <div className="text-[#64748B]">
                      Uses verified BG_00 real photo for enhanced rotation & damage comparison.
                    </div>
                  </div>
                </label>
              </div>
              {sourceTab === 'upload' && inspectionMode === 'reference_assisted' && (
                <label className="mt-2 block text-xs text-[#64748B]">
                  Verified Real Reference Image (optional):
                  <input
                    type="file"
                    accept=".png,.jpg,.jpeg,.bmp"
                    onChange={(e) => setRefFile(e.target.files?.[0] || null)}
                    className="mt-1 block w-full"
                  />
                </label>
              )}
            </div>

            <div>
              <label htmlFor="sensitivity-slider" className="flex items-center justify-between text-xs font-medium text-[#172532]">
                <span>Detection Sensitivity</span>
                <span className="font-mono tabular-nums text-[#245B78]">{sensitivity.toFixed(2)}</span>
              </label>
              <input
                id="sensitivity-slider"
                type="range"
                min={0.1}
                max={0.9}
                step={0.05}
                value={sensitivity}
                onChange={(e) => setSensitivity(Number(e.target.value))}
                className="mt-3 w-full accent-[#245B78]"
              />
              <div className="mt-1 flex justify-between text-[11px] text-[#64748B]">
                <span>0.10 (Tolerant)</span>
                <span>0.50 (Balanced)</span>
                <span>0.90 (Strict)</span>
              </div>
            </div>
          </div>

          {errorMsg && (
            <div role="alert" className="flex items-center gap-2 rounded border border-[#DC2626]/30 bg-[#DC2626]/10 px-3 py-2 text-xs text-[#DC2626]">
              <AlertCircle className="h-4 w-4 shrink-0" aria-hidden="true" />
              <span>{errorMsg}</span>
            </div>
          )}

          <div className="flex items-center justify-end gap-3 border-t border-[#DCE3E9] pt-3">
            <button
              type="submit"
              disabled={submitting}
              className="inline-flex items-center gap-2 rounded bg-[#245B78] px-4 py-2 text-sm font-medium text-white hover:bg-[#1C4860] disabled:opacity-60"
            >
              {submitting ? <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" /> : <Play className="h-4 w-4" aria-hidden="true" />}
              {submitting ? 'Running Inspection...' : 'Start Inspection'}
            </button>
          </div>
        </form>

        {/* Right Preview & Backend Processing Progress */}
        <div className="space-y-4">
          {sourceTab === 'sample' && selectedDataset && (
            <div className="rounded border border-[#DCE3E9] bg-white p-4">
              <h2 className="text-sm font-semibold text-[#172532]">Input Preview</h2>
              <div className="mt-3 grid grid-cols-2 gap-2">
                <div>
                  <div className="mb-1 text-[11px] font-medium text-[#64748B]">CAD Reference</div>
                  <img
                    src={apiResolve(selectedDataset.cad_preview_url)}
                    alt="CAD preview"
                    className="aspect-[4/3] w-full rounded border border-[#DCE3E9] bg-[#0B131B] object-contain"
                  />
                </div>
                <div>
                  <div className="mb-1 text-[11px] font-medium text-[#64748B]">Selected Real Image</div>
                  <img
                    src={apiResolve(selectedTestCase?.image_url || selectedDataset.real_preview_url)}
                    alt="Real assembly preview"
                    className="aspect-[4/3] w-full rounded border border-[#DCE3E9] bg-[#0B131B] object-contain"
                  />
                </div>
              </div>
              <div className="mt-3">
                <div className="mb-1 text-[11px] font-medium text-[#64748B]">CAD Stencil Mask (Channel {selectedDataset.stencil_channel})</div>
                <img
                  src={apiResolve(selectedDataset.mask_preview_url)}
                  alt="CAD mask overlay preview"
                  className="aspect-[4/3] w-full rounded border border-[#DCE3E9] bg-[#0B131B] object-contain"
                />
              </div>
            </div>
          )}

          {/* Genuine Backend Progress Panel */}
          <div className="rounded border border-[#DCE3E9] bg-white p-4">
            <div className="flex items-center justify-between">
              <h2 className="text-sm font-semibold text-[#172532]">Pipeline Execution Status</h2>
              <span className="font-mono text-xs tabular-nums text-[#245B78]">{currentPct}%</span>
            </div>
            <div className="mt-2 h-2 w-full overflow-hidden rounded bg-[#E2E8F0]">
              <div
                className="h-full bg-[#245B78] transition-all duration-200"
                style={{ width: `${currentPct}%` }}
              />
            </div>
            <ol className="mt-3 space-y-2 text-xs">
              {PIPELINE_STAGES.map((st, idx) => {
                const stageIdx = PIPELINE_STAGES.findIndex((s) => s.key === currentStage);
                const done = activeJobId && (currentStage === 'completed' || stageIdx > idx);
                const active = activeJobId && currentStage === st.key;
                return (
                  <li key={st.key} className="flex items-center gap-2">
                    {done ? (
                      <CheckCircle2 className="h-3.5 w-3.5 text-[#15803D]" aria-hidden="true" />
                    ) : active ? (
                      <Loader2 className="h-3.5 w-3.5 animate-spin text-[#245B78]" aria-hidden="true" />
                    ) : (
                      <span className="h-3.5 w-3.5 rounded-full border border-[#CBD5E1]" aria-hidden="true" />
                    )}
                    <span className={done || active ? 'font-medium text-[#172532]' : 'text-[#64748B]'}>
                      {st.label}
                    </span>
                  </li>
                );
              })}
            </ol>
          </div>
        </div>
      </div>
    </div>
  );
}
