import importlib
import pytest

# List of critical modules that should import successfully
MODULES = [
    'redbyte_ai.hal.base_camera',
    'redbyte_ai.hal.axis_camera',
    'redbyte_ai.hal.onvif_camera',
    'redbyte_ai.hal.turntable_control',
    'redbyte_ai.core.device_manager',
    'redbyte_ai.core.discovery',
    'redbyte_ai.core.sync_managers',
    'redbyte_ai.logic.workflow_engine',
    'redbyte_ai.logic.capture_operations',
    'redbyte_ai.logic.motion_control',
    'redbyte_ai.logic.workflow_templates',
    'redbyte_ai.logic.batch_processor',
    'redbyte_ai.iface.api',
    'redbyte_ai.iface.cli',
    'redbyte_ai.iface.web_interface',
    'redbyte_ai.iface.dashboard',
    # Advanced contrib modules (optional deps may be missing but import wrapper should succeed)
    'redbyte_ai.contrib.image_processing',
    'redbyte_ai.contrib.ai_ml',
    'redbyte_ai.contrib.security',
    'redbyte_ai.contrib.performance',
]

@pytest.mark.parametrize('module_name', MODULES)
def test_module_import(module_name):
    """Smoke test that each major module imports successfully."""
    try:
        importlib.import_module(module_name)
    except Exception as e:
        pytest.fail(f"Failed to import {module_name}: {e}") 