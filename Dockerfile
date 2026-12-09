FROM python:3.12-slim
WORKDIR /app
COPY pyproject.toml ./
COPY kestrel ./kestrel
RUN pip install --no-cache-dir .
COPY examples ./examples
USER 10001
EXPOSE 8000
CMD ["uvicorn", "kestrel.api:create_app", "--factory", "--host", "0.0.0.0", "--port", "8000"]
