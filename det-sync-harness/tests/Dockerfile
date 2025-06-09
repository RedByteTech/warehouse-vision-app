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
    curl \
    socat \
    && rm -rf /var/lib/apt/lists/*

# Install Python test dependencies
RUN pip3 install \
    pytest \
    pytest-asyncio \
    pytest-html \
    pytest-cov \
    pytest-xdist \
    requests \
    scapy \
    zeep \
    onvif-zeep \
    numpy \
    pandas \
    matplotlib \
    psutil

# Create test directory
WORKDIR /tests

# Copy test files (done via volume mount in docker-compose)
# COPY . .

# Create artifacts directory
RUN mkdir -p /artifacts

# Set environment variables
ENV PYTHONPATH=/tests
ENV PYTEST_TIMEOUT=300

# Default command
CMD ["python3", "-m", "pytest", "-v", "--tb=short"] 