# Reproduce the Lietuvos atlasas chlorophyll-a pilot

The atlas and this batch job use the same public measurements from the Lithuanian Environmental Protection Agency (Aplinkos apsaugos agentūra, AAA). The 26 November 2026 snapshot contains 2,441 samples from 33 stations. The newest sample was collected on 10 December 2024. AAA publishes the source under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The atlas adds unit normalization, geographic coordinates and seasonal summaries. [Source catalogue and citation](https://data.gov.lt/datasets/1790/).

## Run the presentation snapshot

From the [project repository](https://github.com/AdrianMoroz/Lietuvos-Atlasas-Pilot), check out the commit used for the website release. Run these commands from its root on a machine with Docker. Building the image requires network access. The calculation uses the enclosed CSV and needs only a writable output volume.

```sh
docker build -t lietuvos-atlasas-analysis .
mkdir -p analysis-output
docker run --rm --network none --user "$(id -u):$(id -g)" \
  -v "$PWD/analysis-output:/out" lietuvos-atlasas-analysis
diff -qr public/data/monitoring analysis-output/run/web
```

An empty diff confirms every observation file and the comparison served by the website match the run. The job writes to a new directory and refuses to overwrite a previous run. For a second run, append `--from-snapshot /opt/atlas/snapshot --output /out/run-2`. On a container platform such as EDITO, build or import this OCI image, retain its entrypoint and mount writable storage at `/out`. Record the image digest, repository commit and the output manifest alongside a published result. The Dockerfile pins an OSGeo image containing Python and PROJ by digest. The build installs no additional dependencies. Pin the **built** image by digest when transferring it between environments.

## Inputs and outputs

The input consists of `public/data/source/ChlorofilasA.csv` and its `download.json` metadata. The source count response is also archived. The build verifies the original file's SHA-256 and row count, checks IDs, transforms LKS94 (EPSG:3346, northing then easting) to WGS84 and validates the coordinate round trip. The expected raw SHA-256 is `9aded0b7ff5f93eef14dfe96b041554ab5cd44273eaf11dcea70d51ead8a9266`.

| Output in run/ | How to use it |
| --- | --- |
| data/observations_all.csv and data/stations.geojson | All normalized samples and station locations |
| data/pilot_selection_audit.csv | Check which of the 83 LTK10 records met the selection and why five were excluded |
| data/pilot_observations.csv and data/pilot_monitoring.json | Use the 78 selected observations, including raw results and source revisions |
| data/station_year_coverage.csv | Distinguish missing years from years with measurements |
| data/pilot_summer_months.csv and data/pilot_summer_summary.csv | Trace monthly and summer results to their observation IDs |
| data/comparison.json | Read the target, reference, difference, counts and units |
| data/manifest.json and data/validation.json | Check provenance, coverage, integrity and processing notes |
| web/index.json and web/stations/*.json | Serve the index, comparison and per-station observations used by the browser |

Native equivalent (Python 3.10+ with PROJ shared library and its CRS database installed):

```sh
python3 analysis/prepare_monitoring.py --from-snapshot public/data/source --output analysis-output/native
python3 -m unittest discover -s analysis -v
```

To test a revised selection, mount a copy of `analysis/pilot_config.json` and pass `--config /path/in/container.json` together with the input and output options. For an intentional online refresh, use `--refresh --output /out/new-snapshot` with networking enabled. Review changed coverage, methods and the selection audit before publishing a new snapshot. For a website release, publish the run's web directory and matching source files together.

## Calculation and presentation check

The pilot selects LTK10, the surface horizon and the **reported** depth fields 0.5 m (start) and 0.0 m (end). Source depth fields are retained literally. Sample dates have day precision. Two spectrometric methods occur in this station. Within each method and year, average the usable observations per month, then weight June, July and August equally. A summer requires three populated months and all its samples to be usable. Average the five complete reference summers with equal weight. Missing, censored and unknown-method results are retained in the observation data.

| LTK10 HELCOM comparison | Result |
| --- | ---: |
| 2016–2020 reference, 15 samples | 64.25586667 µg/L |
| 2021 target, 4 samples | 67.40333333 µg/L |
| Target minus reference | +3.14746667 µg/L (+4.8983%) |

For a live walkthrough, select LTK10, 2021, June–August, then expand the sample table and download the four rows. Open the summer comparison. Select 2022 to see the missing July, then 2024 to see a complete ISO-method summer excluded from the HELCOM comparison. There are no 2023 samples anywhere in the snapshot. Original laboratory quality flags are unavailable. Ecological interpretation and protocol comparability await scientific review.
