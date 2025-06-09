FROM ubuntu:22.04

# Install system dependencies
RUN apt-get update && apt-get install -y \
    python3 \
    python3-pip \
    python3-dev \
    linuxptp \
    tcpdump \
    iproute2 \
    iputils-ping \
    net-tools \
    ffmpeg \
    socat \
    && rm -rf /var/lib/apt/lists/*

# Install Python dependencies
RUN pip3 install \
    zeep \
    lxml \
    flask \
    waitress \
    psutil \
    datetime \
    onvif-zeep \
    pillow \
    numpy

# Create application directory
WORKDIR /opt/onvif_sim

# Copy ONVIF simulator source
COPY onvif_simulator.py main.py
COPY device_service.py device_service.py
COPY media_service.py media_service.py
COPY ptz_service.py ptz_service.py
COPY clock_sync.py clock_sync.py
COPY wsdl/ wsdl/

# Create directories for runtime
RUN mkdir -p /artifacts /var/log

# Expose ports
EXPOSE 80 8554

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=5s --retries=3 \
    CMD python3 -c "import requests; requests.get('http://localhost/onvif/device_service', timeout=5)"

# Set permissions
RUN chmod +x main.py

# Default command (overridden by docker-compose)
CMD ["python3", "main.py"] 