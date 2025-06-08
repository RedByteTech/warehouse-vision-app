#!/usr/bin/env python3
"""
Debug build script to create a standalone executable for RedByteAi.

This is a debug version with additional logging and error handling.
"""

import os
import sys
import shutil
import argparse
import subprocess
import traceback
import logging
from pathlib import Path

# Configure logging
logging.basicConfig(
    level=logging.DEBUG,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler("build_debug.log", encoding="utf-8")
    ]
)
logger = logging.getLogger("build_exe_debug")

def parse_args():
    """Parse command line arguments."""
    parser = argparse.ArgumentParser(description="Build RedByteAi executable (Debug Mode)")
    
    parser.add_argument(
        "--onefile", 
        action="store_true",
        help="Create a single executable file"
    )
    
    parser.add_argument(
        "--clean", 
        action="store_true",
        help="Clean build directories before building"
    )
    
    parser.add_argument(
        "--verbose", 
        action="store_true",
        help="Print verbose output from PyInstaller"
    )
    
    return parser.parse_args()


def run_process(cmd, verbose=False):
    """Run a subprocess with proper logging and error handling."""
    logger.info(f"Running command: {' '.join(cmd)}")
    
    try:
        env = os.environ.copy()
        if verbose:
            result = subprocess.run(cmd, check=True, env=env)
        else:
            result = subprocess.run(
                cmd, 
                check=True, 
                stdout=subprocess.PIPE, 
                stderr=subprocess.PIPE,
                text=True,
                env=env
            )
            logger.debug(f"Command output: {result.stdout}")
            if result.stderr:
                logger.warning(f"Command stderr: {result.stderr}")
                
        return True
    except subprocess.CalledProcessError as e:
        logger.error(f"Command failed with exit code {e.returncode}")
        if hasattr(e, 'stdout') and e.stdout:
            logger.error(f"Output: {e.stdout}")
        if hasattr(e, 'stderr') and e.stderr:
            logger.error(f"Error: {e.stderr}")
        return False
    except Exception as e:
        logger.error(f"Error running command: {e}")
        logger.error(traceback.format_exc())
        return False


def ensure_dependencies():
    """Ensure all required dependencies are installed."""
    logger.info("Checking for PyInstaller...")
    
    try:
        import PyInstaller
        logger.info(f"PyInstaller version: {PyInstaller.__version__}")
    except ImportError:
        logger.info("PyInstaller not found. Installing...")
        if not run_process([sys.executable, "-m", "pip", "install", "pyinstaller"]):
            logger.error("Failed to install PyInstaller. Aborting.")
            return False
    
    # Check for required dependencies
    requirements = [
        "PySide6",
        "asyncqt",
        "PyYAML",
        "aiohttp",
    ]
    
    for req in requirements:
        logger.info(f"Checking for {req}...")
        try:
            __import__(req)
            logger.info(f"{req} is installed")
        except ImportError:
            logger.warning(f"{req} not found. You may encounter build issues.")
    
    return True


def clean_build_dirs():
    """Clean up build and dist directories."""
    for dir_name in ["build", "dist"]:
        if os.path.exists(dir_name):
            logger.info(f"Cleaning {dir_name} directory...")
            try:
                shutil.rmtree(dir_name)
                logger.info(f"Removed {dir_name} directory")
            except Exception as e:
                logger.error(f"Error removing {dir_name} directory: {e}")
                return False
    return True


def copy_data_files():
    """Copy configuration and other data files to include in the package."""
    try:
        # Create data directory in current folder
        data_dir = Path("build_data")
        data_dir.mkdir(exist_ok=True)
        logger.info(f"Created/verified build_data directory at {data_dir.absolute()}")
        
        # Copy config files
        config_dir = Path("config")
        if config_dir.exists():
            dest_config_dir = data_dir / "config"
            dest_config_dir.mkdir(exist_ok=True)
            
            for config_file in config_dir.glob("*.yaml"):
                dest_file = dest_config_dir / config_file.name
                shutil.copy(config_file, dest_file)
                logger.info(f"Copied {config_file} to {dest_file}")
        else:
            logger.warning(f"Config directory not found at {config_dir.absolute()}")
        
        return data_dir
    except Exception as e:
        logger.error(f"Error copying data files: {e}")
        logger.error(traceback.format_exc())
        return None


def create_spec_file(args, main_script):
    """Create a custom spec file for PyInstaller."""
    spec_file = "RedByteAi.spec"
    logger.info(f"Creating spec file at {spec_file}")
    
    build_type = "onefile" if args.onefile else "onedir"
    console_mode = "True"  # Always True for debug build
    
    try:
        with open(spec_file, "w") as f:
            f.write(f"""# -*- mode: python ; coding: utf-8 -*-

block_cipher = None

a = Analysis(
    ['{main_script}'],
    pathex=['.'],
    binaries=[],
    datas=[
        ('build_data/config', 'config'),
    ],
    hiddenimports=[
        'onvif_zeep',
        'zeroconf',
        'wsdiscovery',
        'asyncqt',
        'PySide6',
        'PySide6.QtCore',
        'PySide6.QtWidgets',
        'PySide6.QtGui',
    ],
    hookspath=[],
    hooksconfig={{}},
    runtime_hooks=[],
    excludes=[],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

pyz = PYZ(
    a.pure, 
    a.zipped_data,
    cipher=block_cipher
)

if {args.onefile}:
    exe = EXE(
        pyz,
        a.scripts,
        a.binaries,
        a.zipfiles,
        a.datas,
        [],
        name='RedByteAi',
        debug=False,
        bootloader_ignore_signals=False,
        strip=False,
        upx=True,
        upx_exclude=[],
        runtime_tmpdir=None,
        console={console_mode},
        disable_windowed_traceback=False,
        argv_emulation=False,
        target_arch=None,
        codesign_identity=None,
        entitlements_file=None,
        icon='build_data/icon.ico' if os.path.exists('build_data/icon.ico') else None,
    )
else:
    exe = EXE(
        pyz,
        a.scripts,
        [],
        exclude_binaries=True,
        name='RedByteAi',
        debug=False,
        bootloader_ignore_signals=False,
        strip=False,
        upx=True,
        console={console_mode},
        disable_windowed_traceback=False,
        argv_emulation=False,
        target_arch=None,
        codesign_identity=None,
        entitlements_file=None,
        icon='build_data/icon.ico' if os.path.exists('build_data/icon.ico') else None,
    )
    
    coll = COLLECT(
        exe,
        a.binaries,
        a.zipfiles,
        a.datas,
        strip=False,
        upx=True,
        upx_exclude=[],
        name='RedByteAi',
    )
""")
        logger.info(f"Created spec file: {spec_file}")
        return spec_file
    except Exception as e:
        logger.error(f"Error creating spec file: {e}")
        logger.error(traceback.format_exc())
        return None


def build_executable(args):
    """Build the executable using PyInstaller."""
    logger.info("=== Building RedByteAi Executable (Debug Mode) ===")
    
    # Create main script
    main_script = "launcher_debug.py"
    try:
        with open(main_script, "w") as f:
            f.write("""#!/usr/bin/env python3
import sys
import os
import traceback
from pathlib import Path

# Add debugging code
print("=== RedByteAi Debug Launcher ===")
print(f"Python version: {sys.version}")
print(f"Current directory: {os.getcwd()}")
print(f"System path: {sys.path}")

# Add the package root to sys.path if needed
package_root = Path(__file__).resolve().parent
if str(package_root) not in sys.path:
    sys.path.insert(0, str(package_root))
    print(f"Added {package_root} to sys.path")

# Set environment variables
os.environ["REDBYTE_APP_DIR"] = str(package_root)
os.environ["REDBYTE_DEBUG"] = "1"

# Import and run the main function
try:
    from redbyte_ai.__main__ import main
    print("Successfully imported redbyte_ai.__main__")
    sys.exit(main())
except ImportError as e:
    print(f"Error importing RedByteAi: {e}")
    print(f"Python path: {sys.path}")
    traceback.print_exc()
    sys.exit(1)
except Exception as e:
    print(f"Error starting RedByteAi: {e}")
    traceback.print_exc()
    sys.exit(1)
""")
        logger.info(f"Created launcher script: {main_script}")
    except Exception as e:
        logger.error(f"Error creating launcher script: {e}")
        logger.error(traceback.format_exc())
        return False
    
    # Create spec file
    spec_file = create_spec_file(args, main_script)
    if not spec_file:
        return False
    
    # Run PyInstaller
    pyinstaller_cmd = ["pyinstaller"]
    
    if args.verbose:
        pyinstaller_cmd.append("--verbose")
    
    pyinstaller_cmd.append(spec_file)
    
    logger.info("Running PyInstaller...")
    success = run_process(pyinstaller_cmd, verbose=args.verbose)
    
    # Clean up temporary files
    try:
        if os.path.exists(main_script):
            os.remove(main_script)
            logger.info(f"Removed temporary script: {main_script}")
    except Exception as e:
        logger.warning(f"Error removing temporary script {main_script}: {e}")
    
    return success


def main():
    """Main function."""
    try:
        logger.info("Starting build process...")
        args = parse_args()
        
        # Ensure PyInstaller is installed
        if not ensure_dependencies():
            return 1
        
        # Clean up existing build files if requested
        if args.clean and not clean_build_dirs():
            return 1
        
        # Copy data files
        data_dir = copy_data_files()
        if not data_dir:
            return 1
        
        # Build the executable
        if not build_executable(args):
            logger.error("Build failed!")
            return 1
        
        logger.info("=== Build Complete ===")
        
        if args.onefile:
            logger.info("Executable available at: dist/RedByteAi.exe")
        else:
            logger.info("Executable available at: dist/RedByteAi/RedByteAi.exe")
            
        return 0
    
    except Exception as e:
        logger.error(f"Unhandled exception: {e}")
        logger.error(traceback.format_exc())
        return 1


if __name__ == "__main__":
    sys.exit(main()) 