# RedByteAi Standalone Executable

This directory contains all the necessary files to build a standalone executable (.exe) for the RedByteAi camera control system.

## What's Included

- **build_exe.py**: Main script to build the executable
- **build_exe_debug.py**: Debug version with more detailed logging
- **build_icon.py**: Script to generate the application icon
- **launcher.py**: Entry point script for the executable
- **build_executable.bat**: Windows batch file for easy building
- **build_and_run.bat**: Windows batch file to build and immediately run the application
- **build_requirements.txt**: Required dependencies for building

## Recent Updates

We've made several important updates to the codebase:

1. Added a proper `__main__.py` module to the RedByteAi package, allowing direct execution
2. Updated the UI code to accept configuration parameters
3. Added command-line argument parsing for easier configuration
4. Improved error handling and logging throughout the application
5. Created scripts for building a standalone executable

## Quick Start

### Build the Executable

The fastest way to build the executable is:

```
.\build_executable.bat
```

This will:
1. Create a virtual environment if needed
2. Install all required dependencies
3. Build a single-file executable
4. Place the result in the `dist` folder

### Build and Run

To build and immediately run the application:

```
.\build_and_run.bat
```

This will build the executable and then run it in demo mode with debug logging.

## Usage

### Command-Line Arguments

The executable supports several command-line arguments:

```
RedByteAi.exe [--config PATH] [--demo] [--log-level LEVEL]
```

- `--config PATH`: Specify a custom configuration file
- `--demo`: Use demo mode with simulated cameras
- `--log-level`: Set logging level (DEBUG, INFO, WARNING, ERROR, CRITICAL)

### Examples

```
# Run with demo configuration
RedByteAi.exe --demo

# Run with a specific configuration file
RedByteAi.exe --config "C:\path\to\config.yaml"

# Run with debug logging
RedByteAi.exe --log-level DEBUG
```

## Troubleshooting

If you encounter issues:

1. Try the debug build script: `python build_exe_debug.py --verbose`
2. Run the executable from the command line to see error messages
3. Check that all dependencies are installed: `pip install -r build_requirements.txt`
4. Make sure you have the Visual C++ Redistributable installed

## Advanced Configuration

For advanced configuration options, see the comments in the build scripts. 