FROM python:3.13-slim

WORKDIR /app

COPY runtime/requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir -r /tmp/requirements.txt

COPY agent /app/agent
COPY data /app/data
COPY prompts /app/prompts
COPY tools /app/tools
COPY runtime/agent_app.py /app/agent_app.py
RUN cd /app && python data/seed_data.py

ENV PYTHONUNBUFFERED=1
ENV BASE_PATH=/app/data/afore_pension.db
ENV AWS_REGION=us-east-2

EXPOSE 8080

CMD ["python", "agent_app.py"]
