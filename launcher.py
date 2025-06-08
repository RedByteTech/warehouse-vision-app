#!/usr/bin/env python3
"""
RedByteAi Launcher

This is the main launcher script used by PyInstaller to create the executable.
"""
import sys
import os
from pathlib import Path

# Add the package root to sys.path if needed
package_root = Path(__file__).resolve().parent
if str(package_root) not in sys.path:
    sys.path.insert(0, str(package_root))

# Set environment variables
os.environ["REDBYTE_APP_DIR"] = str(package_root)

# Import and run the main function
try:
    from redbyte_ai.__main__ import main
    sys.exit(main())
except ImportError as e:
    print(f"Error importing RedByteAi: {e}")
    print(f"Python path: {sys.path}")
    sys.exit(1)
except Exception as e:
    print(f"Error starting RedByteAi: {e}")
    import traceback
    traceback.print_exc()
    sys.exit(1) 