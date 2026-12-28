FROM python:3.12-slim

WORKDIR /app

COPY pyproject.toml README.md LICENSE CITATION.cff MANIFEST.in ./
COPY src ./src

RUN pip install --no-cache-dir .

ENTRYPOINT ["acta-probata-mcp"]
