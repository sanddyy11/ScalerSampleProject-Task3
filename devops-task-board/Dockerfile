# 1. Use a lightweight Python base image
FROM python:3.12-slim

# 2. Set the working directory inside the container
WORKDIR /app

# 3. Copy application files into the container
COPY app.py .
COPY index.html .
COPY static/ ./static/

# 4. Create a non-root user
RUN useradd --create-home appuser

# 5. Set application port
ENV PORT=8080

# 6. Document the port used by the application
EXPOSE 8080

# 7. Run as a non-root user
USER appuser

# 8. Start the application
CMD ["python", "app.py"]
