# MagBot · Autonomous Magnetic Field Mapping Robot

## Quick Start

### Option 1: Using the start script (Recommended for macOS/Linux)
```bash
cd /Users/sandeepb/Projects/HARDWARE/physics\ project
./start.sh
```

### Option 2: Manual Setup
```bash
# 1. Create virtual environment
python3 -m venv venv

# 2. Activate it
source venv/bin/activate

# 3. Install dependencies
pip install -r requirements.txt

# 4. Run the app
python app.py
```

### Windows Users
```cmd
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
python app.py
```

## Access

Once started, open your browser to:
```
http://localhost:5000
```

## Project Structure

```
/physics project
├── app.py                 # Flask backend (serial reader, API routes)
├── requirements.txt       # Python dependencies
├── start.sh              # Quick start script (macOS/Linux)
├── venv/                 # Python virtual environment
└── /templates
    └── index.html        # Frontend dashboard
```

## Features

✅ **Live Dashboard**
- Real-time sensor data visualization
- Distance, Hall effect (magnetic field), and height monitoring
- Direction & speed display

✅ **Sensor Support**
- Multi-format parsing: DIST, RAW, BASE_FIELD, INV_FIELD, HALL
- Serial port auto-detection with fallback
- Graceful error handling for disconnects

✅ **Serial Configuration**
- Interactive port selection on startup
- Auto-detection of available ports (Windows, Mac, Linux)
- Edge case handling for BLE connections

✅ **Performance Optimized**
- Limited history size (200 records max) for smooth updates
- Efficient chart rendering with 100-point windowing
- Minimal DOM re-renders

✅ **UI Improvements**
- Larger font sizes (16px body, 42px stat values)
- Bold headings for better hierarchy
- Improved readability with enhanced contrast
- Responsive design for all screen sizes

✅ **Data Export**
- CSV download of full sensor history
- Screenshot capture of live charts
- Session reset capability

## Configuration

Edit `app.py` to customize:

```python
SERIAL_PORT = None          # Leave None for auto-detection & user input
BAUD_RATE   = 9600        # Adjust for your hardware
DEMO_MODE   = True         # Toggle demo data generation
MAX_HISTORY = 200          # History buffer size
BASE_VALUE  = 512          # Hall sensor baseline (calibration)
```

## Serial Data Format

Send data to the robot in any of these formats:

```
DIST:25 HALL:487
DIST:25 RAW:487
BASE_FIELD:50 INV_FIELD:536
```

The parser is flexible and supports mixed formats.

## Troubleshooting

### "No ports found" error
- Ensure HC-05 module is powered and paired
- On macOS, use `/dev/cu.HC-05` (not `/dev/tty.HC-05`)
- On Linux, try `/dev/rfcomm0` after pairing with `rfcomm`

### App won't start
- Verify `python3` is installed: `python3 --version`
- Check Flask: `pip install -r requirements.txt`
- Ensure port 5000 is free: `lsof -i :5000`

### Dashboard shows stale data
- Click "Reset Data" (↺) in the top nav
- Check serial connection status (green/red dot)
- Verify incoming serial format matches expected pattern

## Development

To add new sensors:
1. Update `parse_line()` function in `app.py`
2. Add fields to `sensor_data` dict
3. Create new stat card in `templates/index.html`

## License

Autonomous Magnetic Field Mapping Robot Project
