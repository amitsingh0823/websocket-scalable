FROM python:3.11

WORKDIR /app

RUN pip install flask websockets

COPY client-server/client.py .
COPY frontend ./frontend

CMD ["python", "client.py"]
