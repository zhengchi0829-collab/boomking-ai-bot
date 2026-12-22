FROM python:3.12-slim
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends tesseract-ocr tesseract-ocr-eng && rm -rf /var/lib/apt/lists/* && pip install --no-cache-dir "Pillow>=11,<14"
ENV OMP_THREAD_LIMIT=1
COPY bot.py test_bot.py scan.py ./
RUN python -m unittest -v
USER nobody
CMD ["python","-u","bot.py"]
