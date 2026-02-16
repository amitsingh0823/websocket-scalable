FROM python:3.11
WORKDIR /app
RUN pip install websockets redis
COPY gateway.py .
CMD ["python", "gateway.py"]
