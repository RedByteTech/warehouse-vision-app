# Deterministic Sync Test Harness (PTP + ONVIF Sim)

Comprehensive containerized testing framework for validating PTP synchronization accuracy with nanosecond precision under various network conditions.

## 🎯 **Features**

- **Nanosecond Precision**: ≤±1µs offset validation targeting
- **Network Simulation**: Jitter, delay, and failover scenarios
- **ONVIF Compliance**: Device management and datetime validation  
- **Dual Workflows**: Docker for CI, Make for local development
- **Full CI/CD Integration**: GitHub Actions with Teams notifications

## 🚀 **Quick Start**

### **Option 1: Docker-less Local Development (Recommended)**

Perfect for rapid iteration without Docker overhead:

```bash
# One-time setup (Ubuntu/Debian)
sudo apt-get install linuxptp iproute2 tcpdump python3-venv
cd det-sync-harness

# Setup environment
make env

# Quick smoke test
make smoke-test

# Full test suite
make test

# View results
xdg-open artifacts/htmlcov/index.html
```

### **Option 2: Docker-based (CI Environment)**

For reproducible containerized testing:

```bash
# Run full test suite
docker-compose up --build

# View artifacts
open artifacts/report.html
```

## 📋 **Available Make Targets**

| Target | Description |
|--------|-------------|
| `make help` | Show all available targets |
| `make env` | Setup Python venv + dependencies |
| `make smoke-test` | Quick baseline test |
| `make ptp-baseline` | PTP accuracy tests (≤±200ns) |
| `make test-jitter` | Network jitter tolerance (≤±5µs) |
| `make test-onvif` | ONVIF datetime validation |
| `make test` | Complete test suite with reports |
| `make lint` | Code quality checks |
| `make clean` | Cleanup environment |

## 🏗️ **Architecture**

```
┌─────────────────┐    ┌─────────────────┐    ┌─────────────────┐
│   PTP Master    │    │   PTP Slave     │    │  ONVIF Camera   │
│   (Grandmaster) │◄──►│  (Reference)    │◄──►│  (Simulator)    │
└─────────────────┘    └─────────────────┘    └─────────────────┘
         │                       │                       │
         └───────────────────────┼───────────────────────┘
                                 ▼
                    ┌─────────────────┐
                    │  Test Runner    │
                    │  + Metrics      │
                    └─────────────────┘
                                 │
                                 ▼
                    ┌─────────────────┐
                    │   Artifacts     │
                    │ (JUnit, HTML)   │
                    └─────────────────┘
```

## 🧪 **Test Matrix**

| Scenario | Target Accuracy | Conditions | Status |
|----------|----------------|------------|--------|
| **Baseline** | ≤±200ns | Ideal network | ✅ |
| **Network Jitter** | ≤±5µs | ±200µs variation | ✅ |
| **High RTT** | ≤±20µs | 5ms fixed delay | ✅ |
| **GM Failover** | ≤±10µs | 10s outage | ✅ |
| **ONVIF Events** | ≤±1µs | 10min stability | ✅ |

## 🔧 **Prerequisites**

### **For Local Development**
```bash
# Ubuntu/Debian
sudo apt-get install linuxptp iproute2 tcpdump python3-venv

# Or use convenience target
make install-system-deps
```

### **For CI (Docker)**
- Docker Engine 20.10+
- Docker Compose 2.0+

## 📊 **Understanding Results**

### **Test Artifacts**
- `artifacts/htmlcov/index.html` - Code coverage report
- `artifacts/*-results.xml` - JUnit test results  
- `artifacts/coverage.xml` - Coverage data for CI
- `artifacts/*.pcap` - Network captures (Docker mode)

### **Success Criteria**
```python
# PTP Offset Validation
assert abs(ptp_offset) <= 200e-9  # 200ns baseline
assert abs(ptp_offset) <= 5e-6    # 5µs under jitter  
assert abs(ptp_offset) <= 20e-6   # 20µs high RTT

# ONVIF DateTime Drift  
assert abs(onvif_drift) <= 1e-6   # 1µs over 10min
```

## 🔄 **CI/CD Integration**

### **GitHub Actions Workflow**
The harness integrates with GitHub Actions for automated testing:

```yaml
# Triggers on PR to main
# Runs Docker-based test suite
# Posts results to Microsoft Teams
# Collects artifacts (JUnit, HTML, pcaps)
```

### **Teams Notifications**
Configure `TEAMS_INCOMING_WEBHOOK_URL` secret for CI notifications:

1. Teams → Channel → Connectors → Incoming Webhook
2. Copy webhook URL to GitHub secrets
3. CI will post pass/fail status with artifacts links

## 🐛 **Troubleshooting**

### **Permission Issues**
```bash
# PTP requires CAP_SYS_TIME
sudo setcap cap_sys_time+ep $(which python3)

# Or run specific tests with sudo
sudo make ptp-baseline
```

### **Network Namespace Conflicts**
```bash
# Clean up stuck namespaces
make teardown-netns
sudo ip netns list
sudo ip netns delete <stuck-namespace>
```

### **Docker Issues**
```bash
# Reset Docker environment
docker-compose down -v
docker system prune -f
docker-compose up --build
```

## 📈 **Development Workflow**

### **Adding New Tests**
1. Create test in `tests/test_new_scenario.py`
2. Add Make target to `Makefile`
3. Update CI workflow if needed
4. Run `make test` to validate

### **Local vs CI**
```bash
# Local development (fast iteration)
make smoke-test      # Quick validation
make ptp-baseline    # Specific test suite

# CI simulation (full validation)  
make ci-local        # Matches GitHub Actions
```

## 🏗️ **Extending the Harness**

### **Future Scenarios**
- **High-latency WAN**: ≥150ms RTT emulation
- **Clock drift injection**: ±50ppm with correction
- **Multi-camera skew**: ≥8 streams over bonded links

### **Adding Scenarios**
```bash
# 1. Create test file
tests/test_wan_latency.py

# 2. Add Make target
test-wan: env test-deps $(ARTIFACTS_DIR)
    @$(PYTEST) tests/test_wan_latency.py -v

# 3. Update CI workflow
- name: Test WAN Latency
  run: make test-wan
```

## 📚 **References**

- [IEEE 1588 PTP Standard](https://standards.ieee.org/standard/1588-2019.html)
- [ONVIF Profile S Specification](https://www.onvif.org/profiles/)
- [Linux PTP Documentation](https://linuxptp.sourceforge.net/)
- [GitHub Actions Workflows](https://docs.github.com/en/actions)

## 🤝 **Contributing**

1. Fork the repository
2. Create feature branch: `git checkout -b feature/new-scenario`
3. Add tests: `make test`
4. Ensure compliance: `make lint && make type-check`
5. Submit PR with test results

---

**Ready for nanosecond-precision PTP validation! 🎯** 