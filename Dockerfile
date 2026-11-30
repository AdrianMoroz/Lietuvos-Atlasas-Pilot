FROM ghcr.io/osgeo/gdal:ubuntu-small-3.10.3@sha256:dab45abca3ca83695d442018692f4f8a0f41955871c57e6101d7f89a92375caa
ENV PROJ_NETWORK=OFF PYTHONDONTWRITEBYTECODE=1
WORKDIR /opt/atlas
COPY analysis/prepare_monitoring.py analysis/pilot_config.json ./
COPY public/data/source/ snapshot/
RUN mkdir -p /out && chown 65532:65532 /out
USER 65532:65532
ENTRYPOINT ["python", "/opt/atlas/prepare_monitoring.py"]
CMD ["--from-snapshot", "/opt/atlas/snapshot", "--output", "/out/run"]
