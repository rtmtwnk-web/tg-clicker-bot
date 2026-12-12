FROM python:3.12-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

# База данных лежит в отдельном томе, чтобы переживать пересоздание контейнера
ENV DATABASE_PATH=/data/clicker.db
VOLUME /data

CMD ["python", "bot.py"]
