import { useEffect, useRef, useState } from 'react';
import {
  Download,
  Eye,
  EyeOff,
  Link2,
  Maximize2,
  Minimize2,
  RotateCcw,
  ZoomIn,
  ZoomOut,
} from 'lucide-react';
import type { InspectionComponentResult } from '../types/inspection';

interface DualImageInspectorProps {
  cadImageUrl: string;
  realImageUrl: string;
  cadDownloadUrl?: string;
  realDownloadUrl?: string;
  imageWidth: number;
  imageHeight: number;
  components: InspectionComponentResult[];
  selectedStencil: number | null;
  onSelectComponent: (stencilValue: number) => void;
  defaultOpacity?: number;
  defaultAnnotationType?: 'boxes' | 'contours' | 'both';
}

type FilterMode = 'ALL' | 'PRESENT' | 'ABSENT' | 'UNCERTAIN';

function getOverlayColor(c: InspectionComponentResult): string {
  if (c.presence_status === 'ABSENT') return '#DC2626';
  if (c.presence_status === 'UNCERTAIN' || (c.presence_status === 'PRESENT' && c.anomalies.length > 0)) {
    return '#B7791F';
  }
  if (c.presence_status === 'PRESENT') return '#15803D';
  return '#64748B';
}

export function DualImageInspector({
  cadImageUrl,
  realImageUrl,
  cadDownloadUrl,
  realDownloadUrl,
  imageWidth,
  imageHeight,
  components,
  selectedStencil,
  onSelectComponent,
  defaultOpacity = 0.55,
  defaultAnnotationType = 'both',
}: DualImageInspectorProps) {
  const containerRef = useRef<HTMLDivElement>(null);
  const cadViewportRef = useRef<HTMLDivElement>(null);
  const realViewportRef = useRef<HTMLDivElement>(null);

  const [zoomCad, setZoomCad] = useState(1);
  const [panCad, setPanCad] = useState({ x: 0, y: 0 });
  const [zoomReal, setZoomReal] = useState(1);
  const [panReal, setPanReal] = useState({ x: 0, y: 0 });
  const [syncPanZoom, setSyncPanZoom] = useState(true);

  const [showBoxes, setShowBoxes] = useState(defaultAnnotationType === 'boxes' || defaultAnnotationType === 'both');
  const [showContours, setShowContours] = useState(defaultAnnotationType === 'contours' || defaultAnnotationType === 'both');
  const [showLabels, setShowLabels] = useState(true);
  const [showOriginalOnly, setShowOriginalOnly] = useState(false);
  const [opacity, setOpacity] = useState(defaultOpacity);
  const [filterMode, setFilterMode] = useState<FilterMode>('ALL');
  const [isFullscreen, setIsFullscreen] = useState(false);

  const dragState = useRef<{ panel: 'cad' | 'real'; startX: number; startY: number; origX: number; origY: number; moved: boolean } | null>(null);

  const visibleComponents = components.filter((c) => {
    if (c.visibility_status !== 'VISIBLE') return false;
    if (filterMode === 'PRESENT') return c.presence_status === 'PRESENT';
    if (filterMode === 'ABSENT') return c.presence_status === 'ABSENT';
    if (filterMode === 'UNCERTAIN') return c.presence_status === 'UNCERTAIN' || c.anomalies.length > 0;
    return true;
  });

  const applyZoom = (panel: 'cad' | 'real', delta: number) => {
    const clamp = (v: number) => Math.min(6, Math.max(0.75, Number((v + delta).toFixed(2))));
    if (syncPanZoom) {
      setZoomCad((z) => clamp(z));
      setZoomReal((z) => clamp(z));
    } else if (panel === 'cad') {
      setZoomCad((z) => clamp(z));
    } else {
      setZoomReal((z) => clamp(z));
    }
  };

  // Attach non-passive wheel listeners so zoom never triggers passive listener warnings
  useEffect(() => {
    const attach = (el: HTMLDivElement | null, panel: 'cad' | 'real') => {
      if (!el) return () => {};
      const onWheel = (e: WheelEvent) => {
        e.preventDefault();
        const delta = e.deltaY < 0 ? 0.2 : -0.2;
        const clamp = (v: number) => Math.min(6, Math.max(0.75, Number((v + delta).toFixed(2))));
        if (syncPanZoom) {
          setZoomCad((z) => clamp(z));
          setZoomReal((z) => clamp(z));
        } else if (panel === 'cad') {
          setZoomCad((z) => clamp(z));
        } else {
          setZoomReal((z) => clamp(z));
        }
      };
      el.addEventListener('wheel', onWheel, { passive: false });
      return () => el.removeEventListener('wheel', onWheel);
    };
    const cleanCad = attach(cadViewportRef.current, 'cad');
    const cleanReal = attach(realViewportRef.current, 'real');
    return () => {
      cleanCad();
      cleanReal();
    };
  }, [syncPanZoom]);

  const resetView = () => {
    setZoomCad(1);
    setZoomReal(1);
    setPanCad({ x: 0, y: 0 });
    setPanReal({ x: 0, y: 0 });
  };

  const toggleFullscreen = () => {
    if (!containerRef.current) return;
    if (!document.fullscreenElement) {
      containerRef.current.requestFullscreen?.().then(() => setIsFullscreen(true)).catch(() => {});
    } else {
      document.exitFullscreen?.().then(() => setIsFullscreen(false)).catch(() => {});
    }
  };

  const handlePointerDown = (panel: 'cad' | 'real', e: React.PointerEvent<HTMLDivElement>) => {
    if ((e.target as HTMLElement).dataset.compClick === 'true') return;
    const pan = panel === 'cad' ? panCad : panReal;
    dragState.current = { panel, startX: e.clientX, startY: e.clientY, origX: pan.x, origY: pan.y, moved: false };
    e.currentTarget.setPointerCapture(e.pointerId);
  };

  const handlePointerMove = (e: React.PointerEvent<HTMLDivElement>) => {
    if (!dragState.current) return;
    const dx = e.clientX - dragState.current.startX;
    const dy = e.clientY - dragState.current.startY;
    if (Math.hypot(dx, dy) > 3) dragState.current.moved = true;
    const next = { x: dragState.current.origX + dx, y: dragState.current.origY + dy };
    if (syncPanZoom) {
      setPanCad(next);
      setPanReal(next);
    } else if (dragState.current.panel === 'cad') {
      setPanCad(next);
    } else {
      setPanReal(next);
    }
  };

  const handlePointerUp = () => {
    dragState.current = null;
  };

  const renderPanel = (panel: 'cad' | 'real') => {
    const isCad = panel === 'cad';
    const imgUrl = isCad ? cadImageUrl : realImageUrl;
    const zoom = isCad ? zoomCad : zoomReal;
    const pan = isCad ? panCad : panReal;

    return (
      <div className="flex flex-col overflow-hidden rounded border border-[#DCE3E9] bg-[#0F1923]">
        <div className="flex items-center justify-between border-b border-[#253647] bg-[#152330] px-3 py-1.5 text-xs text-slate-200">
          <span className="font-medium tracking-wide">
            {isCad ? 'CAD REFERENCE (MASK-DERIVED)' : 'PHYSICAL ASSEMBLY PHOTOGRAPH'}
          </span>
          <span className="font-mono tabular-nums text-slate-400">
            {Math.round(zoom * 100)}%
          </span>
        </div>

        <div
          ref={isCad ? cadViewportRef : realViewportRef}
          className="relative aspect-[4/3] w-full cursor-grab overflow-hidden bg-[#0B131B] active:cursor-grabbing select-none"
          onPointerDown={(e) => handlePointerDown(panel, e)}
          onPointerMove={handlePointerMove}
          onPointerUp={handlePointerUp}
        >
          <div
            className="relative h-full w-full origin-center transition-transform duration-75 ease-out"
            style={{
              transform: `translate(${pan.x}px, ${pan.y}px) scale(${zoom})`,
            }}
          >
            <img
              src={imgUrl}
              alt={isCad ? 'CAD Reference Render' : 'Physical Assembly Photograph'}
              className="h-full w-full object-contain pointer-events-none"
              draggable={false}
            />
            {!showOriginalOnly && imageWidth > 0 && imageHeight > 0 && (
              <svg
                viewBox={`0 0 ${imageWidth} ${imageHeight}`}
                preserveAspectRatio="xMidYMid meet"
                className="absolute inset-0 h-full w-full"
                aria-label={isCad ? 'CAD component annotations' : 'Real image component annotations'}
              >
                {visibleComponents.map((comp) => {
                  const bbox = isCad ? comp.cad_bbox : comp.real_bbox;
                  const contours = isCad ? comp.cad_contours : comp.real_contours;
                  if (!bbox) return null;
                  const [x, y, w, h] = bbox;
                  const color = getOverlayColor(comp);
                  const isSelected = selectedStencil === comp.stencil_value;
                  const isStructural = comp.component_category === 'structural';
                  const strokeW = isSelected ? Math.max(8, imageWidth * 0.0028) : Math.max(4, imageWidth * 0.0014);

                  return (
                    <g
                      key={comp.stencil_value}
                      data-comp-click="true"
                      className="cursor-pointer"
                      onClick={(e) => {
                        e.stopPropagation();
                        onSelectComponent(comp.stencil_value);
                      }}
                    >
                      {showContours &&
                        !isStructural &&
                        contours.map((pts, idx) => (
                          <polygon
                            key={idx}
                            data-comp-click="true"
                            points={pts.map((p) => `${p[0]},${p[1]}`).join(' ')}
                            fill={color}
                            fillOpacity={isSelected ? Math.min(0.65, opacity + 0.15) : opacity * 0.42}
                            stroke={color}
                            strokeWidth={strokeW}
                            strokeOpacity={isSelected ? 1 : Math.max(0.45, opacity)}
                          />
                        ))}

                      {showBoxes && (
                        <rect
                          data-comp-click="true"
                          x={x}
                          y={y}
                          width={w}
                          height={h}
                          fill="transparent"
                          stroke={color}
                          strokeWidth={isStructural && !isSelected ? Math.max(2, strokeW * 0.6) : strokeW}
                          strokeDasharray={comp.presence_status === 'ABSENT' ? `${strokeW * 3} ${strokeW * 1.5}` : undefined}
                          strokeOpacity={isSelected ? 1 : Math.max(0.55, opacity)}
                        />
                      )}

                      {isSelected && (
                        <rect
                          x={Math.max(0, x - strokeW * 1.5)}
                          y={Math.max(0, y - strokeW * 1.5)}
                          width={w + strokeW * 3}
                          height={h + strokeW * 3}
                          fill="none"
                          stroke="#FFFFFF"
                          strokeWidth={Math.max(3, strokeW * 0.8)}
                        />
                      )}

                      {showLabels && (!isStructural || isSelected) && (() => {
                        // Place washer labels below bbox so concentric bolt+washer labels never overlap
                        const labelH = Math.round(imageWidth * 0.016);
                        const isWasher = comp.component_category === 'washer';
                        const labelY = isWasher
                          ? Math.min(imageHeight - labelH - 4, y + h + 6)
                          : Math.max(4, y - labelH - 4);
                        const textY = labelY + Math.round(labelH * 0.72);
                        const boxW = Math.min(
                          imageWidth - x,
                          Math.max(180, comp.name.slice(0, 18).length * imageWidth * 0.0075 + 75),
                        );
                        return (
                          <g data-comp-click="true">
                            <rect
                              x={x}
                              y={labelY}
                              width={boxW}
                              height={labelH}
                              rx={4}
                              fill={isSelected ? '#152330' : color}
                              fillOpacity={0.92}
                            />
                            <text
                              x={x + 8}
                              y={textY}
                              fill="#FFFFFF"
                              fontSize={Math.round(imageWidth * 0.0105)}
                              fontWeight={600}
                              fontFamily="Inter, system-ui, sans-serif"
                            >
                              #{comp.stencil_value} {comp.name.slice(0, 18)}
                            </text>
                          </g>
                        );
                      })()}
                    </g>
                  );
                })}
              </svg>
            )}
          </div>
        </div>
      </div>
    );
  };

  return (
    <div ref={containerRef} className="rounded border border-[#DCE3E9] bg-white shadow-sm">
      {/* Inspection Toolbar */}
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[#DCE3E9] bg-[#F8FAFC] px-3 py-2">
        <div className="flex flex-wrap items-center gap-1.5">
          <button
            type="button"
            onClick={() => applyZoom('cad', 0.25)}
            className="inline-flex items-center gap-1 rounded border border-[#DCE3E9] bg-white px-2.5 py-1 text-xs font-medium text-[#172532] hover:bg-slate-50"
            title="Zoom in"
          >
            <ZoomIn className="h-3.5 w-3.5" aria-hidden="true" /> Zoom In
          </button>
          <button
            type="button"
            onClick={() => applyZoom('cad', -0.25)}
            className="inline-flex items-center gap-1 rounded border border-[#DCE3E9] bg-white px-2.5 py-1 text-xs font-medium text-[#172532] hover:bg-slate-50"
            title="Zoom out"
          >
            <ZoomOut className="h-3.5 w-3.5" aria-hidden="true" /> Zoom Out
          </button>
          <button
            type="button"
            onClick={resetView}
            className="inline-flex items-center gap-1 rounded border border-[#DCE3E9] bg-white px-2.5 py-1 text-xs font-medium text-[#172532] hover:bg-slate-50"
            title="Fit and reset view"
          >
            <RotateCcw className="h-3.5 w-3.5" aria-hidden="true" /> Fit / Reset
          </button>
          <button
            type="button"
            onClick={() => setSyncPanZoom((v) => !v)}
            aria-pressed={syncPanZoom}
            className={`inline-flex items-center gap-1 rounded border px-2.5 py-1 text-xs font-medium ${
              syncPanZoom
                ? 'border-[#245B78] bg-[#245B78] text-white'
                : 'border-[#DCE3E9] bg-white text-[#172532] hover:bg-slate-50'
            }`}
          >
            <Link2 className="h-3.5 w-3.5" aria-hidden="true" /> Sync Pan/Zoom
          </button>
          <button
            type="button"
            onClick={toggleFullscreen}
            className="inline-flex items-center gap-1 rounded border border-[#DCE3E9] bg-white px-2.5 py-1 text-xs font-medium text-[#172532] hover:bg-slate-50"
          >
            {isFullscreen ? <Minimize2 className="h-3.5 w-3.5" aria-hidden="true" /> : <Maximize2 className="h-3.5 w-3.5" aria-hidden="true" />}
            {isFullscreen ? 'Exit Fullscreen' : 'Fullscreen'}
          </button>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <div className="flex items-center rounded border border-[#DCE3E9] bg-white p-0.5 text-xs">
            {(['ALL', 'PRESENT', 'ABSENT', 'UNCERTAIN'] as FilterMode[]).map((mode) => (
              <button
                key={mode}
                type="button"
                onClick={() => setFilterMode(mode)}
                className={`rounded px-2 py-0.5 font-medium ${
                  filterMode === mode ? 'bg-[#152330] text-white' : 'text-[#64748B] hover:text-[#172532]'
                }`}
              >
                {mode === 'ALL' ? 'All' : mode === 'UNCERTAIN' ? 'Review/Uncertain' : mode.charAt(0) + mode.slice(1).toLowerCase()}
              </button>
            ))}
          </div>

          <button
            type="button"
            onClick={() => setShowBoxes((v) => !v)}
            aria-pressed={showBoxes}
            className={`rounded border px-2 py-1 text-xs font-medium ${
              showBoxes && !showOriginalOnly ? 'border-[#245B78] bg-[#245B78]/10 text-[#245B78]' : 'border-[#DCE3E9] bg-white text-[#64748B]'
            }`}
          >
            Boxes
          </button>
          <button
            type="button"
            onClick={() => setShowContours((v) => !v)}
            aria-pressed={showContours}
            className={`rounded border px-2 py-1 text-xs font-medium ${
              showContours && !showOriginalOnly ? 'border-[#245B78] bg-[#245B78]/10 text-[#245B78]' : 'border-[#DCE3E9] bg-white text-[#64748B]'
            }`}
          >
            Contours
          </button>
          <button
            type="button"
            onClick={() => setShowLabels((v) => !v)}
            aria-pressed={showLabels}
            className={`rounded border px-2 py-1 text-xs font-medium ${
              showLabels && !showOriginalOnly ? 'border-[#245B78] bg-[#245B78]/10 text-[#245B78]' : 'border-[#DCE3E9] bg-white text-[#64748B]'
            }`}
          >
            Labels
          </button>
          <button
            type="button"
            onClick={() => setShowOriginalOnly((v) => !v)}
            aria-pressed={showOriginalOnly}
            className={`inline-flex items-center gap-1 rounded border px-2 py-1 text-xs font-medium ${
              showOriginalOnly ? 'border-[#152330] bg-[#152330] text-white' : 'border-[#DCE3E9] bg-white text-[#172532]'
            }`}
          >
            {showOriginalOnly ? <EyeOff className="h-3.5 w-3.5" aria-hidden="true" /> : <Eye className="h-3.5 w-3.5" aria-hidden="true" />}
            Original Only
          </button>

          <label htmlFor="overlay-opacity" className="flex items-center gap-1.5 text-xs text-[#64748B]">
            <span>Opacity</span>
            <input
              id="overlay-opacity"
              name="overlay_opacity"
              type="range"
              min={0.15}
              max={1}
              step={0.05}
              value={opacity}
              onChange={(e) => setOpacity(Number(e.target.value))}
              className="w-20 accent-[#245B78]"
              aria-label="Overlay opacity"
            />
          </label>

          {cadDownloadUrl && (
            <a
              href={cadDownloadUrl}
              download="cad_annotated.jpg"
              className="inline-flex items-center gap-1 rounded border border-[#DCE3E9] bg-white px-2 py-1 text-xs font-medium text-[#172532] hover:bg-slate-50"
            >
              <Download className="h-3.5 w-3.5" aria-hidden="true" /> CAD
            </a>
          )}
          {realDownloadUrl && (
            <a
              href={realDownloadUrl}
              download="real_annotated.jpg"
              className="inline-flex items-center gap-1 rounded border border-[#DCE3E9] bg-white px-2 py-1 text-xs font-medium text-[#172532] hover:bg-slate-50"
            >
              <Download className="h-3.5 w-3.5" aria-hidden="true" /> Real
            </a>
          )}
        </div>
      </div>

      {/* Dual Viewports */}
      <div className="grid grid-cols-1 gap-3 p-3 lg:grid-cols-2">
        {renderPanel('cad')}
        {renderPanel('real')}
      </div>

      {/* Color Legend Bar */}
      <div className="flex flex-wrap items-center justify-between gap-2 border-t border-[#DCE3E9] bg-[#F8FAFC] px-3 py-1.5 text-xs text-[#64748B]">
        <div className="flex flex-wrap items-center gap-4">
          <span className="inline-flex items-center gap-1.5">
            <span className="h-2.5 w-2.5 rounded-sm bg-[#15803D]" aria-hidden="true" /> Present
          </span>
          <span className="inline-flex items-center gap-1.5">
            <span className="h-2.5 w-2.5 rounded-sm bg-[#DC2626]" aria-hidden="true" /> Absent (dashed)
          </span>
          <span className="inline-flex items-center gap-1.5">
            <span className="h-2.5 w-2.5 rounded-sm bg-[#B7791F]" aria-hidden="true" /> Uncertain / Anomaly
          </span>
          <span className="inline-flex items-center gap-1.5">
            <span className="h-2.5 w-2.5 rounded-sm bg-[#64748B]" aria-hidden="true" /> Not Visible (excluded)
          </span>
        </div>
        <span>Click any component highlight to inspect details · Drag to pan · Scroll to zoom</span>
      </div>
    </div>
  );
}
