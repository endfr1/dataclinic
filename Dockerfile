FROM python:3.14-slim
ENV PYTHONDONTWRITEBYTECODE=1 CLINIC_DOCKER=1 HOME=/home/clinic
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && useradd -m clinic
COPY app.py clinic.py insights.py orders.csv ./
COPY .streamlit .streamlit
USER clinic
EXPOSE 8501
HEALTHCHECK --interval=15s --timeout=5s CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8501/_stcore/health')"
CMD ["python","-m","streamlit","run","app.py","--server.address=0.0.0.0","--server.headless=true"]
