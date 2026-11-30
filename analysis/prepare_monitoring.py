#!/usr/bin/env python3
"""Build a traceable AAA chlorophyll-a pilot snapshot. Python 3.10+, no pip dependencies."""
from __future__ import annotations

import argparse
import collections
import csv
import ctypes
import ctypes.util
from datetime import date, datetime, timezone
from decimal import Decimal
import hashlib
import io
import json
import math
from pathlib import Path
import re
import shutil
import time
import tempfile
import urllib.error
import urllib.request

MODEL = "https://get.data.gov.lt/datasets/gov/aaa/juros_mariu_monitoringas/ChlorofilasA"
CATALOG = "https://data.gov.lt/datasets/1790/?resource_version=1235"
SCHEMA = "https://data.gov.lt/datasets/1790/versions/1235/models/ChlorofilasA/"
LICENSE = "https://creativecommons.org/licenses/by/4.0/"
METHODS = {
    "HELCOM, 1988, 16-23 p. (Spektrometrinis)": "helcom_1988_spectrometric",
    "ISO 10260:1992 (Spektrometrinis)": "iso_10260_1992_spectrometric",
}
PARAMETERS = {'chlorofilas a', 'Chlorofilas a', 'Chlorofilo "a" koncentracija'}
SOURCE_COLUMNS = ["_type", "_id", "_revision", "reg_nr", "data", "telkinio_pav",
                  "m_vietos_kodas", "m_vietos_pav", "m_koordinate", "tyrim_objektas",
                  "horizontas", "gylis_nuo", "gylis_iki", "parametro_pav", "rezultatas",
                  "matavimo_vnt", "tyr_metodas"]


def write_json(path, value):
    Path(path).write_text(json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf-8")


def write_csv(path, rows, columns=None):
    if columns is None:
        columns = list(rows[0]) if rows else []
    with Path(path).open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=columns, lineterminator="\n")
        writer.writeheader()
        for row in rows:
            writer.writerow({k: (json.dumps(row[k], ensure_ascii=False) if isinstance(row.get(k), (list, dict))
                                  else ("true" if row[k] is True else "false" if row[k] is False else row.get(k)))
                             for k in columns})


def numeric(raw):
    """Retain censoring separately. Never replace a missing result with zero."""
    text = str(raw).strip()
    if not text:
        return None, None
    match = re.fullmatch(r"(<=|>=|<|>|≤|≥)?\s*([+-]?(?:\d+(?:[.,]\d*)?|[.,]\d+)(?:[eE][+-]?\d+)?)", text)
    if not match:
        raise ValueError(f"Unrecognized numeric value: {raw!r}")
    value = Decimal(match[2].replace(",", "."))
    if not value.is_finite():
        raise ValueError(f"Nonfinite value: {raw!r}")
    return value, {"≤": "<=", "≥": ">="}.get(match[1], match[1]) or "="


def parse_depth(raw):
    if not raw.strip():
        return None
    if ";" in raw:
        # Composite samples retain their exact depth list in depth_start_raw.
        for component in raw.split(";"):
            numeric(component)
        return None
    return numeric(raw)[0]


def method_id(raw):
    return METHODS.get(raw, "unmapped_" + hashlib.sha256(raw.encode()).hexdigest()[:12])


def request_bytes(url, accept):
    for attempt in range(3):
        try:
            req = urllib.request.Request(url, headers={"Accept": accept, "User-Agent": "Lietuvos-Atlasas-Pilot/0.1"})
            with urllib.request.urlopen(req, timeout=90) as response:
                return response.read(), dict(response.headers), datetime.now(timezone.utc).isoformat(timespec="seconds")
        except urllib.error.HTTPError as error:
            if error.code not in {429, 500, 502, 503, 504} or attempt == 2:
                raise
        except (urllib.error.URLError, TimeoutError):
            if attempt == 2:
                raise
        time.sleep(2 ** (attempt + 1))
    raise RuntimeError("Download failed")


def download(raw_dir):
    raw_dir.mkdir(parents=True)
    count_before, _, _ = request_bytes(MODEL + "?count()", "application/json")
    blob, headers, imported = request_bytes(MODEL + "/:format/csv", "text/csv")
    count_after, _, _ = request_bytes(MODEL + "?count()", "application/json")
    if json.loads(count_before)["_data"][0]["count()"] != json.loads(count_after)["_data"][0]["count()"]:
        raise RuntimeError("Source row count changed during download; retry into a new output directory")
    (raw_dir / "ChlorofilasA.csv").write_bytes(blob)
    (raw_dir / "source_count.json").write_bytes(count_after)
    evidence = {
        "source_url": MODEL + "/:format/csv", "imported_at_utc": imported,
        "http_last_modified": next((v for k, v in headers.items() if k.lower() == "last-modified"), None),
        "http_etag": next((v for k, v in headers.items() if k.lower() == "etag"), None),
        "source_csv_sha256": hashlib.sha256(blob).hexdigest(),
        "source_expected_rows": json.loads(count_after)["_data"][0]["count()"],
        "catalog_url": CATALOG, "schema_url": SCHEMA, "catalog_snapshot_warnings": [],
    }
    for filename, url in [("catalog.html", CATALOG), ("schema.html", SCHEMA)]:
        try:
            page, _, _ = request_bytes(url, "text/html")
            (raw_dir / filename).write_bytes(page)
        except (urllib.error.URLError, TimeoutError) as error:
            evidence["catalog_snapshot_warnings"].append(f"{filename}: {type(error).__name__}; see source URL")
    write_json(raw_dir / "download.json", evidence)
    return evidence


class Projection:
    """Use installed PROJ C API, retaining EPSG authority axis order throughout."""
    class Coord(ctypes.Union):
        _fields_ = [("v", ctypes.c_double * 4)]

    def __init__(self):
        name = ctypes.util.find_library("proj")
        if not name:
            raise RuntimeError("libproj is required for WGS84 output. Native LKS94 geometry is in the source CSV.")
        self.lib = ctypes.CDLL(name)
        self.lib.proj_create.argtypes = [ctypes.c_void_p, ctypes.c_char_p]
        self.lib.proj_create.restype = ctypes.c_void_p
        self.lib.proj_as_projjson.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p]
        self.lib.proj_as_projjson.restype = ctypes.c_char_p
        self.lib.proj_destroy.argtypes = [ctypes.c_void_p]
        self.lib.proj_destroy.restype = ctypes.c_void_p
        self.lib.proj_create_crs_to_crs.argtypes = [ctypes.c_void_p, ctypes.c_char_p, ctypes.c_char_p, ctypes.c_void_p]
        self.lib.proj_create_crs_to_crs.restype = ctypes.c_void_p
        self.lib.proj_trans.argtypes = [ctypes.c_void_p, ctypes.c_int, self.Coord]
        self.lib.proj_trans.restype = self.Coord
        source = self.lib.proj_create(None, b"EPSG:3346")
        if not source:
            raise RuntimeError("PROJ could not resolve EPSG:3346")
        try:
            self.source_definition = json.loads(self.lib.proj_as_projjson(None, source, None))
        finally:
            self.lib.proj_destroy(source)
        axes = self.source_definition["coordinate_system"]["axis"]
        if [a["direction"] for a in axes] != ["north", "east"]:
            raise RuntimeError("Unexpected EPSG:3346 axis order")
        self.transform = self.lib.proj_create_crs_to_crs(None, b"EPSG:3346", b"EPSG:4326", None)
        if not self.transform:
            raise RuntimeError("PROJ could not create coordinate transformation")
        self.max_roundtrip_error_m = 0.0

    def convert(self, wkt):
        match = re.fullmatch(r"POINT\s*\(\s*([\d.+-]+)\s+([\d.+-]+)\s*\)", wkt)
        if not match:
            raise ValueError(f"Invalid point WKT: {wkt!r}")
        northing, easting = map(float, match.groups())
        c = self.Coord()
        c.v[:] = [northing, easting, 0, 0]
        out = self.lib.proj_trans(self.transform, 1, c)
        latitude, longitude = out.v[0], out.v[1]
        if not all(map(math.isfinite, [latitude, longitude])) or not (53 < latitude < 57 and 18 < longitude < 24):
            raise ValueError(f"Coordinates outside expected study region: {wkt}")
        back = self.lib.proj_trans(self.transform, -1, out)
        error = math.hypot(back.v[0] - northing, back.v[1] - easting)
        self.max_roundtrip_error_m = max(error, self.max_roundtrip_error_m)
        if error > 0.01:
            raise ValueError("Coordinate roundtrip error exceeds 1 cm")
        return northing, easting, latitude, longitude

    def close(self):
        self.lib.proj_destroy(self.transform)


def normalize(source, metadata, projection):
    expected = metadata["source_expected_rows"]
    if len(source) != expected:
        raise ValueError(f"Incomplete source export: CSV has {len(source)} rows, API count is {expected}")
    if len({r["_id"] for r in source}) != len(source):
        raise ValueError("Duplicate source IDs. No rows have been discarded.")
    snapshot = "aaa_chla_" + metadata["source_csv_sha256"][:16]
    normalized = []
    seen = set()
    for row in source:
        if set(SOURCE_COLUMNS) - row.keys():
            raise ValueError("Source schema changed")
        if not row["_id"] or not row["_revision"] or not row["m_vietos_kodas"]:
            raise ValueError("Missing identity or source revision")
        if row["parametro_pav"] not in PARAMETERS or row["matavimo_vnt"] != "µg/l":
            raise ValueError("Unexpected parameter or unit; review mapping before export")
        stamp = datetime.fromisoformat(row["data"])
        if stamp.time().isoformat() != "00:00:00" or stamp.tzinfo is not None:
            raise ValueError("New time precision/timezone in source. Review date mapping.")
        value, qualifier = numeric(row["rezultatas"])
        if value is not None and value < 0:
            raise ValueError("Negative chlorophyll concentration")
        depth_start = parse_depth(row["gylis_nuo"])
        depth_end = parse_depth(row["gylis_iki"])
        key = (row["m_vietos_kodas"], row["data"], row["horizontas"],
               depth_start if depth_start is not None else row["gylis_nuo"], depth_end, row["tyr_metodas"])
        if key in seen:
            raise ValueError("Ambiguous repeated station/date/depth/method. Review replicate policy; no automatic deduplication.")
        seen.add(key)
        northing, easting, latitude, longitude = projection.convert(row["m_koordinate"])
        issues = []
        if depth_start is None and ";" in row["gylis_nuo"]:
            issues.append("composite_depth_list_retained")
        if depth_start is not None and depth_end is not None and depth_end < depth_start:
            issues.append("depth_end_less_than_start_retained")
        if row["tyr_metodas"] not in METHODS:
            issues.append("unmapped_method_excluded_from_summary")
        if value is None:
            issues.append("missing_value")
        elif qualifier != "=":
            issues.append("censored_value_excluded_from_summary")
        normalized.append({
            "observation_id": row["_id"], "station_id": row["m_vietos_kodas"],
            "station_name": row["m_vietos_pav"], "water_body": row["telkinio_pav"],
            "sample_date": stamp.date().isoformat(), "sample_datetime_raw": row["data"],
            "year": stamp.year, "month": stamp.month, "indicator": "chlorophyll_a",
            "value": float(value) if value is not None else None, "value_raw": row["rezultatas"],
            "value_qualifier": qualifier, "unit": "µg/L", "unit_raw": row["matavimo_vnt"],
            "parameter_raw": row["parametro_pav"], "sample_object": row["tyrim_objektas"],
            "horizon": row["horizontas"], "depth_start_m": float(depth_start) if depth_start is not None else None,
            "depth_end_m": float(depth_end) if depth_end is not None else None,
            "depth_start_raw": row["gylis_nuo"], "depth_end_raw": row["gylis_iki"],
            "method_id": method_id(row["tyr_metodas"]), "method_raw": row["tyr_metodas"],
            "longitude": longitude, "latitude": latitude,
            "geometry_wkt_raw": row["m_koordinate"], "geometry_crs_raw": "EPSG:3346",
            "geometry_axis_order_raw": "northing,easting", "northing_m": northing, "easting_m": easting,
            "processing_notes": ";".join(issues), "source_quality_flag": None,
            "source_registration_number": row["reg_nr"], "source_revision": row["_revision"],
            "source_model_url": MODEL, "source_snapshot_id": snapshot,
            "imported_at_utc": metadata["imported_at_utc"], "is_demo": False,
        })
    return sorted(normalized, key=lambda r: (r["station_id"], r["sample_date"], r["horizon"], r["observation_id"]))


def inventory(rows, through_year):
    stations, coverage = [], []
    for code in sorted({r["station_id"] for r in rows}):
        group = [r for r in rows if r["station_id"] == code]
        variants = {(r["station_name"], r["water_body"], r["geometry_wkt_raw"]) for r in group}
        if len(variants) != 1:
            raise ValueError(f"Station {code} has changing identity/coordinates. Split by version before use.")
        first = group[0]
        stations.append({
            "station_id": code, "station_name": first["station_name"], "water_body": first["water_body"],
            "longitude": first["longitude"], "latitude": first["latitude"],
            "geometry_wkt_raw": first["geometry_wkt_raw"], "geometry_crs_raw": "EPSG:3346",
            "observation_count": len(group), "first_sample_date": min(r["sample_date"] for r in group),
            "last_sample_date": max(r["sample_date"] for r in group),
            "observed_years": sorted({r["year"] for r in group}),
            "methods": sorted({r["method_id"] for r in group}),
            "horizons": sorted({r["horizon"] for r in group}),
            "source_snapshot_id": first["source_snapshot_id"],
        })
        for year in range(min(r["year"] for r in rows), through_year + 1):
            g = [r for r in group if r["year"] == year]
            months = sorted({r["month"] for r in g})
            summer = [r for r in g if r["month"] in (6, 7, 8)]
            coverage.append({"station_id": code, "year": year, "observation_count": len(g),
                             "months_observed": months, "summer_observation_count": len(summer),
                             "summer_months_observed": sorted({r["month"] for r in summer}),
                             "methods": sorted({r["method_id"] for r in g}),
                             "status": "observed" if g else "no_records_in_snapshot"})
    return stations, coverage


def seasonal(pilot, config, through_year):
    """Average within month, then weight June/July/August equally. Keep methods apart."""
    monthly, summary = [], []
    first_year = min(r["year"] for r in pilot)
    for year in range(first_year, through_year + 1):
        summer = [r for r in pilot if r["year"] == year and r["month"] in (6, 7, 8)]
        methods = sorted({r["method_id"] for r in summer}) or [None]
        for method in methods:
            g = [r for r in summer if r["method_id"] == method]
            means = []
            counts = []
            for month in (6, 7, 8):
                samples = [r for r in g if r["month"] == month]
                usable = [r for r in samples if r["value"] is not None and r["value_qualifier"] == "="
                          and not r["method_id"].startswith("unmapped_")]
                values = [numeric(r["value_raw"])[0] for r in usable]
                month_mean = sum(values) / Decimal(len(values)) if values else None
                means.append(month_mean)
                counts.append(len(values))
                monthly.append({"station_id": config["station_id"], "year": year, "month": month,
                                "method_id": method, "sample_count": len(samples), "usable_count": len(values),
                                "mean_ug_l": float(month_mean) if month_mean is not None else None,
                                "observation_ids": [r["observation_id"] for r in usable]})
            complete = all(value is not None for value in means) and sum(counts) == len(g)
            mean = sum(means) / Decimal(3) if complete else None
            flags = []
            if not g:
                flags.append("no_records_in_snapshot")
            elif not complete:
                flags.append("incomplete_or_unusable_summer")
            if method is not None and method != config["reference_method_id"]:
                flags.append("method_differs_from_reference")
            summary.append({
                "station_id": config["station_id"], "year": year, "season": "JJA",
                "method_id": method, "sample_count": len(g), "usable_count": sum(counts),
                "months_observed": [m for m, n in zip((6, 7, 8), counts) if n],
                "june_mean_ug_l": float(means[0]) if means[0] is not None else None,
                "july_mean_ug_l": float(means[1]) if means[1] is not None else None,
                "august_mean_ug_l": float(means[2]) if means[2] is not None else None,
                "summer_mean_ug_l": float(mean) if mean is not None else None,
                "summer_complete": complete, "flags": flags,
                "observation_ids": [r["observation_id"] for r in g],
            })
    reference = [r for r in summary if config["reference_start_year"] <= r["year"] <= config["reference_end_year"]
                 and r["method_id"] == config["reference_method_id"] and r["summer_complete"]]
    expected_years = list(range(config["reference_start_year"], config["reference_end_year"] + 1))
    if [r["year"] for r in reference] != expected_years:
        raise ValueError("Reference period has missing/incomplete summers or changed methods")
    if not config["target_year"] > config["reference_end_year"]:
        raise ValueError("Target must be outside and after reference period")
    targets = [r for r in summary if r["year"] == config["target_year"] and r["method_id"] == config["reference_method_id"]]
    if len(targets) != 1 or not targets[0]["summer_complete"]:
        raise ValueError("Configured target is not a complete same-method summer")
    # Decimal recomputation from monthly values avoids arithmetic rounding of raw observations.
    def exact_summer(year):
        vals = []
        for month in (6, 7, 8):
            values = [numeric(r["value_raw"])[0] for r in pilot if r["year"] == year and r["month"] == month
                      and r["method_id"] == config["reference_method_id"] and r["value_qualifier"] == "="]
            vals.append(sum(values) / Decimal(len(values)))
        return sum(vals) / Decimal(3)
    baseline = sum(exact_summer(y) for y in expected_years) / Decimal(len(expected_years))
    target = exact_summer(config["target_year"])
    comparison = {
        "station_id": config["station_id"], "indicator": "chlorophyll_a", "unit": "µg/L", "season": "JJA",
        "method_id": config["reference_method_id"], "reference_years": expected_years,
        "reference_sample_count": sum(r["sample_count"] for r in reference),
        "reference_mean_ug_l": float(baseline), "target_year": config["target_year"],
        "target_sample_count": targets[0]["sample_count"], "target_mean_ug_l": float(target),
        "difference_ug_l": float(target - baseline),
        "difference_percent": float((target - baseline) / baseline * 100) if baseline else None,
        "aggregation": "mean of June/July/August monthly arithmetic means; equal weight per complete reference year",
        "expert_reviewed": False,
        "interpretation": "Descriptive technical comparison only. No ecological status or causal attribution.",
    }
    return monthly, summary, comparison


def build(raw_dir, output, config):
    if config["season_months"] != [6, 7, 8]:
        raise ValueError("This version implements June-August only; review the method before changing the season")
    metadata = json.loads((raw_dir / "download.json").read_text())
    catalog_dates = {"metadata_updated_at_local_unspecified_timezone": None,
                     "chlorophyll_distribution_published_on": None,
                     "chlorophyll_distribution_updated_on": None}
    catalog_dates.update(metadata.get("catalog_dates", {}))
    if (raw_dir / "catalog.html").exists():
        html = (raw_dir / "catalog.html").read_text(encoding="utf-8")
        match = re.search(r"Paskutinio metaduomenų atnaujinimo data.*?<td>\s*(\d{4}-\d{2}-\d{2} \d{2}:\d{2})\s*</td>", html, re.S)
        if match:
            catalog_dates["metadata_updated_at_local_unspecified_timezone"] = match[1]
        for tr in re.findall(r"<tr\b[^>]*>.*?</tr>", html, re.S):
            if "/ChlorofilasA/csv" in tr:
                dates = re.findall(r"<td>\s*(\d{4}-\d{2}-\d{2})\s*</td>", tr)
                if len(dates) >= 2:
                    catalog_dates["chlorophyll_distribution_published_on"] = dates[0]
                    catalog_dates["chlorophyll_distribution_updated_on"] = dates[1]
    source_bytes = (raw_dir / "ChlorofilasA.csv").read_bytes()
    if hashlib.sha256(source_bytes).hexdigest() != metadata["source_csv_sha256"]:
        raise ValueError("Frozen source CSV hash does not match download manifest")
    source = list(csv.DictReader(io.StringIO(source_bytes.decode("utf-8-sig"))))
    projection = Projection()
    try:
        rows = normalize(source, metadata, projection)
        write_json(raw_dir / "epsg3346.projjson", projection.source_definition)
        roundtrip = projection.max_roundtrip_error_m
    finally:
        projection.close()
    through_year = date.fromisoformat(metadata["imported_at_utc"][:10]).year
    stations, coverage = inventory(rows, through_year)
    pilot = [r for r in rows if r["station_id"] == config["station_id"]
             and r["horizon"] == config["horizon"] and r["depth_start_m"] == config["depth_start_m"]
             and r["depth_end_m"] == config["depth_end_m"]]
    if not pilot:
        raise ValueError("No records match the exact pilot station/horizon/depth tuple")
    selected_ids = {r["observation_id"] for r in pilot}
    selection_audit = []
    for row in rows:
        if row["station_id"] != config["station_id"]:
            continue
        reasons = [f"{field}_differs" for field, expected in [("horizon", config["horizon"]),
                   ("depth_start_m", config["depth_start_m"]), ("depth_end_m", config["depth_end_m"])]
                   if row[field] != expected]
        selection_audit.append({"observation_id": row["observation_id"], "station_id": row["station_id"],
                                "sample_date": row["sample_date"], "horizon": row["horizon"],
                                "depth_start_m": row["depth_start_m"], "depth_end_m": row["depth_end_m"],
                                "selected": row["observation_id"] in selected_ids,
                                "selection_reason": ";".join(reasons) or "exact_station_horizon_depth_match"})
    monthly, summers, comparison = seasonal(pilot, config, through_year)
    station = next(r for r in stations if r["station_id"] == config["station_id"])
    output.mkdir(parents=True, exist_ok=True)
    write_csv(output / "observations_all.csv", rows)
    write_csv(output / "pilot_observations.csv", pilot)
    write_csv(output / "pilot_selection_audit.csv", selection_audit)
    write_csv(output / "stations.csv", stations)
    write_csv(output / "station_year_coverage.csv", coverage)
    write_csv(output / "pilot_summer_months.csv", monthly)
    write_csv(output / "pilot_summer_summary.csv", summers)
    write_json(output / "comparison.json", comparison)
    write_json(output / "stations.geojson", {"type": "FeatureCollection", "features": [
        {"type": "Feature", "id": s["station_id"], "geometry": {"type": "Point", "coordinates": [s["longitude"], s["latitude"]]},
         "properties": {k: v for k, v in s.items() if k not in {"longitude", "latitude"}}} for s in stations]})
    api = {
        "schema_version": "0.1.0", "is_demo": False,
        "source": {"publisher": "Aplinkos apsaugos agentūra", "catalog_url": CATALOG, "model_url": MODEL,
                   "license": "CC BY 4.0", "license_url": LICENSE,
                   "snapshot_id": rows[0]["source_snapshot_id"], "source_csv_sha256": metadata["source_csv_sha256"],
                   "imported_at_utc": metadata["imported_at_utc"]},
        "station": station, "selection": config,
        "observations": pilot, "summer_months": monthly, "summer_summary": summers, "comparison": comparison,
        "limitations": [
            "Missing years in source snapshot: " + ", ".join(str(y) for y in range(min(r["year"] for r in rows), through_year + 1)
                                                               if not any(r["year"] == y for r in rows)) + ".",
            "Latest source sample: " + max(r["sample_date"] for r in rows) + ". Import date does not imply recent measurements.",
            "Reported methods are kept separate; comparison across methods is not enabled.",
            "A complete-summer mean is produced only when all three months have usable observations.",
            "Source end-depth is 0.0 for the selected surface samples. Raw start/end are retained without inferring a range.",
            "Source midnight datetimes are exposed as sample dates; measurement time and timezone are unspecified.",
            "No original observation quality flag is supplied. Processing validation does not establish scientific validity.",
            "Expert review of comparability and aggregation is pending.",
        ],
    }
    write_json(output / "pilot_monitoring.json", api)
    checks = {
        "source_rows": len(source), "api_count_rows": metadata["source_expected_rows"], "normalized_rows": len(rows),
        "source_ids_unique": len({r["observation_id"] for r in rows}) == len(rows),
        "source_to_output_ids_equal": {r["_id"] for r in source} == {r["observation_id"] for r in rows},
        "source_values_preserved": all(a["rezultatas"] == b["value_raw"] for a, b in zip(sorted(source, key=lambda r:r["_id"]), sorted(rows, key=lambda r:r["observation_id"]))),
        "station_count": len(stations), "pilot_station_rows": len(selection_audit), "pilot_rows": len(pilot),
        "pilot_rows_excluded_by_depth_horizon": len(selection_audit) - len(pilot),
        "coordinate_max_roundtrip_error_m": roundtrip,
        "observed_year_counts": dict(sorted(collections.Counter(str(r["year"]) for r in rows).items())),
        "missing_years_through_snapshot_year": [y for y in range(min(r["year"] for r in rows), through_year + 1)
                                                if not any(r["year"] == y for r in rows)],
        "censored_values": sum(r["value_qualifier"] not in {None, "="} for r in rows),
        "missing_values": sum(r["value"] is None for r in rows),
        "unmapped_methods": sorted({r["method_raw"] for r in rows if r["method_id"].startswith("unmapped_")}),
        "source_quality_flags_available": False,
        "depth_end_less_than_start": sum("depth_end_less_than_start_retained" in r["processing_notes"] for r in rows),
        "composite_depth_rows": sum("composite_depth_list_retained" in r["processing_notes"] for r in rows),
    }
    write_json(output / "validation.json", checks)
    manifest = {
        "dataset_title": "Lietuvos atlasas: AAA chlorophyll a, first monitoring snapshot",
        "dataset_schema_version": "0.1.0", "build_script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "snapshot": metadata, "catalog_dates": catalog_dates,
        "publisher": "Aplinkos apsaugos agentūra", "license": "CC BY 4.0", "license_url": LICENSE,
        "indicator": "chlorophyll_a", "canonical_unit": "µg/L", "source_unit": "µg/l", "unit_scale_factor": 1,
        "first_source_sample_date": min(r["sample_date"] for r in rows), "last_source_sample_date": max(r["sample_date"] for r in rows),
        "rows": len(rows), "stations": len(stations), "pilot_rows": len(pilot), "selection": config,
        "coordinates": {"source_crs": "EPSG:3346", "source_axis_order": ["northing", "easting"],
                        "export_crs": "EPSG:4326", "geojson_axis_order": ["longitude", "latitude"],
                        "transform": "PROJ CRS-to-CRS, authority axis order; checked inverse transform < 0.01 m",
                        "accuracy_note": "Roundtrip checks arithmetic and axis handling, not the positional accuracy of source stations."},
        "source_time_precision": "date; source stores naive midnight datetime, no timezone is inferred",
        "scientific_review_status": "pending", "source_qc_flags": "not provided",
        "catalog_resource_version_note": "1235 selects the portal metadata/schema view; it does not pin the live API data version.",
    }
    write_json(output / "manifest.json", manifest)
    return rows, pilot, stations, coverage, monthly, summers, comparison, manifest, checks


def write_web(output, results):
    rows, _, stations, _, monthly, summers, comparison, manifest, _ = results
    station_dir = output / "stations"
    station_dir.mkdir(parents=True)

    def write_asset(path, value):
        path.write_text(json.dumps(value, ensure_ascii=False, separators=(",", ":"), allow_nan=False) + "\n",
                        encoding="utf-8")

    def location(record):
        return {**record, "longitude": round(record["longitude"], 7), "latitude": round(record["latitude"], 7)}

    by_station = collections.defaultdict(list)
    for row in rows:
        by_station[row["station_id"]].append(location(row))
    for code, records in by_station.items():
        if not re.fullmatch(r"[A-Za-z0-9_-]+", code):
            raise ValueError(f"Invalid station identifier: {code!r}")
        write_asset(station_dir / (code + ".json"), records)
    write_asset(output / "index.json", {
        "schema_version": 1, "snapshot": manifest["snapshot"], "selection": manifest["selection"],
        "stations": [location(station) for station in stations], "rows": manifest["rows"],
        "first_sample": manifest["first_source_sample_date"], "last_sample": manifest["last_source_sample_date"],
        "pilot_rows": manifest["pilot_rows"], "comparison": comparison, "summers": summers, "months": monthly,
    })


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--refresh", action="store_true")
    mode.add_argument("--from-snapshot", type=Path)
    parser.add_argument("--output", required=True, type=Path, help="New directory; existing outputs are never overwritten")
    parser.add_argument("--config", type=Path, default=Path(__file__).with_name("pilot_config.json"))
    args = parser.parse_args()
    if args.output.exists():
        parser.error("Output directory already exists. Choose a new directory to retain the previous snapshot.")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=args.output.parent) as staging:
        target = Path(staging) / "result"
        raw = target / "raw"
        if args.refresh:
            download(raw)
        else:
            shutil.copytree(args.from_snapshot, raw)
        config = json.loads(args.config.read_text(encoding="utf-8"))
        results = build(raw, target / "data", config)
        write_web(target / "web", results)
        shutil.copy2(args.config, target / "pilot_config.json")
        shutil.copy2(__file__, target / "prepare_monitoring.py")
        target.rename(args.output)
    print(json.dumps({"output": str(args.output.resolve()), "observations": len(results[0]), "pilot_observations": len(results[1]),
                      "stations": len(results[2]), "last_source_sample": results[7]["last_source_sample_date"],
                      "comparison": results[6]}, ensure_ascii=False))


if __name__ == "__main__":
    main()
