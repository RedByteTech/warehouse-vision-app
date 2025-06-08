# Quick Start

## 1. Install Dependencies

```bash
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate
pip install -r requirements.txt
```

Optional advanced features:
```bash
pip install opencv-python numpy scikit-learn torch torchvision
```

## 2. Configure Devices

Edit `config/devices.yaml` (or create via the web UI) – list your cameras, turntables and network settings.

## 3. Start the API Server

```bash
uvicorn redbyte_ai.iface.api:app --reload
```

* Swagger/OpenAPI docs: http://localhost:8000/docs
* Web dashboard:        http://localhost:8000/dashboard

## 4. Capture an Image via CLI

```bash
python -m redbyte_ai.iface.cli capture single --device cam1 --output ./snapshots
```

## 5. Run a 360-degree Workflow

```bash
python -m redbyte_ai.iface.cli workflow run 360 --device-group studio_a --output ./workflow_results
```

## 6. Execute Test-Suite

```bash
pytest -v
```

Enjoy your automated photo studio! 📸 