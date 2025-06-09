# 🔧 Local Development Setup Guide

**Quick Reference:** This guide covers Docker installation for the **Deterministic Sync Test Harness**. Choose your platform below for step-by-step instructions.

## 🐧 **Ubuntu 22.04 / Debian Derivatives**

### **Automated Installation**
```bash
# From the det-sync-harness directory
make install-docker-ubuntu

# Verify installation
docker run hello-world
docker compose version
```

### **Manual Installation**
```bash
# Remove old packages if they exist (safe to ignore errors)
sudo apt-get remove docker docker-engine docker.io containerd runc || true

# Install prerequisites
sudo apt-get update
sudo apt-get install -y ca-certificates curl gnupg lsb-release

# Add Docker's official GPG key & repo
sudo install -m 0755 -d /etc/apt/keyrings
curl -fsSL https://download.docker.com/linux/ubuntu/gpg | \
  sudo gpg --dearmor -o /etc/apt/keyrings/docker.gpg
echo \
  "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.gpg] \
  https://download.docker.com/linux/ubuntu $(lsb_release -cs) stable" | \
  sudo tee /etc/apt/sources.list.d/docker.list > /dev/null

# Install Engine + CLI + Compose plugin
sudo apt-get update
sudo apt-get install -y docker-ce docker-ce-cli containerd.io \
                        docker-buildx-plugin docker-compose-plugin

# Run Docker as non-root
sudo usermod -aG docker $USER
newgrp docker

# Validation
docker run hello-world
docker compose version
```

## 🪟 **Windows 10/11 (WSL 2 backend)**

### **Step 1: Enable WSL 2 & Virtualization**
```powershell
# Run as Administrator in PowerShell
wsl --install                           # enables WSL + downloads Ubuntu
wsl --update
```

**If you already have WSL, ensure it's version 2:**
```powershell
wsl --set-default-version 2
```

### **Step 2: Download Docker Desktop**
1. Download **Docker Desktop** from [docker.com](https://docs.docker.com/desktop/install/windows/)
2. Run the installer (~500 MB download)
3. **Accept** the "Use WSL 2 based engine" option during setup
4. Restart your computer when prompted

### **Step 3: Post-install Verification**
Open **PowerShell** or your **WSL shell** and run:
```powershell
docker run hello-world
docker compose version
```

Both commands should succeed without `sudo`.

### **Proxy Configuration (if needed)**
If you're behind a corporate proxy:
1. Open **Docker Desktop**
2. Go to **Settings** → **Resources** → **Proxies**
3. Configure your HTTP/HTTPS proxy settings

## 🍎 **macOS (Apple Silicon & Intel)**

### **Installation**
1. Download **Docker Desktop.dmg** (~600 MB) from [docker.com](https://docs.docker.com/desktop/install/mac/)
2. Drag **Docker.app** to **/Applications**
3. Launch **Docker Desktop** from Applications
4. Accept any security prompts

### **Verification**
```bash
docker run hello-world
docker compose version
```

## 🚀 **Quick Start After Installation**

### **1. Test the Harness**
```bash
cd det-sync-harness

# Docker-based (full CI environment)
make docker-build
make docker-test-baseline

# Docker-less (rapid development)
make env
make ptp-baseline
```

### **2. Validate Make Targets**
```bash
make help                    # Show all available targets
make check-docker           # Verify Docker installation
make ci-docker              # Full CI simulation locally
```

## 🔧 **Troubleshooting**

### **"Docker daemon not running"**
```bash
# Ubuntu/Debian
sudo systemctl start docker
sudo systemctl enable docker

# Windows/macOS
# Start Docker Desktop application
```

### **"Permission denied" on Ubuntu**
```bash
# Add your user to docker group
sudo usermod -aG docker $USER

# Apply group membership (logout/login alternative)
newgrp docker

# Test access
docker run hello-world
```

### **WSL 2 Integration Issues (Windows)**
1. Open **Docker Desktop**
2. Go to **Settings** → **Resources** → **WSL Integration**
3. Enable integration with your WSL distribution
4. Click **Apply & Restart**

### **Corporate Firewall/Proxy**
```bash
# Check if Docker can reach the internet
docker run --rm alpine:latest ping -c 3 google.com

# If it fails, configure proxy in Docker Desktop settings
```

### **Disk Space Issues**
```bash
# Clean up old containers and images
docker system prune -f

# Check disk usage
docker system df
```

## 📊 **Validation Checklist**

After installation, verify these commands work:

- [ ] `docker --version` *(should show 20.10+ or newer)*
- [ ] `docker compose version` *(should show 2.0+ or newer)*
- [ ] `docker run hello-world` *(should download and run successfully)*
- [ ] `docker info` *(should show daemon info without errors)*
- [ ] `make check-docker` *(from det-sync-harness directory)*

## 🔄 **Next Steps**

Once Docker is working:

1. **Run the test harness**: `make docker-test-baseline`
2. **Try Docker-less development**: `make env && make ptp-baseline`
3. **Read the main README**: `det-sync-harness/README.md`
4. **Explore sample workflows**: `docs/dsl/draft.md`

---

## 📞 **Need Help?**

- **Docker Issues**: [Docker Desktop troubleshooting](https://docs.docker.com/desktop/troubleshoot/)
- **WSL Issues**: [Microsoft WSL docs](https://docs.microsoft.com/en-us/windows/wsl/)
- **Test Harness**: Check `det-sync-harness/README.md` for usage examples

**The goal is getting you to `make docker-test-baseline` working on your platform! 🎯** 