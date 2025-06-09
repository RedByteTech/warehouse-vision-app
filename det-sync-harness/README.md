# Deterministic Sync Test Harness (PTP + ONVIF Sim)

A comprehensive, containerized testing framework for validating PTP (IEEE 1588) synchronization accuracy in camera systems with deterministic network simulation and ONVIF compliance testing.

## 🎯 Overview

This harness provides **deterministic, automated proof** that every firmware build or network change keeps video time-aligned within **±1 µs accuracy**. It simulates a complete camera synchronization environment with:

- **PTP Grandmaster & Slave** (linuxptp)
- **ONVIF Camera Simulator** with PTP-disciplined clock
- **Network Simulation** with controllable jitter/delay injection
- **Comprehensive Test Suite** with statistical validation
- **CI/CD Integration** with artifact collection and reporting

## 🏗️ Architecture

```
               ┌────────────────────────────┐
               │  clknetsim / netem bridge  │
               └────────┬───────┬───────────┘
                        │       │
              ┌─────────▼──┐  ┌─▼──────────┐
        ptp-master (A)   ptp-slave (B)      (C) onvif-sim
        linuxptp + PHC   linuxptp client    camera-mock + RTSP
            ^                 ^                    │
            │                 │ phc2sys            │
            │         ┌───────┴──────┐             │
            │         │  test-runner │─────────────┘
            │         │  pytest +    │
            └────────►│  PyONVIF     │  collects metrics, asserts,
                      └──────────────┘  exports JUnit & pcaps
```

### Components

| Component | Role | Implementation |
|-----------|------|----------------|
| **ptp-grandmaster** | IEEE 1588 time reference | `linuxptp ptp4l` + `phc2sys` |
| **ptp-slave** | Camera timing subsystem | `linuxptp ptp4l` (slave mode) |
| **onvif-camera** | ONVIF-compliant camera sim | Python Flask + PTP clock sync |
| **network-sim** | Network impairment injection | `netem` with TCP control interface |
| **test-runner** | Test orchestration & validation | `pytest` + specialized fixtures |

## 🚀 Quick Start

### Prerequisites

- Docker & Docker Compose
- Linux host with PTP kernel modules
- 8GB RAM recommended for full test suite

### Basic Usage

```bash
# Clone and start the harness
git clone <repository-url>
cd det-sync-harness

# Run baseline synchronization tests
docker-compose up -d
docker-compose run --rm test-runner \
  python -m pytest tests/test_ptp_baseline.py -v

# Run jitter tolerance tests  
docker-compose run --rm test-runner \
  python -m pytest tests/test_jitter_200us.py -v

# Run ONVIF datetime accuracy tests
docker-compose run --rm test-runner \
  python -m pytest tests/test_onvif_datetime.py -v

# View results
ls artifacts/
```

### Full Test Suite

```bash
# Run all tests with coverage and reporting
docker-compose run --rm test-runner \
  python -m pytest -v --tb=short \
  --junitxml=/artifacts/junit.xml \
  --html=/artifacts/report.html \
  --cov=. --cov-report=html:/artifacts/coverage
```

## 📋 Test Matrix

| Scenario | Network Condition | Pass Threshold | Duration |
|----------|-------------------|----------------|----------|
| **Baseline** | No impairment | ≤ ±200 ns | 30s-10min |
| **Network Jitter** | ±200 µs, σ=30 µs | ≤ ±5 µs | 2-3 min |
| **High RTT** | 5ms fixed delay | ≤ ±20 µs | 90s |
| **GM Failover** | 10s GM outage | Resync < 5s | Variable |
| **ONVIF DateTime** | Various loads | ≤ ±1 µs drift/10min | 10 min |
| **Long-term Stability** | Baseline + time | ≤ ±2 µs drift | 10+ min |

## 🔬 Test Categories

### Baseline Synchronization (`test_ptp_baseline.py`)

Validates fundamental PTP accuracy under ideal conditions:

- **Initial synchronization**: ≤ 30s to achieve ±1µs
- **Steady-state accuracy**: ≤ ±200ns continuous 
- **10-minute stability**: ≤ ±2µs total drift
- **Rapid convergence**: ≤ 30s after reset
- **Statistical validation**: Comprehensive distribution analysis

```bash
# Run only baseline tests
pytest tests/test_ptp_baseline.py -v -m ptp_baseline
```

### Jitter Tolerance (`test_jitter_200us.py`)

Tests PTP performance under realistic network conditions:

- **200µs jitter tolerance**: Normal distribution, σ=30µs
- **Variable jitter adaptation**: 50µs → 400µs → 100µs 
- **Combined impairments**: 5ms delay + 100µs jitter
- **Jitter burst handling**: Peak → decay → baseline
- **Statistical analysis**: Skewness, kurtosis, percentiles

```bash
# Run jitter tests with network simulation
pytest tests/test_jitter_200us.py -v -m ptp_jitter
```

### ONVIF DateTime (`test_onvif_datetime.py`)

Validates camera datetime accuracy against PTP reference:

- **ONVIF connectivity**: GetSystemDateAndTime operations
- **Time comparison**: ONVIF vs PTP-corrected time
- **10-minute stability**: Continuous datetime retrieval
- **Response time analysis**: HTTP/SOAP latency measurement
- **Event timestamp accuracy**: Simulated event validation

```bash
# Run ONVIF datetime tests
pytest tests/test_onvif_datetime.py -v -m onvif_datetime
```

## 🎛️ Configuration

### Environment Variables

```yaml
# Test environment configuration
PTP_GM_IP: "172.20.0.10"           # Grandmaster IP
PTP_SLAVE_IP: "172.20.0.20"        # Slave IP  
ONVIF_CAM_IP: "172.20.0.30"        # Camera IP
NETWORK_SIM_IP: "172.20.0.5"       # Network simulator IP
TEST_TIMEOUT: 300                   # Test timeout (seconds)
SYNC_ACCURACY_NS: 1000             # ±1µs accuracy target
```

### PTP Configuration

Key PTP4L parameters for high accuracy:

```ini
# ptp4l-master.conf
clockClass                 6          # High accuracy class
clockAccuracy               0x21       # Within 100 ns
logSyncInterval            -3          # 125ms (8 msgs/sec)
time_stamping               software   # Container compatibility
delay_mechanism             E2E        # End-to-end delay measurement
```

## 📊 Metrics & Reporting

### Test Artifacts

Every test run generates comprehensive artifacts:

```
artifacts/
├── junit.xml                    # JUnit test results
├── report.html                  # HTML test report  
├── coverage/                    # Code coverage analysis
├── *_metrics.json              # Detailed test metrics
├── ptp-*.pcap                   # PTP packet captures
└── *.log                       # Service logs
```

### Key Metrics

- **PTP Offset**: Nanosecond-precision time deviation
- **Sync Status**: Boolean synchronization state
- **Network Stats**: Latency, jitter, packet loss
- **ONVIF Response Times**: HTTP/SOAP operation latency
- **Statistical Analysis**: Mean, std dev, percentiles, outliers

### Grafana Integration

Metrics are compatible with Grafana/Prometheus:

```python
# Example metric export
ptp_metrics = {
    'ptp_synchronized': 1.0,
    'ptp_offset_ns': -247,
    'ptp_offset_us': -0.247,
    'onvif_response_time_ms': 23.4
}
```

## 🚦 CI/CD Integration

### GitHub Actions

The harness includes a complete CI/CD pipeline:

```yaml
# Triggered on
- push: main, develop
- pull_request: main  
- schedule: nightly 2 AM UTC
- workflow_dispatch: manual runs

# Test jobs
- build: Docker image validation
- test-baseline: Core PTP accuracy 
- test-jitter: Network tolerance
- test-onvif: Camera datetime validation
- test-stability: Long-term testing (nightly)
- analyze-results: Metric aggregation & reporting
```

### Slack Integration

Failed tests automatically notify `#dev-video-sync`:

```
🚨 PTP Synchronization Test Failure

Repository: redbyte-tech/det-sync-harness
Branch: main
Commit: a1b2c3d4

Failed tests detected in deterministic sync harness.
Please review test artifacts and address synchronization issues.
```

## 🔧 Development

### Adding New Tests

1. **Create test file**: `tests/test_new_scenario.py`
2. **Use fixtures**: `ptp_monitor`, `onvif_camera`, `network_simulator`
3. **Add markers**: `@pytest.mark.new_scenario`
4. **Export metrics**: `test_metrics.export_json("/artifacts/new_metrics.json")`

```python
@pytest.mark.new_scenario
def test_new_ptp_scenario(ptp_monitor, network_simulator, test_metrics):
    """Test new PTP scenario."""
    test_metrics.time_checkpoint("test_start")
    
    # Apply test conditions
    network_simulator.apply_delay(10.0)  # 10ms
    
    # Validate PTP response
    assert ptp_monitor.wait_for_sync(timeout_seconds=60)
    
    # Collect metrics
    metrics = ptp_monitor.collect_metrics(duration_seconds=30)
    test_metrics.record("scenario_metrics", metrics)
    
    # Assertions
    assert max(abs(x) for x in metrics['samples']) <= 5000  # ±5µs
```

### Network Simulation API

Control network conditions via TCP socket:

```python
# Apply 5ms delay
network_simulator.apply_delay(5.0)

# Apply ±200µs jitter  
network_simulator.apply_jitter(0.2, "normal")

# Reset to baseline
network_simulator.reset()

# Get statistics
stats = network_simulator.get_stats()
```

### ONVIF Extensions

Extend camera simulator for new ONVIF operations:

```python
# Add to device_service.py
def _get_new_operation(self) -> Response:
    """Handle new ONVIF operation."""
    current_time = self.clock_sync.get_current_time()
    # ... implementation
    return soap_response
```

## 📈 Performance Targets

### Success Criteria

| Metric | Baseline | Jitter (±200µs) | High RTT (5ms) |
|--------|----------|-----------------|----------------|
| **Max Offset** | ±200 ns | ±5 µs | ±20 µs |
| **Mean Offset** | ±100 ns | ±1 µs | ±10 µs |
| **Std Deviation** | ≤50 ns | ≤2 µs | ≤5 µs |
| **99th Percentile** | ≤500 ns | ≤4 µs | ≤15 µs |
| **Convergence Time** | ≤30 s | ≤60 s | ≤120 s |

### Failure Modes

Tests fail immediately on:
- PTP sync timeout (>60s)
- Offset exceeding 2x threshold
- ONVIF response timeout (>10s)
- Missing test artifacts

## 🛠️ Troubleshooting

### Common Issues

**PTP not synchronizing:**
```bash
# Check PTP status
docker-compose exec ptp-slave pmc -u -b 0 'GET CURRENT_DATA_SET'

# Verify network connectivity
docker-compose exec ptp-slave ping ptp-gm

# Check logs
docker-compose logs ptp-grandmaster ptp-slave
```

**ONVIF camera not responding:**
```bash
# Test HTTP connectivity
curl http://localhost:8080/status

# Check ONVIF endpoints
curl http://localhost:8080/onvif/device_service

# View camera logs  
docker-compose logs onvif-camera
```

**Network simulation not working:**
```bash
# Test control interface
echo "RESET" | nc localhost 9999

# Check netem status
docker-compose exec network-sim tc qdisc show
```

### Debug Mode

Enable verbose logging:

```bash
# Set debug environment
export PYTEST_LOGGING_LEVEL=DEBUG

# Run with maximum verbosity
pytest tests/ -v -s --tb=long --log-cli-level=DEBUG
```

## 📚 References

- [IEEE 1588-2008 Standard](https://standards.ieee.org/standard/1588-2008.html)
- [Linux PTP Project](http://linuxptp.sourceforge.net/)
- [ONVIF Core Specification](https://www.onvif.org/specs/core/ONVIF-Core-Specification.pdf)
- [Network Emulation (netem)](https://wiki.linuxfoundation.org/networking/netem)

## 📄 License

This project is licensed under the MIT License - see the LICENSE file for details.

---

**🔬 Deterministic. Automated. Reliable.**  
*Ensuring nanosecond-precision video synchronization across your camera infrastructure.* 