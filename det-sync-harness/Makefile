# Deterministic Sync Test Harness - Local Development Makefile
# Docker-less workflow for local testing while keeping CI reproducible

SHELL := /bin/bash
VENV_DIR := .venv
PYTHON := $(VENV_DIR)/bin/python
PIP := $(VENV_DIR)/bin/pip
PYTEST := $(VENV_DIR)/bin/pytest
ARTIFACTS_DIR := ./artifacts

# Colors for output
GREEN := \033[0;32m
YELLOW := \033[1;33m
RED := \033[0;31m
NC := \033[0m # No Color

.PHONY: help env clean test ptp-baseline test-jitter test-onvif setup-netns teardown-netns lint type-check check-docker

help: ## Show this help message
	@echo "$(GREEN)Deterministic Sync Test Harness - Local Development$(NC)"
	@echo ""
	@echo "$(YELLOW)Prerequisites:$(NC)"
	@echo "  sudo apt-get install linuxptp iproute2 tcpdump python3-venv"
	@echo "  OR for Docker targets: Docker Engine 20.10+ with Compose plugin"
	@echo ""
	@echo "$(YELLOW)Available targets:$(NC)"
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*?## "}; {printf "  $(GREEN)%-20s$(NC) %s\n", $$1, $$2}'

check-docker: ## Verify Docker and Compose are available
	@echo "$(GREEN)Checking Docker prerequisites...$(NC)"
	@command -v docker >/dev/null 2>&1 || \
		{ echo "$(RED)🚫 Docker not found. See docs/local-setup.md for installation.$(NC)"; exit 1; }
	@docker compose version >/dev/null 2>&1 || \
		{ echo "$(RED)🚫 Docker Compose plugin missing. Install with: apt install docker-compose-plugin$(NC)"; exit 1; }
	@docker info >/dev/null 2>&1 || \
		{ echo "$(RED)🚫 Docker daemon not running. Start with: sudo systemctl start docker$(NC)"; exit 1; }
	@echo "$(GREEN)✅ Docker and Compose are ready!$(NC)"

env: $(VENV_DIR)/bin/activate ## Create Python virtual environment and install dependencies
	@echo "$(GREEN)Setting up Python environment...$(NC)"
	@$(PIP) install --upgrade pip
	@$(PIP) install -r tests/requirements.txt
	@$(PIP) install pytest pytest-asyncio pytest-cov mypy ruff
	@echo "$(GREEN)Environment ready! Activate with: source $(VENV_DIR)/bin/activate$(NC)"

$(VENV_DIR)/bin/activate:
	@echo "$(GREEN)Creating virtual environment...$(NC)"
	@python3 -m venv $(VENV_DIR)

clean: ## Clean up virtual environment and artifacts
	@echo "$(YELLOW)Cleaning up...$(NC)"
	@rm -rf $(VENV_DIR)
	@rm -rf $(ARTIFACTS_DIR)
	@rm -rf .pytest_cache
	@rm -rf __pycache__
	@find . -name "*.pyc" -delete
	@echo "$(GREEN)Cleanup complete!$(NC)"

setup-netns: ## Setup network namespace for testing (requires sudo)
	@echo "$(GREEN)Setting up network namespace for PTP testing...$(NC)"
	@sudo ip netns add ptp-test 2>/dev/null || true
	@sudo ip link add veth-ptp0 type veth peer name veth-ptp1 2>/dev/null || true
	@sudo ip link set veth-ptp1 netns ptp-test
	@sudo ip addr add 172.20.0.10/24 dev veth-ptp0
	@sudo ip link set veth-ptp0 up
	@sudo ip netns exec ptp-test ip addr add 172.20.0.11/24 dev veth-ptp1
	@sudo ip netns exec ptp-test ip link set veth-ptp1 up
	@sudo ip netns exec ptp-test ip link set lo up
	@echo "$(GREEN)Network namespace 'ptp-test' ready!$(NC)"

teardown-netns: ## Teardown network namespace (requires sudo)
	@echo "$(YELLOW)Tearing down network namespace...$(NC)"
	@sudo ip netns delete ptp-test 2>/dev/null || true
	@sudo ip link delete veth-ptp0 2>/dev/null || true
	@echo "$(GREEN)Network namespace cleaned up!$(NC)"

lint: env ## Run code linting with ruff
	@echo "$(GREEN)Running ruff linting...$(NC)"
	@$(VENV_DIR)/bin/ruff check tests/ || true
	@$(VENV_DIR)/bin/ruff format --check tests/ || true

type-check: env ## Run type checking with mypy
	@echo "$(GREEN)Running mypy type checking...$(NC)"
	@$(VENV_DIR)/bin/mypy --strict tests/ || true

test-deps: ## Check system dependencies for PTP testing
	@echo "$(GREEN)Checking system dependencies...$(NC)"
	@command -v ptp4l >/dev/null 2>&1 || (echo "$(RED)Error: ptp4l not found. Install with: sudo apt-get install linuxptp$(NC)" && exit 1)
	@command -v phc2sys >/dev/null 2>&1 || (echo "$(RED)Error: phc2sys not found. Install with: sudo apt-get install linuxptp$(NC)" && exit 1)
	@command -v tc >/dev/null 2>&1 || (echo "$(RED)Error: tc not found. Install with: sudo apt-get install iproute2$(NC)" && exit 1)
	@echo "$(GREEN)All system dependencies available!$(NC)"

$(ARTIFACTS_DIR):
	@mkdir -p $(ARTIFACTS_DIR)

ptp-baseline: env test-deps $(ARTIFACTS_DIR) ## Run PTP baseline tests (no network simulation)
	@echo "$(GREEN)Running PTP baseline tests...$(NC)"
	@echo "$(YELLOW)Note: This test uses system clock. For hardware PTP, run with sudo.$(NC)"
	@$(PYTEST) tests/test_ptp_baseline.py -v \
		--junitxml=$(ARTIFACTS_DIR)/baseline-results.xml \
		--cov=tests \
		--cov-report=html:$(ARTIFACTS_DIR)/htmlcov \
		--cov-report=xml:$(ARTIFACTS_DIR)/coverage.xml \
		|| (echo "$(RED)Baseline tests failed! Check $(ARTIFACTS_DIR)/baseline-results.xml$(NC)" && exit 1)
	@echo "$(GREEN)Baseline tests completed! Reports in $(ARTIFACTS_DIR)/$(NC)"

test-jitter: env test-deps setup-netns $(ARTIFACTS_DIR) ## Run network jitter tolerance tests
	@echo "$(GREEN)Running network jitter tests...$(NC)"
	@echo "$(YELLOW)Setting up 200µs jitter simulation...$(NC)"
	@sudo tc qdisc add dev veth-ptp0 root netem delay 1ms 200us distribution normal || true
	@$(PYTEST) tests/test_jitter_200us.py -v \
		--junitxml=$(ARTIFACTS_DIR)/jitter-results.xml \
		|| (echo "$(RED)Jitter tests failed! Check $(ARTIFACTS_DIR)/jitter-results.xml$(NC)" && sudo tc qdisc del dev veth-ptp0 root || true && exit 1)
	@sudo tc qdisc del dev veth-ptp0 root || true
	@echo "$(GREEN)Jitter tests completed!$(NC)"

test-onvif: env $(ARTIFACTS_DIR) ## Run ONVIF datetime validation tests
	@echo "$(GREEN)Running ONVIF datetime tests...$(NC)"
	@$(PYTEST) tests/test_onvif_datetime.py -v \
		--junitxml=$(ARTIFACTS_DIR)/onvif-results.xml \
		|| (echo "$(RED)ONVIF tests failed! Check $(ARTIFACTS_DIR)/onvif-results.xml$(NC)" && exit 1)
	@echo "$(GREEN)ONVIF tests completed!$(NC)"

# Docker-based targets (require Docker)
docker-build: check-docker ## Build all Docker images for the test harness
	@echo "$(GREEN)Building Docker images...$(NC)"
	@docker compose build --parallel
	@echo "$(GREEN)Docker images built successfully!$(NC)"

docker-test-baseline: check-docker $(ARTIFACTS_DIR) ## Run PTP baseline tests in Docker
	@echo "$(GREEN)Running Docker-based PTP baseline tests...$(NC)"
	@docker compose run --rm test-runner \
		python -m pytest tests/test_ptp_baseline.py -v \
		--junitxml=/artifacts/docker-baseline-results.xml
	@echo "$(GREEN)Docker baseline tests completed!$(NC)"

docker-test-full: check-docker $(ARTIFACTS_DIR) ## Run complete test suite in Docker
	@echo "$(GREEN)Running complete Docker test suite...$(NC)"
	@docker compose up -d ptp-grandmaster ptp-slave onvif-camera network-sim
	@sleep 30  # Allow services to initialize
	@docker compose run --rm test-runner \
		python -m pytest tests/ -v \
		--junitxml=/artifacts/docker-full-results.xml \
		--cov=. --cov-report=html:/artifacts/docker-coverage
	@docker compose down -v
	@echo "$(GREEN)Docker test suite completed!$(NC)"

test: env test-deps $(ARTIFACTS_DIR) ## Run complete test suite with reports
	@echo "$(GREEN)Running complete test suite...$(NC)"
	@$(MAKE) lint
	@$(MAKE) type-check
	@$(MAKE) ptp-baseline
	@$(MAKE) test-jitter
	@$(MAKE) test-onvif
	@$(MAKE) teardown-netns
	@echo ""
	@echo "$(GREEN)🎉 All tests completed successfully!$(NC)"
	@echo "$(YELLOW)Reports available in:$(NC)"
	@echo "  - HTML Coverage: $(ARTIFACTS_DIR)/htmlcov/index.html"
	@echo "  - JUnit XML: $(ARTIFACTS_DIR)/*-results.xml"
	@echo "  - Coverage XML: $(ARTIFACTS_DIR)/coverage.xml"

smoke-test: env test-deps $(ARTIFACTS_DIR) ## Quick smoke test (baseline only)
	@echo "$(GREEN)Running smoke test (baseline only)...$(NC)"
	@$(PYTEST) tests/test_ptp_baseline.py::test_initial_sync -v \
		--junitxml=$(ARTIFACTS_DIR)/smoke-results.xml
	@echo "$(GREEN)Smoke test completed!$(NC)"

ci-local: ## Simulate CI environment locally (without containers)
	@echo "$(GREEN)Simulating CI environment locally...$(NC)"
	@$(MAKE) clean
	@$(MAKE) env
	@$(MAKE) test
	@echo "$(GREEN)CI simulation completed! This matches what runs in GitHub Actions.$(NC)"

ci-docker: check-docker ## Simulate full CI environment with Docker
	@echo "$(GREEN)Simulating full CI environment with Docker...$(NC)"
	@$(MAKE) docker-build
	@$(MAKE) docker-test-full
	@echo "$(GREEN)Docker CI simulation completed!$(NC)"

install-system-deps: ## Install system dependencies (Ubuntu/Debian)
	@echo "$(GREEN)Installing system dependencies...$(NC)"
	@sudo apt-get update
	@sudo apt-get install -y linuxptp iproute2 tcpdump python3-venv python3-pip
	@echo "$(GREEN)System dependencies installed!$(NC)"

install-docker-ubuntu: ## Install Docker on Ubuntu/Debian (requires sudo)
	@echo "$(GREEN)Installing Docker on Ubuntu/Debian...$(NC)"
	@sudo apt-get remove docker docker-engine docker.io containerd runc 2>/dev/null || true
	@sudo apt-get update
	@sudo apt-get install -y ca-certificates curl gnupg lsb-release
	@sudo install -m 0755 -d /etc/apt/keyrings
	@curl -fsSL https://download.docker.com/linux/ubuntu/gpg | sudo gpg --dearmor -o /etc/apt/keyrings/docker.gpg
	@echo "deb [arch=$$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.gpg] https://download.docker.com/linux/ubuntu $$(lsb_release -cs) stable" | sudo tee /etc/apt/sources.list.d/docker.list > /dev/null
	@sudo apt-get update
	@sudo apt-get install -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
	@sudo usermod -aG docker $$USER
	@echo "$(YELLOW)⚠️  Please log out and back in for Docker group membership to take effect$(NC)"
	@echo "$(GREEN)Docker installation completed!$(NC)"

.DEFAULT_GOAL := help 