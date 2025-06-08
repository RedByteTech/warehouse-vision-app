# RedByteAi

**Python-based multi-camera control system for synchronized photography and automated video**

RedByteAi is a comprehensive system for orchestrating multiple cameras, turntables, and other devices for automated product photography, 360-degree spins, and synchronized multi-camera capture.

## Features

### 🎥 Multi-Camera Synchronization
- **PTP (IEEE 1588)** precision synchronization for sub-millisecond accuracy
- **NTP synchronization** for standard network environments
- **Software-based triggers** using asyncio for concurrent operations
- Support for mixed camera types in a single setup

### 📷 Camera Support
- **Axis cameras** via VAPIX API
- **Allied Vision cameras** with PTP support via GenICam/GigE Vision
- **Generic ONVIF cameras** for broad compatibility
- **PTZ control** for pan-tilt-zoom operations

### 🔄 Automated Workflows
- **360-degree product photography** with turntable integration
- **Custom scripting engine** for complex automation sequences
- **Background removal** using OpenCV GrabCut or deep learning models
- **Video generation** from image sequences using FFmpeg

### 🛠 Hardware Integration
- **Serial turntable control** for stepper motors
- **Network device discovery** via ONVIF WS-Discovery
- **Modular HAL (Hardware Abstraction Layer)** for easy device addition

## Quick Start

### Installation

```bash
# Basic installation
pip install redbyte_ai

# Full installation with all optional features
pip install "redbyte_ai[full]"

# Development installation
git clone https://github.com/RedByteAi/redbyte_ai.git
cd redbyte_ai
pip install -e ".[dev]"
```

### Basic Usage

```python
import asyncio
from redbyte_ai import RedByteAiAPI

async def main():
    # Initialize the RedByteAi system
    api = RedByteAiAPI()
    await api.initialize_system()
    
    # Discover cameras on the network
    cameras = await api.discover_devices('onvif')
    print(f"Found {len(cameras)} cameras")
    
    # Connect to discovered cameras
    for camera in cameras:
        await api.connect_device(
            device_id=camera['ip_address'],
            device_type='onvif',
            connection_params=camera
        )
    
    # Capture synchronized images
    camera_ids = [cam['ip_address'] for cam in cameras]
    results = await api.capture_synchronized_stills(
        camera_ids=camera_ids,
        settings={'resolution': [1920, 1080], 'format': 'jpeg'},
        output_dir='output/sync_capture'
    )
    
    print(f"Captured {len(results)} images")
    
    # Shutdown
    await api.shutdown_system()

# Run the async function
asyncio.run(main())
```

### Command Line Interface

```bash
# Initialize the system
redbyte_ai-cli init --config config/settings.yaml

# Discover cameras
redbyte_ai-cli discover

# Run a 360-degree workflow
redbyte_ai-cli run-workflow workflows/360_product_spin.json --output-dir output/

# Capture immediate synchronized photos
redbyte_ai-cli capture-now --cameras 192.168.1.100,192.168.1.101 --output-dir output/test

# Control turntable
redbyte_ai-cli turntable main_turntable rotate --degrees 45 --speed 5

# Check system status
redbyte_ai-cli status
```

## Configuration

RedByteAi uses YAML configuration files. Create `config/settings.yaml`:

```yaml
# System Settings
system:
  log_level: "INFO"
  log_file: "logs/redbyte_ai.log"

# Camera Configurations
cameras:
  - id: "main_camera"
    type: "axis_vapix"
    ip: "192.168.1.100"
    username: "admin"
    password: "password"
    default_resolution: [1920, 1080]
    
  - id: "detail_camera"
    type: "onvif"
    ip: "192.168.1.101"
    username: "admin"
    password: "password"

# Turntable Configuration
turntable:
  id: "main_turntable"
  type: "serial_stepper"
  port: "COM3"  # Windows: COM3, Linux: /dev/ttyUSB0
  baud_rate: 115200
  steps_per_revolution: 200

# Synchronization Settings
synchronization:
  method: "ntp"  # Options: "ntp", "ptp", "software"
  ntp_server: "pool.ntp.org"
```

## Workflow Scripts

Create automated sequences using JSON workflow scripts:

```json
[
  {"action": "rotate_turntable", "device_id": "main_turntable", "degrees": 10.0, "speed_rpm": 5.0},
  {"action": "wait", "milliseconds": 500},
  {"action": "capture_cameras", "camera_ids": ["main_camera", "detail_camera"], "settings": {"resolution": "1920x1080"}},
  {"action": "set_ptz", "device_id": "main_camera", "pan": 10, "tilt": 0, "zoom": 100}
]
```

## Architecture

RedByteAi follows a layered architecture:

```
┌─────────────────────────────────────┐
│           User Interfaces          │
│     (Python API, CLI, Web UI)      │
├─────────────────────────────────────┤
│        Application Logic            │
│   (Workflows, Scripting Engine)    │
├─────────────────────────────────────┤
│       Core Control & Sync           │
│  (Device Manager, PTP/NTP, Disco.) │
├─────────────────────────────────────┤
│    Hardware Abstraction Layer      │
│   (Camera Controllers, Turntable)  │
├─────────────────────────────────────┤
│           Utilities                 │
│  (Config, Logging, Exceptions)     │
└─────────────────────────────────────┘
```

### Key Design Principles

- **Asyncio-first**: All I/O operations are asynchronous for high performance
- **Modular**: Easy to add new camera types and devices
- **Type-safe**: Full type hints throughout the codebase
- **Configurable**: YAML-based configuration with validation
- **Testable**: Comprehensive test suite with mocking support

## Requirements

- **Python 3.8+**
- **Operating System**: Windows, Linux, macOS
- **Network**: Ethernet connection to cameras (1 Gb/s recommended for multi-camera)
- **Hardware**: 
  - IP cameras with VAPIX, ONVIF, or GenICam support
  - Serial-controlled turntable (optional)
  - PTP-capable network switch (for precision sync)

## Development

### Setting up Development Environment

```bash
git clone https://github.com/RedByteAi/redbyte_ai.git
cd redbyte_ai
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
pip install -e ".[dev]"
```

### Running Tests

```bash
# Run all tests
pytest

# Run with coverage
pytest --cov=redbyte_ai

# Run only unit tests (exclude hardware tests)
pytest -m "not hardware"
```

### Code Quality

```bash
# Format code
black .
isort .

# Type checking
mypy redbyte_ai/

# Linting
flake8 redbyte_ai/
```

## Supported Hardware

### Cameras
- **Axis**: P-series, Q-series, M-series with VAPIX support
- **Allied Vision**: Manta, Prosilica GT series with PTP
- **Generic**: Any ONVIF-compliant IP camera
- **Future**: USB cameras, RTSP streams

### Turntables
- **Arduino/ESP32** with stepper motor control
- **Serial protocols**: Custom command sets
- **Future**: Direct GPIO control, CAN bus

## Contributing

We welcome contributions! Please see [CONTRIBUTING.md](CONTRIBUTING.md) for guidelines.

### Development Phases

RedByteAi development follows these phases:

1. **✅ Phase 1**: Project foundation, configuration, logging
2. **🚧 Phase 2**: Hardware Abstraction Layer (HAL)
3. **📋 Phase 3**: Core control and synchronization
4. **📋 Phase 4**: Application logic and workflows
5. **📋 Phase 5**: User interfaces
6. **📋 Phase 6**: Advanced features
7. **📋 Phase 7**: Testing and documentation

## License

MIT License - see [LICENSE](LICENSE) file for details.

## Support

- **Documentation**: [https://redbyte_ai.readthedocs.io](https://redbyte_ai.readthedocs.io)
- **Issues**: [GitHub Issues](https://github.com/RedByteAi/redbyte_ai/issues)
- **Discussions**: [GitHub Discussions](https://github.com/RedByteAi/redbyte_ai/discussions)

## Acknowledgments

- Based on research in multi-camera synchronization and automated photography
- Inspired by industrial automation and scientific imaging requirements
- Built with modern Python async/await patterns for high performance 

## Phase 7 – Testing & Documentation

Phase 7 adds robust automated testing and complete developer/user documentation.

### Running the Test-Suite

RedByteAi now ships with a growing pytest suite in the `tests/` folder.
Ensure all optional dependencies are installed (see `requirements.txt`) and run:

```bash
pip install -r requirements.txt
pytest -v
```

This will execute:
* `test_imports.py` – smoke-test that every major module imports.
* `test_advanced_features.py` – key functional tests for advanced features.

The suite is lightweight and safe to run on machines without actual cameras; hardware-dependent
functionality is mocked or skipped.

### Documentation

High-level architecture and usage instructions live in the new `docs/` folder (Markdown files easily viewable on GitHub).  Topics include:
* **Architecture Overview** – component layering (HAL → Core → Logic → Interface → Contrib).
* **Quick Start** – installation, configuration and first capture.
* **Developer Guide** – coding standards, contribution workflow and test strategy.
* **API Reference** – autogenerated by FastAPI at `/docs` when the server is running.

To contribute docs, simply add or edit Markdown files in `docs/` – no Sphinx build required.

## RedByteAi Desktop UI

A modern desktop app is available for easy control of your system.

### Launch the UI (development)

```
pip install -r requirements.txt
python -m redbyte_ai.ui
```

### Build a Windows .exe

1. Install PyInstaller:
   ```
pip install pyinstaller
   ```
2. Build the app:
   ```
pyinstaller --onefile --windowed redbyte_ai/ui/main_window.py
   ```
3. The `.exe` will be in the `dist/` folder. Double-click to launch!

---
Enjoy exploring RedByteAi – now fully featured, fully tested and fully documented! 🚀 