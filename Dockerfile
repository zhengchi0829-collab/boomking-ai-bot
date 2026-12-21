FROM python:3.12-slim
WORKDIR /app
COPY bot.py test_bot.py game_api.py ./
RUN python -m unittest -v
CMD ["python", "bot.py"]
