export const assets = './data/monitoring/';
export const catalogue = 'https://data.gov.lt/datasets/1790/';

export type Station = {
  station_id: string; water_body: string; longitude: number; latitude: number;
  observation_count: number; first_sample_date: string; last_sample_date: string; methods: string[];
};
export type Reading = {
  observation_id: string; station_id: string; sample_date: string; year: number; month: number;
  value: number | null; value_raw: string; value_qualifier: string | null; unit: string;
  method_id: string; method_raw: string; horizon: string; depth_start_raw: string; depth_end_raw: string;
  depth_start_m: number | null; depth_end_m: number | null;
  source_registration_number: string; source_revision: string; source_model_url: string;
};
export type Summer = {
  year: number; method_id: string | null; summer_complete: boolean; summer_mean_ug_l: number | null;
  sample_count: number; flags: string[];
};
export type AtlasIndex = {
  snapshot: {imported_at_utc: string; source_csv_sha256: string}; stations: Station[]; rows: number;
  first_sample: string; last_sample: string; pilot_rows: number;
  selection: {station_id: string; horizon: string; depth_start_m: number; depth_end_m: number};
  comparison: {station_id: string; reference_years: number[]; target_year: number; target_sample_count: number;
    reference_sample_count: number; target_mean_ug_l: number; reference_mean_ug_l: number;
    difference_ug_l: number; difference_percent: number | null};
  summers: Summer[]; months: {year: number; month: number; method_id: string | null;
    mean_ug_l: number | null; usable_count: number}[];
};
const numbers = new Intl.NumberFormat('lt-LT', {maximumFractionDigits: 2});
export function number(value: number | null) { return value === null ? '—' : numbers.format(value); }
export function method(id: string | null) {
  if (id === 'helcom_1988_spectrometric') return 'HELCOM 1988';
  if (id === 'iso_10260_1992_spectrometric') return 'ISO 10260:1992';
  return id ?? '—';
}
