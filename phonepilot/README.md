# PhonePilot

**Standalone AI mobile device control** — no RedByteAi dependency.

Control Android phones from natural-language commands. PhonePilot translates instructions into ADB actions (tap, swipe, type, launch apps, screenshots) and exposes a web UI + REST API.

## What it does

- **Discover** Android devices via USB or Wi-Fi ADB
- **Connect** and control them with plain English (or structured actions)
- **Rule-based parser** works offline — no API key required for basic commands
- **Optional LLM** — set `OPENAI_API_KEY` for free-form instructions
- **Demo mode** — test without a physical phone
- **Web UI** — mobile-friendly control panel at `/`

## Quick start

```bash
cd phonepilot
pip install -r requirements.txt

# Start server (includes demo device)
python -m phonepilot serve --port 8080

# Open http://localhost:8080 in your browser
```

### CLI examples

```bash
# List devices
phonepilot discover

# Run a command on demo device (no phone needed)
phonepilot run demo-phone-01 "open chrome" --platform demo --no-llm

# Run on real Android (USB debugging enabled)
phonepilot run YOUR_SERIAL "swipe up" --platform android --no-llm
```

## Connect a real Android phone

1. Enable **Developer options** → **USB debugging**
2. Connect via USB (or `adb connect PHONE_IP:5555` for Wi-Fi)
3. Verify: `adb devices`
4. In the web UI, click **Refresh** → select your device → **Connect**

## Supported commands (no API key)

| Command | Example |
|---------|---------|
| Tap | `tap 540 1200` |
| Tap center | `tap the center` |
| Swipe | `swipe up`, `swipe down` |
| Type | `type hello world` |
| Open app | `open chrome`, `launch settings` |
| Keys | `go home`, `go back` |
| Screenshot | `take screenshot` |
| Wait | `wait 2 seconds` |

For anything else, set `OPENAI_API_KEY` (or `OPENAI_BASE_URL` for compatible providers).

## API

| Method | Path | Description |
|--------|------|-------------|
| GET | `/api/devices/discover` | List available devices |
| POST | `/api/devices/connect` | Connect to a device |
| POST | `/api/devices/{id}/ai` | Run natural-language command |
| POST | `/api/devices/{id}/action` | Run structured action |
| POST | `/api/devices/{id}/screenshot` | Capture screen |

Full docs at `/docs` when the server is running.

## Architecture

```
You (browser/CLI/API)
        ↓
  MobileAIPlanner  ← rules or LLM
        ↓
  MobileDeviceManager
        ↓
  AdbAndroidDevice / DemoMobileDevice
        ↓
  adb shell input …  (or simulated)
```

## iOS

Not supported yet. iOS requires WebDriverAgent/Appium on macOS. Android ADB is the supported path today.

## Environment variables

| Variable | Purpose |
|----------|---------|
| `OPENAI_API_KEY` | Enable LLM planning |
| `OPENAI_BASE_URL` | Custom OpenAI-compatible endpoint |
| `PHONEPILOT_MODEL` | Model name (default: `gpt-4o-mini`) |

## Tests

```bash
cd phonepilot
pytest -v
```

## License

MIT
