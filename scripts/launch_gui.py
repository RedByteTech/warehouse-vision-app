#!/usr/bin/env python3
"""
GUI Launcher for RedByteAi Warehouse-Vision.

This script launches the Qt-based graphical user interface with proper argument handling
and environment setup.
"""

import argparse
import os
import sys
from pathlib import Path

# Add project root to Python path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))


def main() -> None:
    """Main entry point for GUI launcher."""
    parser = argparse.ArgumentParser(
        description="Launch RedByteAi GUI Application",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python scripts/launch_gui.py                    # Launch with default settings
  python scripts/launch_gui.py --demo             # Launch in demo mode (no hardware)
  python scripts/launch_gui.py --config my.yaml   # Use custom configuration
  python scripts/launch_gui.py --debug            # Enable debug logging
  python scripts/launch_gui.py --exit-after 5    # Auto-exit after 5 seconds (testing)
        """,
    )
    
    parser.add_argument(
        "--config", "-c",
        type=str,
        help="Path to configuration YAML file"
    )
    parser.add_argument(
        "--demo",
        action="store_true",
        help="Run in demo mode (no real hardware required)"
    )
    parser.add_argument(
        "--debug",
        action="store_true",
        help="Enable debug logging"
    )
    parser.add_argument(
        "--log-level",
        choices=["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"],
        default="INFO",
        help="Set logging level (default: INFO)"
    )
    parser.add_argument(
        "--exit-after",
        type=int,
        metavar="SECONDS",
        help="Auto-exit after specified seconds (for testing)"
    )
    parser.add_argument(
        "--no-splash",
        action="store_true",
        help="Skip splash screen"
    )
    
    args = parser.parse_args()
    
    # Set environment variables for Qt
    os.environ["QT_QPA_PLATFORM_PLUGIN_PATH"] = ""
    
    # Enable high DPI scaling
    os.environ["QT_AUTO_SCREEN_SCALE_FACTOR"] = "1"
    os.environ["QT_ENABLE_HIGHDPI_SCALING"] = "1"
    
    print("🚀 Starting RedByteAi GUI Application")
    
    if args.demo:
        print("🎭 Demo mode enabled (no hardware required)")
        os.environ["REDBYTE_DEMO_MODE"] = "1"
    
    if args.debug:
        print("🐛 Debug mode enabled")
        args.log_level = "DEBUG"
    
    if args.config:
        print(f"📄 Using config: {args.config}")
        os.environ["REDBYTE_CONFIG"] = args.config
    
    if args.exit_after:
        print(f"⏱️ Auto-exit scheduled after {args.exit_after} seconds")
        os.environ["REDBYTE_AUTO_EXIT"] = str(args.exit_after)
    
    print(f"📊 Log level: {args.log_level}")
    
    try:
        # Import and run the main GUI application
        from redbyte_ai.__main__ import main as app_main
        
        # Set up sys.argv for the main application
        app_args = ["redbyte_ai"]
        
        if args.config:
            app_args.extend(["--config", args.config])
        
        if args.demo:
            app_args.append("--demo")
        
        app_args.extend(["--log-level", args.log_level])
        
        # Replace sys.argv temporarily
        original_argv = sys.argv
        sys.argv = app_args
        
        try:
            print("✅ Launching GUI...")
            app_main()
            print("👋 GUI application closed")
            
        finally:
            # Restore original argv
            sys.argv = original_argv
            
    except ImportError as e:
        print(f"❌ Failed to import GUI components: {e}")
        print("💡 Make sure PySide6 is installed: pip install PySide6")
        sys.exit(1)
        
    except Exception as e:
        print(f"💥 Failed to start GUI: {e}")
        if args.debug:
            import traceback
            traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n👋 Goodbye!")
        sys.exit(0)
    except Exception as e:
        print(f"💥 Fatal error: {e}")
        sys.exit(1) 