FROM python:3.11
WORKDIR /app
RUN pip install websockets redis
COPY ws.py .
CMD ["python", "ws.py"]
