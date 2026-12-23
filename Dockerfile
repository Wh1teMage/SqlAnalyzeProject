FROM python:3.14-slim-trixie AS python
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

FROM postgres:18-trixie
COPY --from=python /usr/local/ /usr/local/
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 LAB_PORT=8080
COPY lab/ lab/
COPY sql/ sql/
COPY main.py .
RUN mkdir gui-results && chown postgres:postgres gui-results
USER postgres
EXPOSE 8080
STOPSIGNAL SIGTERM
ENTRYPOINT ["python"]
CMD ["-m", "lab.interface"]
