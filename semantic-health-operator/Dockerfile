FROM python:3.9-slim as builder

WORKDIR /app

# Install any needed packages specified in requirements.txt
COPY requirements.txt .

RUN python -m venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"

RUN pip install --no-cache-dir -r requirements.txt


# Runtime stage
FROM python:3.9-slim

RUN groupadd -r appuser && useradd -r -g appuser appuser

WORKDIR /app

COPY --from=builder /opt/venv /opt/venv

# Copy the application code into the container
COPY prometheus_metric.py .
COPY semantic_health_operator.py .

ENV PATH="/opt/venv/bin:$PATH"

USER appuser

# This is the port for the Prometheus metrics server
EXPOSE 8000

# Entry point to run the semantic health operator
CMD ["python", "semantic_health_operator.py"]