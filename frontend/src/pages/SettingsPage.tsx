import { useEffect, useState } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { CheckCircle2, RotateCcw, Save } from 'lucide-react';
import { api } from '../services/api';
import type { AppSettings } from '../types/inspection';

export function SettingsPage() {
  const queryClient = useQueryClient();
  const settingsQ = useQuery({ queryKey: ['settings'], queryFn: api.getSettings });
  const [form, setForm] = useState<AppSettings | null>(null);
  const [savedToast, setSavedToast] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    if (settingsQ.data) setForm(settingsQ.data);
  }, [settingsQ.data]);

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!form) return;
    setSaving(true);
    setSavedToast(null);
    try {
      const updated = await api.updateSettings(form);
      setForm(updated);
      queryClient.setQueryData(['settings'], updated);
      setSavedToast('Settings saved to SQLite and applied to future inspections.');
    } finally {
      setSaving(false);
    }
  };

  const handleReset = async () => {
    setSaving(true);
    setSavedToast(null);
    try {
      const defaults = await api.resetSettings();
      setForm(defaults);
      queryClient.setQueryData(['settings'], defaults);
      setSavedToast('Settings restored to engineering defaults.');
    } finally {
      setSaving(false);
    }
  };

  if (!form) {
    return <div className="rounded border border-[#DCE3E9] bg-white p-6 text-xs text-[#64748B]">Loading settings...</div>;
  }

  return (
    <form onSubmit={handleSave} className="mx-auto max-w-4xl space-y-5">
      <div className="rounded border border-[#DCE3E9] bg-white p-5">
        <div className="border-b border-[#DCE3E9] pb-3">
          <h2 className="text-sm font-semibold text-[#172532]">Detection & Registration Parameters</h2>
          <p className="text-xs text-[#64748B]">All thresholds listed below directly govern backend CV execution and workspace defaults.</p>
        </div>

        <div className="mt-4 grid grid-cols-1 gap-4 sm:grid-cols-2">
          <label className="block text-xs">
            <span className="flex justify-between font-medium text-[#172532]">
              <span>Detection Sensitivity</span>
              <span className="font-mono tabular-nums text-[#245B78]">{form.detection_sensitivity.toFixed(2)}</span>
            </span>
            <input
              type="range"
              min={0.1}
              max={0.9}
              step={0.05}
              value={form.detection_sensitivity}
              onChange={(e) => setForm({ ...form, detection_sensitivity: Number(e.target.value) })}
              className="mt-2 w-full accent-[#245B78]"
            />
          </label>

          <label className="block text-xs">
            <span className="flex justify-between font-medium text-[#172532]">
              <span>Registration Reliability Threshold</span>
              <span className="font-mono tabular-nums text-[#245B78]">{form.registration_quality_threshold.toFixed(2)}</span>
            </span>
            <input
              type="range"
              min={0.15}
              max={0.85}
              step={0.05}
              value={form.registration_quality_threshold}
              onChange={(e) => setForm({ ...form, registration_quality_threshold: Number(e.target.value) })}
              className="mt-2 w-full accent-[#245B78]"
            />
          </label>

          <label className="block text-xs">
            <span className="font-medium text-[#172532]">Minimum Inspectable Component Area (px)</span>
            <input
              type="number"
              min={25}
              max={5000}
              value={form.min_inspectable_area}
              onChange={(e) => setForm({ ...form, min_inspectable_area: Number(e.target.value) })}
              className="mt-1 w-full rounded border border-[#DCE3E9] px-3 py-1.5 font-mono text-xs"
            />
          </label>

          <label className="block text-xs">
            <span className="font-medium text-[#172532]">Default Inspection Mode</span>
            <select
              value={form.default_inspection_mode}
              onChange={(e) =>
                setForm({ ...form, default_inspection_mode: e.target.value as AppSettings['default_inspection_mode'] })
              }
              className="mt-1 w-full rounded border border-[#DCE3E9] bg-white px-3 py-1.5 text-xs"
            >
              <option value="cad_to_real">Mode 1: CAD-to-Real Inspection</option>
              <option value="reference_assisted">Mode 2: Reference-Assisted Inspection</option>
            </select>
          </label>
        </div>
      </div>

      <div className="rounded border border-[#DCE3E9] bg-white p-5">
        <h2 className="border-b border-[#DCE3E9] pb-2 text-sm font-semibold text-[#172532]">
          Workspace Overlay & Experimental 2D Tolerances
        </h2>

        <div className="mt-4 grid grid-cols-1 gap-4 sm:grid-cols-2">
          <label className="block text-xs">
            <span className="flex justify-between font-medium text-[#172532]">
              <span>Default Overlay Opacity</span>
              <span className="font-mono tabular-nums text-[#245B78]">{Math.round(form.overlay_opacity * 100)}%</span>
            </span>
            <input
              type="range"
              min={0.15}
              max={1}
              step={0.05}
              value={form.overlay_opacity}
              onChange={(e) => setForm({ ...form, overlay_opacity: Number(e.target.value) })}
              className="mt-2 w-full accent-[#245B78]"
            />
          </label>

          <label className="block text-xs">
            <span className="font-medium text-[#172532]">Default Annotation Type</span>
            <select
              value={form.default_annotation_type}
              onChange={(e) =>
                setForm({ ...form, default_annotation_type: e.target.value as AppSettings['default_annotation_type'] })
              }
              className="mt-1 w-full rounded border border-[#DCE3E9] bg-white px-3 py-1.5 text-xs"
            >
              <option value="both">Boxes + Contours</option>
              <option value="boxes">Bounding Boxes Only</option>
              <option value="contours">Component Contours Only</option>
            </select>
          </label>

          <label className="block text-xs">
            <span className="font-medium text-[#172532]">Max 2D Centroid Displacement (px)</span>
            <input
              type="number"
              min={1}
              max={150}
              step={1}
              value={form.max_displacement_px}
              onChange={(e) => setForm({ ...form, max_displacement_px: Number(e.target.value) })}
              className="mt-1 w-full rounded border border-[#DCE3E9] px-3 py-1.5 font-mono text-xs"
            />
          </label>

          <label className="block text-xs">
            <span className="font-medium text-[#172532]">Max Relative Size Deviation (%)</span>
            <input
              type="number"
              min={1}
              max={100}
              step={1}
              value={form.max_size_deviation_pct}
              onChange={(e) => setForm({ ...form, max_size_deviation_pct: Number(e.target.value) })}
              className="mt-1 w-full rounded border border-[#DCE3E9] px-3 py-1.5 font-mono text-xs"
            />
          </label>

          <label className="block text-xs">
            <span className="font-medium text-[#172532]">Max Orientation Delta (deg)</span>
            <input
              type="number"
              min={1}
              max={90}
              step={1}
              value={form.max_orientation_delta_deg}
              onChange={(e) => setForm({ ...form, max_orientation_delta_deg: Number(e.target.value) })}
              className="mt-1 w-full rounded border border-[#DCE3E9] px-3 py-1.5 font-mono text-xs"
            />
          </label>
        </div>
      </div>

      {savedToast && (
        <div role="status" className="flex items-center gap-2 rounded border border-[#15803D]/30 bg-[#15803D]/10 px-3 py-2 text-xs text-[#15803D]">
          <CheckCircle2 className="h-4 w-4" aria-hidden="true" />
          <span>{savedToast}</span>
        </div>
      )}

      <div className="flex items-center justify-end gap-2">
        <button
          type="button"
          onClick={handleReset}
          disabled={saving}
          className="inline-flex items-center gap-1.5 rounded border border-[#DCE3E9] bg-white px-3 py-2 text-xs font-medium text-[#172532] hover:bg-slate-50"
        >
          <RotateCcw className="h-3.5 w-3.5" aria-hidden="true" />
          Reset to Defaults
        </button>
        <button
          type="submit"
          disabled={saving}
          className="inline-flex items-center gap-1.5 rounded bg-[#245B78] px-4 py-2 text-xs font-medium text-white hover:bg-[#1C4860]"
        >
          <Save className="h-3.5 w-3.5" aria-hidden="true" />
          Save Settings
        </button>
      </div>
    </form>
  );
}
