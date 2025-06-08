#!/usr/bin/env python3
"""
Build script to create a standalone executable for RedByteAi.

This script uses PyInstaller to package the RedByteAi application into a standalone
executable (.exe) file including all dependencies and data files.

Usage:
    python build_exe.py [--onefile] [--debug]
"""

import os
import sys
import shutil
import argparse
import subprocess
from pathlib import Path


def parse_args():
    """Parse command line arguments."""
    parser = argparse.ArgumentParser(description="Build RedByteAi executable")
    
    parser.add_argument(
        "--onefile", 
        action="store_true",
        help="Create a single executable file"
    )
    
    parser.add_argument(
        "--debug", 
        action="store_true",
        help="Build in debug mode with console output"
    )
    
    return parser.parse_args()


def ensure_dependencies():
    """Ensure all required dependencies are installed."""
    try:
        import PyInstaller
    except ImportError:
        print("Installing PyInstaller...")
        subprocess.check_call([sys.executable, "-m", "pip", "install", "pyinstaller"])


def clean_build_dirs():
    """Clean up build and dist directories."""
    for dir_name in ["build", "dist"]:
        if os.path.exists(dir_name):
            print(f"Cleaning {dir_name} directory...")
            shutil.rmtree(dir_name)


def copy_data_files():
    """Copy configuration and other data files to include in the package."""
    # Create data directory in current folder
    data_dir = Path("build_data")
    data_dir.mkdir(exist_ok=True)
    
    # Copy config files
    config_dir = Path("config")
    if config_dir.exists():
        dest_config_dir = data_dir / "config"
        dest_config_dir.mkdir(exist_ok=True)
        
        for config_file in config_dir.glob("*.yaml"):
            shutil.copy(config_file, dest_config_dir)
            print(f"Copied {config_file} to {dest_config_dir}")
    
    return data_dir


def build_executable(args):
    """Build the executable using PyInstaller."""
    print("\n=== Building RedByteAi Executable ===\n")
    
    # Prepare PyInstaller command
    pyinstaller_args = [
        "pyinstaller",
        "--name=RedByteAi",
        "--icon=build_data/icon.ico" if os.path.exists("build_data/icon.ico") else "",
        "--add-data=build_data/config;config",
        "--hidden-import=onvif_zeep",
        "--hidden-import=zeroconf",
        "--hidden-import=wsdiscovery",
        "--hidden-import=asyncqt",
        "--hidden-import=PySide6",
    ]
    
    if args.onefile:
        pyinstaller_args.append("--onefile")
    else:
        pyinstaller_args.append("--onedir")
    
    if not args.debug:
        pyinstaller_args.append("--windowed")
    
    # Add the main script
    main_script = "launcher.py"
    with open(main_script, "w") as f:
        f.write("""#!/usr/bin/env python3
import sys
from redbyte_ai.__main__ import main

if __name__ == "__main__":
    sys.exit(main())
""")
    
    pyinstaller_args.append(main_script)
    
    # Run PyInstaller
    print("Running PyInstaller with command:")
    print(" ".join(pyinstaller_args))
    subprocess.check_call(pyinstaller_args)
    
    # Clean up temporary files
    if os.path.exists(main_script):
        os.remove(main_script)


def main():
    """Main function."""
    args = parse_args()
    
    # Ensure PyInstaller is installed
    ensure_dependencies()
    
    # Clean up existing build files
    clean_build_dirs()
    
    # Copy data files
    copy_data_files()
    
    # Build the executable
    build_executable(args)
    
    print("\n=== Build Complete ===\n")
    
    if args.onefile:
        print("Executable available at: dist/RedByteAi.exe")
    else:
        print("Executable available at: dist/RedByteAi/RedByteAi.exe")


if __name__ == "__main__":
    main() 