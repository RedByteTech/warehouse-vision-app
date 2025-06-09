# RedByteAi Architecture Overview

RedByteAi follows a clean, layered architecture designed for flexibility and maintainability.

```
┌───────────────────────────────────────────────┐
│                 User Interfaces              │
│  (REST API, CLI, Web UI, Dashboard)          │
└───────────────────────────────────────────────┘
                 ▲           ▲
                 │           │
                 │           │
┌────────────────┴───────────┴─────────────────┐
│               Application Logic              │
│ (Workflow Engine, Capture Ops, Motion Ctrl)  │
└────────────────┬───────────┬─────────────────┘
                 │           │
                 │           │
┌────────────────┴───────────┴─────────────────┐
│              Core Management Layer           │
│     (Device Manager, Sync Managers, etc.)    │
└────────────────┬───────────┬─────────────────┘
                 │           │
                 │           │
┌────────────────┴───────────┴─────────────────┐
│          Hardware Abstraction Layer          │
│   (Axis VAPIX, ONVIF Cameras, Turntables)    │
└────────────────┬───────────┬─────────────────┘
                 │           │
                 │           │
┌────────────────┴───────────┴─────────────────┐
│            Driver Boundary Layer             │
│  (BaseDriver Abstract Interface + Mocks)     │
└────────────────┬───────────┬─────────────────┘
                 │           │
                 │   Advanced Contrib Modules  │
                 │  (ImageProcessing, AI/ML,   │
                 │   Security, Performance)    │
                 │                             │
```

### Key Principles

* **Async-First** – All I/O is non-blocking for maximum throughput.
* **Loose Coupling** – Layers communicate via clear interfaces.
* **Extensibility** – Contrib modules add optional power without touching the core.
* **Testability** – Each layer is covered by unit tests & functional tests (see `tests/`).

### Driver Boundary Layer

The driver boundary layer (`redbyte_ai.drivers`) provides a hardware-agnostic interface for all device interactions:

* **BaseDriver** – Abstract base class defining the common interface (`connect`, `capture`, `set_param`, `close`)
* **MockDriver** – Test implementation for unit testing without hardware
* **Async-first** – All operations are async to support concurrent device operations
* **Type-safe** – Full type annotations with mypy strict compliance
* **Logging** – Comprehensive logging for debugging and monitoring

This abstraction enables:
- Easy testing with mock drivers
- Consistent API across different hardware types
- Simple addition of new device types
- Clear separation between business logic and hardware details

Refer to individual module docstrings for detailed class/function documentation. 