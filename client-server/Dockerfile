FROM python:3.11

WORKDIR /app

RUN pip install flask websockets

COPY client.py .

CMD ["python", "client.py"]
