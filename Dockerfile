FROM python:3.13-slim

WORKDIR /code

# Libraries first: Docker reuses this step until requirements.txt changes.
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app ./app

# Don't run as the all-powerful root user.
RUN useradd --create-home margaret
USER margaret

EXPOSE 8000
# Many hosting services choose the port and pass it in as PORT.
CMD ["sh", "-c", "exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
