import importlib
import pytest

# List of critical modules that should import successfully
MODULES = [
    'import redbyte_ai.hal.base_camera',
    'import redbyte_ai.hal.axis_camera',
    'import redbyte_ai.hal.onvif_camera',
    'import redbyte_ai.hal.turntable_control',
    'import redbyte_ai.core.device_manager',
    'import redbyte_ai.core.discovery',
    'import redbyte_ai.core.sync_managers',
    'import redbyte_ai.logic.workflow_engine',
    'import redbyte_ai.logic.capture_operations',
    'import redbyte_ai.logic.motion_control',
    'import redbyte_ai.logic.workflow_templates',
    'import redbyte_ai.logic.batch_processor',
    'import redbyte_ai.iface.api',
    'import redbyte_ai.iface.cli',
    'import redbyte_ai.iface.web_interface',
    'import redbyte_ai.iface.dashboard',
    # Advanced contrib modules (optional deps may be missing but import wrapper should succeed)
    'import redbyte_ai.contrib.image_processing',
    'import redbyte_ai.contrib.ai_ml',
    'import redbyte_ai.contrib.security',
    'import redbyte_ai.contrib.performance',
]

@pytest.mark.parametrize('module_name', MODULES)
def test_module_import(module_name):
    """Smoke test that each major module imports successfully."""
    try:
        importlib.import_module(module_name)
    except Exception as e:
        pytest.fail(f"Failed to import {module_name}: {e}") 