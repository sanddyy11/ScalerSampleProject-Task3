FROM python:3.12-slim

WORKDIR /app

# Install Python dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application files
COPY devops-task-board/app.py .
COPY devops-task-board/index.html .
COPY devops-task-board/static/ ./static/

# Create a non-root user
RUN useradd --create-home appuser

ENV PORT=8080
EXPOSE 8080

USER appuser

CMD ["python", "app.py"]
