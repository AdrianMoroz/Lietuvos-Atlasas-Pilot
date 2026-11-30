import copy
from decimal import Decimal
import unittest

from prepare_monitoring import numeric, normalize, seasonal


CONFIG = {"station_id": "LTK10", "horizon": "Paviršinis sluoksnis", "depth_start_m": 0.5,
          "depth_end_m": 0.0, "reference_method_id": "helcom_1988_spectrometric",
          "reference_start_year": 2016, "reference_end_year": 2016, "target_year": 2017,
          "season_months": [6, 7, 8]}


def observation(year, month, value, day=10, method="helcom_1988_spectrometric"):
    number, qualifier = numeric(value)
    return {"observation_id": f"{year}-{month}-{day}-{method}", "year": year, "month": month,
            "sample_date": f"{year}-{month:02}-{day:02}", "value": float(number) if number is not None else None,
            "value_raw": value, "value_qualifier": qualifier, "method_id": method}


def observations():
    return [observation(2016, 6, "3"), observation(2016, 7, "6"), observation(2016, 8, "9"),
            observation(2017, 6, "0"), observation(2017, 6, "6", day=20),
            observation(2017, 7, "6"), observation(2017, 8, "12")]


def raw_row():
    return {"_type": "datasets/gov/aaa/juros_mariu_monitoringas/ChlorofilasA", "_id": "record-1",
            "_revision": "revision-1", "reg_nr": "reg-1", "data": "2017-06-10T00:00:00",
            "telkinio_pav": "Centrinė Kuršių marių dalis", "m_vietos_kodas": "LTK10", "m_vietos_pav": "10",
            "m_koordinate": "POINT (6133996 311238)", "tyrim_objektas": "Paviršinis vanduo",
            "horizontas": "Paviršinis sluoksnis", "gylis_nuo": "0.5", "gylis_iki": "0.0",
            "parametro_pav": "chlorofilas a", "rezultatas": "0", "matavimo_vnt": "µg/l",
            "tyr_metodas": "HELCOM, 1988, 16-23 p. (Spektrometrinis)"}


class FakeProjection:
    def convert(self, wkt):
        return 6133996, 311238, 55.30508, 21.02666


def metadata(count):
    return {"source_expected_rows": count, "source_csv_sha256": "a" * 64, "imported_at_utc": "2026-11-26T00:00:00+00:00"}


class MonitoringRules(unittest.TestCase):
    def test_zero_blank_and_censored_are_distinct(self):
        self.assertEqual(numeric("0"), (Decimal(0), "="))
        self.assertEqual(numeric(""), (None, None))
        self.assertEqual(numeric("<0,2"), (Decimal("0.2"), "<"))
        with self.assertRaises(ValueError):
            numeric("not a measurement")

    def test_uneven_sampling_uses_equal_month_weights_and_preserves_zero(self):
        _, _, comparison = seasonal(observations(), CONFIG, 2017)
        # June: (0+6)/2=3. Summer: (3+6+12)/3=7, not the sample-weighted 6.
        self.assertEqual(comparison["target_mean_ug_l"], 7)
        self.assertEqual(comparison["reference_mean_ug_l"], 6)
        self.assertEqual(comparison["target_sample_count"], 4)

    def test_missing_month_and_missing_year_stay_unavailable(self):
        rows = observations() + [observation(2018, 6, "2"), observation(2018, 8, "8")]
        _, summers, _ = seasonal(rows, CONFIG, 2019)
        partial = next(r for r in summers if r["year"] == 2018)
        missing = next(r for r in summers if r["year"] == 2019)
        self.assertIsNone(partial["summer_mean_ug_l"])
        self.assertIsNone(missing["summer_mean_ug_l"])
        self.assertEqual(missing["sample_count"], 0)

    def test_methods_are_separate_even_in_the_same_year(self):
        rows = observations() + [observation(2017, 6, "999", method="iso_10260_1992_spectrometric")]
        _, summers, comparison = seasonal(rows, CONFIG, 2017)
        self.assertEqual(comparison["target_mean_ug_l"], 7)
        alternate = next(r for r in summers if r["method_id"] == "iso_10260_1992_spectrometric")
        self.assertIsNone(alternate["summer_mean_ug_l"])

    def test_censored_month_is_not_replaced_with_its_detection_limit(self):
        rows = observations() + [observation(2018, 6, "<2"), observation(2018, 7, "3"), observation(2018, 8, "4")]
        _, summers, _ = seasonal(rows, CONFIG, 2018)
        self.assertIsNone(next(r for r in summers if r["year"] == 2018)["summer_mean_ug_l"])

    def test_target_cannot_be_inside_reference_period(self):
        config = dict(CONFIG, target_year=2016)
        with self.assertRaisesRegex(ValueError, "outside"):
            seasonal(observations(), config, 2017)

    def test_source_count_mismatch_stops_incomplete_export(self):
        with self.assertRaisesRegex(ValueError, "Incomplete"):
            normalize([raw_row()], metadata(2), FakeProjection())

    def test_duplicate_ids_are_not_silently_dropped(self):
        with self.assertRaisesRegex(ValueError, "Duplicate source IDs"):
            normalize([raw_row(), raw_row()], metadata(2), FakeProjection())

    def test_zero_result_and_reported_depth_end_survive_normalization(self):
        row = normalize([raw_row()], metadata(1), FakeProjection())[0]
        self.assertEqual(row["value"], 0)
        self.assertEqual(row["depth_start_m"], 0.5)
        self.assertEqual(row["depth_end_m"], 0)
        self.assertIn("depth_end_less_than_start_retained", row["processing_notes"])
        self.assertIsNone(row["source_quality_flag"])

    def test_replicates_with_equivalent_numeric_depths_require_review(self):
        first = raw_row()
        second = dict(first, _id="record-2", gylis_nuo="0.50", gylis_iki="0.00")
        with self.assertRaisesRegex(ValueError, "repeated"):
            normalize([first, second], metadata(2), FakeProjection())


if __name__ == "__main__":
    unittest.main()
