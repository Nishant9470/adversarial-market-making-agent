FROM python:3.12.8-slim@sha256:2199a62885a12290dc9c5be3ca0681d367576ab7bf037da120e564723292a2f0 AS lockcheck
WORKDIR /app
COPY pyproject.toml uv.lock docker/uv-bootstrap.txt ./
# uv bootstrap hashes originate in uv.lock; frozen export rejects lock drift.
RUN pip install --no-cache-dir --require-hashes -r uv-bootstrap.txt && uv lock --check && uv export --frozen --no-dev --no-emit-project --output-file requirements.txt
COPY src ./src
RUN uv build --frozen --wheel --out-dir /dist

FROM python:3.12.8-slim@sha256:2199a62885a12290dc9c5be3ca0681d367576ab7bf037da120e564723292a2f0
WORKDIR /app
COPY --from=lockcheck /app/requirements.txt ./requirements.txt
RUN test ! -s requirements.txt || pip install --no-cache-dir -r requirements.txt
COPY --from=lockcheck /dist /dist
RUN pip install --no-cache-dir --no-deps /dist/*.whl
COPY data ./data
ENTRYPOINT ["market-maker"]
CMD ["run", "--input", "data/sample/sample_events.json", "--output", "/tmp/results.json"]
