FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY pipeline.py flow.py project_env.py ./
COPY data ./data
ENV PREFECT_HOME=/app/.prefect MPLCONFIGDIR=/app/.cache/matplotlib
CMD ["python", "flow.py", "--serve"]
