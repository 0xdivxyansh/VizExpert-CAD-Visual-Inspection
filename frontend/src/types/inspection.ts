export type PresenceStatus = 'PRESENT' | 'ABSENT' | 'UNCERTAIN' | 'NOT_VISIBLE';
export type OverallDecision = 'PASS' | 'REVIEW' | 'FAIL';

export interface SampleTestCase {
  id: string;
  name: string;
  filename: string;
  description: string;
  image_url: string;
}

export interface DatasetSummary {
  id: string;
  name: string;
  description: string;
  resolution: string;
  total_json_components: number;
  visible_components: number;
  not_visible_components: number;
  stencil_channel: string;
  filename_mismatch_warning?: string | null;
  has_reference_real: boolean;
  is_synthetic?: boolean;
  cad_preview_url: string;
  real_preview_url: string;
  mask_preview_url: string;
  test_cases: SampleTestCase[];
}

export interface DatasetComponentItem {
  stencil_value: number;
  node_id: number;
  name: string;
  component_category: string;
  visibility_status: 'VISIBLE' | 'NOT_VISIBLE';
  visibility_reason: string;
  raw_pixel_area: number;
  clean_pixel_area: number;
  region_count: number;
  bbox: number[] | null;
  centroid: number[] | null;
  thumbnail_url: string | null;
}

export interface DatasetDetail extends DatasetSummary {
  components: DatasetComponentItem[];
}

export interface ComponentGeometry {
  availability_reason?: string;
  dx_px?: number | null;
  dy_px?: number | null;
  displacement_px?: number | null;
  cad_width_px?: number | null;
  cad_height_px?: number | null;
  observed_width_px?: number | null;
  observed_height_px?: number | null;
  size_deviation_pct?: number | null;
  cad_orientation_deg?: number | null;
  observed_orientation_deg?: number | null;
  orientation_delta_deg?: number | null;
  tolerance_violations?: string[];
}

export interface InspectionComponentResult {
  name: string;
  stencil_value: number;
  node_id: number;
  component_category: string;
  visibility_status: 'VISIBLE' | 'NOT_VISIBLE';
  presence_status: PresenceStatus;
  anomalies: string[];
  evidence_score: number;
  raw_pixel_area: number;
  clean_pixel_area: number;
  region_count: number;
  cad_bbox: number[] | null;
  real_bbox: number[] | null;
  cad_centroid: number[] | null;
  real_centroid: number[] | null;
  cad_contours: number[][][];
  real_contours: number[][][];
  detection_explanation: string;
  registration_quality: number;
  measurement_availability: 'AVAILABLE' | 'UNAVAILABLE';
  geometry: ComponentGeometry;
  features: Record<string, number | null>;
  cad_crop_url?: string;
  real_crop_url?: string;
}

export interface InspectionSummaryItem {
  id: string;
  dataset_id: string;
  dataset_name: string;
  test_image_name: string;
  inspection_mode: string;
  status: 'pending' | 'running' | 'completed' | 'failed';
  progress_stage: string;
  progress_pct: number;
  overall_decision: OverallDecision | null;
  decision_summary: string | null;
  duration_ms: number;
  total_components: number;
  visible_components: number;
  not_visible_components: number;
  present_count: number;
  absent_count: number;
  uncertain_count: number;
  anomaly_count: number;
  registration_method: string | null;
  registration_quality: number;
  created_at: string;
}

export interface InspectionDetailResponse extends InspectionSummaryItem {
  error_message: string | null;
  image_dimensions: { width?: number; height?: number };
  mask_metadata: {
    stencil_channel?: string;
    json_mask_key?: string;
    actual_mask_filename?: string;
    filename_mismatch_warning?: string | null;
    unique_stencils_found?: number;
  };
  registration: {
    method?: string;
    quality_score?: number;
    edge_recall?: number;
    mean_edge_distance_px?: number;
    max_corner_shift_px?: number;
    is_reliable?: boolean;
    shift_x_px?: number;
    shift_y_px?: number;
    ref_inliers?: number;
    notes?: string;
  };
  config: Record<string, number | string>;
  artifacts: Record<string, string>;
  components: InspectionComponentResult[];
}

export interface InspectionStatusResponse {
  id: string;
  status: 'pending' | 'running' | 'completed' | 'failed';
  progress_stage: string;
  progress_pct: number;
  error_message: string | null;
}

export interface AppSettings {
  detection_sensitivity: number;
  registration_quality_threshold: number;
  min_inspectable_area: number;
  overlay_opacity: number;
  default_annotation_type: 'boxes' | 'contours' | 'both';
  default_inspection_mode: 'cad_to_real' | 'reference_assisted';
  max_displacement_px: number;
  max_size_deviation_pct: number;
  max_orientation_delta_deg: number;
}

export interface OverviewMetrics {
  total_inspections: number;
  passed_count: number;
  failed_count: number;
  review_count: number;
  total_components_evaluated: number;
  total_present_findings: number;
  total_absent_findings: number;
  total_uncertain_findings: number;
  total_anomaly_findings: number;
  recent_inspections: InspectionSummaryItem[];
  status_distribution: { name: string; value: number; color: string }[];
  defect_by_dataset: { dataset: string; present: number; absent: number; anomalies: number }[];
}

export interface HealthStatus {
  status: string;
  app_name: string;
  version: string;
  datasets_available: number;
  database_connected: boolean;
  public_demo_mode?: boolean;
  ephemeral_storage?: boolean;
  storage_backend?: string;
}
