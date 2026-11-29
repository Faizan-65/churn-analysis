FROM python:3.11-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY src/ src/
COPY serving/ serving/

RUN useradd -m appuser && chown -R appuser:appuser /app
USER appuser

EXPOSE 3000

CMD ["bentoml", "serve", "serving.bentoml_service:ChurnService", "--port", "3000", "--host", "0.0.0.0"]
