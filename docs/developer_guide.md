# Developer Guide

## Repository Layout

```
redbyte_ai/           # Main source package
├── drivers/          # Hardware-agnostic driver boundary
├── hal/              # Hardware Abstraction Layer
├── core/             # Device Manager & Synchronization
├── logic/            # Workflow Engine and Capture Ops
├── iface/            # REST API, CLI, Web UI
├── contrib/          # Optional advanced modules (image processing, AI, security, performance)
└── utils/            # Shared helpers (config, logging, exceptions)
```

## Coding Standards

* **PEP 8** with Black formatting (4-space indent)
* Type hints everywhere (`mypy --strict` clean)
* Async I/O for any network, disk or serial operation
* Logger per-module (`logger = logging.getLogger(__name__)`)

## Running Tests

```bash
pytest -v                    # Run all tests
pytest --cov=redbyte_ai     # With coverage report
ruff check .                # Linting
mypy --strict redbyte_ai/   # Type checking
```

CI should run `pytest`, `ruff`, and `mypy --strict`.

## Implementing Hardware Drivers

To add a new hardware driver:

1. **Inherit from BaseDriver**: Create a class that extends `redbyte_ai.drivers.BaseDriver`
2. **Implement required methods**: `connect()`, `capture()`, `set_param()`, `close()`
3. **Add comprehensive tests**: Unit tests with MockDriver for functionality
4. **Type safety**: Ensure full type annotations and mypy compliance
5. **Error handling**: Proper exception handling and logging

Example:
```python
from redbyte_ai.drivers.base import BaseDriver

class YourDeviceDriver(BaseDriver):
    async def connect(self, **params: Any) -> None:
        # Implementation here
        pass
        
    async def capture(self, **params: Any) -> Union[bytes, Path]:
        # Implementation here
        pass
```

## Contributing

1. Fork → Feature Branch (`feat/…`) → PR
2. Include new tests for every feature/fix
3. Update docs (`docs/`) accordingly
4. Ensure all checks pass: ruff, mypy --strict, pytest

## Extending the Contrib Layer

Add new module under `redbyte_ai/contrib/your_feature.py`. It should:
* Detect missing heavy deps gracefully (`try/except ImportError`)
* Expose a clear public API and add to `contrib/__init__.py`
* Include unit tests in `tests/`

Happy coding! 💻 