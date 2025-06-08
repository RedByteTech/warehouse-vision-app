# Developer Guide

## Repository Layout

```
redbyte_ai/           # Main source package
├── hal/              # Hardware Abstraction Layer
├── core/             # Device Manager & Synchronization
├── logic/            # Workflow Engine and Capture Ops
├── iface/            # REST API, CLI, Web UI
├── contrib/          # Optional advanced modules (image processing, AI, security, performance)
└── utils/            # Shared helpers (config, logging, exceptions)
```

## Coding Standards

* **PEP 8** with Black formatting (4-space indent)
* Type hints everywhere (`mypy` clean)
* Async I/O for any network, disk or serial operation
* Logger per-module (`logger = logging.getLogger(__name__)`)

## Running Tests

```bash
pytest -v
```

CI should run `pytest` and `flake8`.

## Contributing

1. Fork → Feature Branch (`feat/…`) → PR
2. Include new tests for every feature/fix
3. Update docs (`docs/`) accordingly

## Extending the Contrib Layer

Add new module under `redbyte_ai/contrib/your_feature.py`. It should:
* Detect missing heavy deps gracefully (`try/except ImportError`)
* Expose a clear public API and add to `contrib/__init__.py`
* Include unit tests in `tests/`

Happy coding! 💻 