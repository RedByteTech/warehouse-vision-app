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

Refer to individual module docstrings for detailed class/function documentation. 