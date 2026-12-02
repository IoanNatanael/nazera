FROM python:3.12-slim
RUN pip install --no-cache-dir numpy scipy pandas matplotlib sympy openpyxl pyarrow xarray netCDF4
COPY runner.py /opt/studio/runner.py
RUN chmod 0555 /opt/studio/runner.py
USER 65534:65534
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 MPLBACKEND=Agg MPLCONFIGDIR=/tmp/matplotlib OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
ENTRYPOINT ["python", "-I", "/opt/studio/runner.py"]
