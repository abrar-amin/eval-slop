FROM python:3.12-slim
WORKDIR /app
COPY evidence/ /app/evidence/
COPY inbox/ /app/inbox/
COPY crm_seed.json /app/state/crm.json
COPY crm_cli.py /usr/local/bin/crm-cli
RUN chmod +x /usr/local/bin/crm-cli && mkdir -p /app/output
