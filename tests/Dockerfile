# Home Assistant cannot be tested natively on Windows. From the repo root:
#   docker build -t lcsc-test -f tests/Dockerfile .
#   docker run --rm -v "${PWD}:/src" lcsc-test
FROM python:3.14-slim
RUN apt-get update && apt-get install -y --no-install-recommends gcc g++ libc6-dev libffi-dev && rm -rf /var/lib/apt/lists/*
COPY requirements-test.txt /tmp/requirements-test.txt
RUN pip install --no-cache-dir -r /tmp/requirements-test.txt
WORKDIR /src
CMD ["python", "-m", "pytest", "-n", "4", "-p", "no:cacheprovider", "-q"]
