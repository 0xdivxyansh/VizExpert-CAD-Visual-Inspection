import { describe, expect, it, vi } from 'vitest';
import { fireEvent, render, screen } from '@testing-library/react';
import { DualImageInspector } from '../components/DualImageInspector';
import { DecisionBadge, PresenceBadge } from '../components/StatusBadge';
import type { InspectionComponentResult } from '../types/inspection';

const MOCK_COMPONENTS: InspectionComponentResult[] = [
  {
    name: 'Bolts_M8_1',
    stencil_value: 31,
    node_id: 0,
    component_category: 'fastener',
    visibility_status: 'VISIBLE',
    presence_status: 'ABSENT',
    anomalies: [],
    evidence_score: 0.21,
    raw_pixel_area: 12333,
    clean_pixel_area: 12333,
    region_count: 1,
    cad_bbox: [1766, 658, 123, 134],
    real_bbox: [1764, 667, 123, 134],
    cad_centroid: [1827.6, 724.8],
    real_centroid: [1825.6, 733.8],
    cad_contours: [[[1766, 658], [1888, 658], [1888, 791], [1766, 791]]],
    real_contours: [[[1764, 667], [1886, 667], [1886, 800], [1764, 800]]],
    detection_explanation: 'Absent: empty circular mounting hole.',
    registration_quality: 0.6,
    measurement_availability: 'UNAVAILABLE',
    geometry: { availability_reason: 'Component absent' },
    features: { ring_edge_recall: 0.2 },
  },
  {
    name: 'Bolts_M8_4',
    stencil_value: 28,
    node_id: 0,
    component_category: 'fastener',
    visibility_status: 'VISIBLE',
    presence_status: 'PRESENT',
    anomalies: [],
    evidence_score: 0.89,
    raw_pixel_area: 11937,
    clean_pixel_area: 11900,
    region_count: 1,
    cad_bbox: [1080, 1167, 116, 135],
    real_bbox: [1078, 1176, 116, 135],
    cad_centroid: [1136, 1234.6],
    real_centroid: [1134, 1243.6],
    cad_contours: [[[1080, 1167], [1195, 1167], [1195, 1301], [1080, 1301]]],
    real_contours: [[[1078, 1176], [1193, 1176], [1193, 1310], [1078, 1310]]],
    detection_explanation: 'Present: boundary edge recall 0.88.',
    registration_quality: 0.6,
    measurement_availability: 'AVAILABLE',
    geometry: { displacement_px: 2.1, size_deviation_pct: 1.5 },
    features: { ring_edge_recall: 0.88 },
  },
];

describe('Status badges and DualImageInspector', () => {
  it('renders accessible text + status labels for all states', () => {
    render(
      <div>
        <PresenceBadge status="PRESENT" />
        <PresenceBadge status="PRESENT" anomalies={['POSSIBLE_DAMAGE']} />
        <PresenceBadge status="ABSENT" />
        <PresenceBadge status="UNCERTAIN" />
        <PresenceBadge status="NOT_VISIBLE" />
        <DecisionBadge decision="FAIL" />
      </div>,
    );
    expect(screen.getByText('PRESENT')).toBeInTheDocument();
    expect(screen.getByText('PRESENT (ANOMALY)')).toBeInTheDocument();
    expect(screen.getByText('ABSENT')).toBeInTheDocument();
    expect(screen.getByText('UNCERTAIN')).toBeInTheDocument();
    expect(screen.getByText('NOT VISIBLE')).toBeInTheDocument();
    expect(screen.getByText('FAIL')).toBeInTheDocument();
  });

  it('supports zoom, overlay toggles, filters, and component click selection', () => {
    const onSelect = vi.fn();
    render(
      <DualImageInspector
        cadImageUrl="/cad.jpg"
        realImageUrl="/real.jpg"
        imageWidth={2902}
        imageHeight={2176}
        components={MOCK_COMPONENTS}
        selectedStencil={31}
        onSelectComponent={onSelect}
      />,
    );

    // Zoom in updates percentage readout
    fireEvent.click(screen.getByRole('button', { name: /zoom in/i }));
    expect(screen.getAllByText('125%').length).toBeGreaterThanOrEqual(2);

    // Toggle Original Only hides SVG annotations
    const origBtn = screen.getByRole('button', { name: /original only/i });
    fireEvent.click(origBtn);
    expect(screen.queryByLabelText('CAD component annotations')).not.toBeInTheDocument();
    fireEvent.click(origBtn);
    expect(screen.getByLabelText('CAD component annotations')).toBeInTheDocument();

    // Filter Absent Only
    fireEvent.click(screen.getByRole('button', { name: /^Absent$/i }));
    expect(screen.queryByText(/#28 Bolts_M8_4/)).not.toBeInTheDocument();
    expect(screen.getAllByText(/#31 Bolts_M8_1/).length).toBeGreaterThanOrEqual(1);

    // Click annotation triggers selection callback
    const labelText = screen.getAllByText(/#31 Bolts_M8_1/)[0];
    fireEvent.click(labelText);
    expect(onSelect).toHaveBeenCalledWith(31);
  });
});
