# Terra Intel en un servidor (Hugging Face Spaces con Docker, un VPS, Render de pago, etc.)
#   docker build -t terra-intel .
#   docker run -p 8080:8080 terra-intel            → http://localhost:8080
# En Hugging Face Spaces: el Space usa el puerto 7860 (variable PORT=7860 ya incluida abajo como ejemplo).
FROM python:3.12-slim
WORKDIR /app
RUN pip install --no-cache-dir torch --index-url https://download.pytorch.org/whl/cpu
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
ENV PORT=8080 TERRA_SOLO_LECTURA=1
EXPOSE 8080
CMD ["python", "main.py", "--servidor"]
