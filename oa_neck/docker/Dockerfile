FROM python:3.10-slim

WORKDIR /opt/dynamixel-tools
COPY . .
RUN python -m pip install --no-cache-dir .

ENTRYPOINT []
CMD ["dxl-scan", "--help"]
