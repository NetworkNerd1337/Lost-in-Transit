# SwiftParcel services. One image, five commands — the
# service that runs is chosen by the compose file's
# `command:` (the API, or one of the four workers).
FROM python:3.13-slim
WORKDIR /app
COPY services/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY swiftparcel/ ./swiftparcel/
COPY data/ ./data/
ENV PYTHONUNBUFFERED=1
CMD ["python", "-m", "uvicorn", "swiftparcel.api:app", "--host", "0.0.0.0", "--port", "8000"]
