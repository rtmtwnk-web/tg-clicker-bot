FROM python:3.12-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

# База данных живёт в /app/data — это постоянный том. Тот же каталог использует
# хостинг Bothost, поэтому Dockerfile подходит и для него.
ENV DATA_DIR=/app/data
VOLUME /app/data

CMD ["python", "bot.py"]
