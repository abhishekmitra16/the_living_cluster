# Use a lightweight Python image as the base
FROM python:3.9-slim


WORKDIR /app

# Copy the application code into the container
COPY prometheus_metric.py .
COPY semantic_health_operator.py .

# Install any needed packages specified in requirements.txt
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Make port 8000 available to the world outside this container
# This is the port for the Prometheus metrics server
EXPOSE 8000

# Entry point to run the semantic health operator
CMD ["python", "semantic_health_operator.py"]