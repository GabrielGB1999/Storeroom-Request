FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
RUN mkdir /data
COPY app.py .
COPY static static
EXPOSE 6868
CMD ["waitress-serve", "--port=6868", "app:app"]
