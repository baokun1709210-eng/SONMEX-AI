FROM python:3.12-slim
WORKDIR /srv/sonmex
COPY backend/requirements.txt ./requirements.txt
RUN pip install --no-cache-dir -r requirements.txt
COPY backend ./backend
COPY frontend ./frontend
WORKDIR /srv/sonmex/backend
ENV PYTHONPATH=/srv/sonmex
EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
