"""
Autonomous Magnetic Field Mapping Robot - Flask Backend
======================================================
Reads Bluetooth serial data from HC-05 module, parses sensor values,
and serves them via a REST API to the frontend dashboard.
 
Data format from Arduino: "DIST:xx HALL:xxx"
"""
 
import threading
import time
import json
import csv
import io
import random
from typing import Optional, Dict, Any
from datetime import datetime
from flask import Flask, jsonify, render_template, Response, request
 
# Optional: serial import for real hardware
try:
    import serial
    SERIAL_AVAILABLE = True
except ImportError:
    SERIAL_AVAILABLE = False
 
app = Flask(__name__)
 
# ─────────────────────────────────────────────
#  CONFIGURATION
# ─────────────────────────────────────────────
import sys
import glob

def detect_serial_ports():
    """Auto-detect available serial ports."""
    if sys.platform.startswith('win'):
        ports = [f'COM{i+1}' for i in range(256)]
    elif sys.platform.startswith('linux') or sys.platform.startswith('cygwin'):
        ports = glob.glob('/dev/tty[A-Za-z]*') + glob.glob('/dev/rfcomm*')
    elif sys.platform.startswith('darwin'):
        ports = glob.glob('/dev/tty.*') + glob.glob('/dev/cu.*')
    else:
        return []
    result = []
    for port in ports:
        try:
            s = serial.Serial(port)
            s.close()
            result.append(port)
        except Exception:
            pass
    return result

def get_serial_port():
    ports = detect_serial_ports()
    if ports:
        print("Available serial ports:")
        for i, p in enumerate(ports):
            print(f"  [{i}] {p}")
        try:
            idx = int(input("Select port number or press Enter for [0]: ") or 0)
            return ports[idx]
        except Exception:
            return ports[0]
    else:
        return input("Enter serial port (e.g. COM3 or /dev/ttyUSB0): ")

SERIAL_PORT = "/dev/cu.HC-05"
BAUD_RATE   = 9600
DEMO_MODE   = False         # Using real hardware on /dev/cu.usbmodem101
 
BASE_VALUE  = 512           # Hall sensor baseline (adjust per your sensor)
MAX_HISTORY = 200           # Max data points stored in memory
 
# ─────────────────────────────────────────────
#  SHARED STATE (thread-safe via lock)
# ─────────────────────────────────────────────
data_lock   = threading.Lock()
sensor_data = {
    "distance":       0,
    "hall_raw":       512,
    "field_base":     0,
    "field_inverted": 511,
    "direction":      "STOP",
    "speed":          0,
    "connected":      False,
    "timestamp":      datetime.now().isoformat(),
    "height":         0.0,     # simulated or from encoder
    "x_pos":          0,       # 2D map position
    "y_pos":          0,
}
 
history      = []   # list of data snapshots (max MAX_HISTORY)
map_data     = {}   # dict keyed "(x,y)" → field value for 2D map
serial_conn  = None
 
# ─────────────────────────────────────────────
#  SERIAL READER THREAD
# ─────────────────────────────────────────────
def parse_line(line: str) -> Optional[Dict[str, Any]]:
    """
    Parse a single data line from Arduino.
    Supports: DIST, RAW, BASE_FIELD, INV_FIELD, HALL
    Returns a dict or None if parsing fails.
    """
    try:
        parts = line.strip().split()
        parsed = {}
        for part in parts:
            if ":" in part:
                key, val = part.split(":", 1)
                key = key.strip().upper()
                try:
                    parsed[key] = int(val.strip())
                except ValueError:
                    parsed[key] = val.strip()
        # Accept any of the supported keys
        if any(k in parsed for k in ("DIST", "RAW", "BASE_FIELD", "INV_FIELD", "HALL")):
            return parsed
    except Exception:
        pass
    return None
 
 
def serial_reader():
    """Background thread: reads from serial port and updates shared state."""
    global serial_conn
    while True:
        try:
            if not SERIAL_AVAILABLE:
                raise RuntimeError("pyserial not installed")

            port = SERIAL_PORT or get_serial_port()
            with serial.Serial(port, BAUD_RATE, timeout=2) as ser:
                serial_conn = ser
                with data_lock:
                    sensor_data["connected"] = True
                app.logger.info(f"Connected to {port} @ {BAUD_RATE}")

                while True:
                    raw = ser.readline().decode("utf-8", errors="ignore")
                    parsed = parse_line(raw)
                    if parsed:
                        dist = parsed.get("DIST") or parsed.get("RAW") or 0
                        hall = parsed.get("HALL") or parsed.get("RAW") or 0
                        base_field = parsed.get("BASE_FIELD")
                        inv_field = parsed.get("INV_FIELD")
                        _update_state(dist, hall)
        except serial.SerialException as e:
            app.logger.warning(f"Serial disconnect: {e}. Retrying in 5s …")
            with data_lock:
                sensor_data["connected"] = False
            serial_conn = None
            time.sleep(5)
        except Exception as e:
            app.logger.warning(f"Serial error: {e}. Retrying in 5s …")
            with data_lock:
                sensor_data["connected"] = False
            serial_conn = None
            time.sleep(5)
 
 
def demo_generator():
    """
    Background thread: generates realistic fake sensor data for demo mode.
    Simulates a robot sweeping across a magnetic anomaly.
    """
    step       = 0
    x, y       = 0, 0
    directions = ["FORWARD", "LEFT", "RIGHT", "FORWARD", "FORWARD", "REVERSE"]
 
    while True:
        # Simulate height rising as robot moves
        height   = (step % 30) * 2.0           # 0–58 cm sweep
        # Simulate magnetic anomaly centred at height ≈ 30
        hall_raw = int(512 + 180 * (1 / (1 + ((height - 30) / 8) ** 2)) + random.gauss(0, 8))
        hall_raw = max(0, min(1023, hall_raw))
 
        dist     = random.randint(10, 60)
        speed    = random.choice([100, 150, 200])
        direction = directions[step % len(directions)]
 
        # Simulate 2D grid movement
        if direction == "FORWARD": y = min(y + 1, 9)
        elif direction == "REVERSE": y = max(y - 1, 0)
        elif direction == "LEFT":   x = max(x - 1, 0)
        elif direction == "RIGHT":  x = min(x + 1, 9)
 
        _update_state(dist, hall_raw, height=height, direction=direction,
                      speed=speed, x=x, y=y)
        step += 1
        time.sleep(0.4)
 
 
def _update_state(dist, hall_raw, height=None, direction="FORWARD",
                  speed=0, x=None, y=None):
    """Update shared sensor_data and push to history / map."""
    field_base     = BASE_VALUE - hall_raw
    field_inverted = 1023 - hall_raw

    with data_lock:
        if height is None:
            height = sensor_data["height"] + 0.5
        if x is None:
            x = sensor_data["x_pos"]
        if y is None:
            y = sensor_data["y_pos"]

        sensor_data.update({
            "distance":       dist,
            "hall_raw":       hall_raw,
            "field_base":     field_base,
            "field_inverted": field_inverted,
            "direction":      direction,
            "speed":          speed,
            "connected":      True,
            "timestamp":      datetime.now().isoformat(),
            "height":         round(height, 1),
            "x_pos":          x,
            "y_pos":          y,
        })

        snapshot = dict(sensor_data)
        history.append(snapshot)
        # Limit history size for performance
        if len(history) > MAX_HISTORY:
            history[:] = history[-MAX_HISTORY:]

        # 2D map: store field_base value at grid cell
        map_data[f"{x},{y}"] = field_base
 
 
# ─────────────────────────────────────────────
#  ROUTES
# ─────────────────────────────────────────────
@app.route("/")
def index():
    """Serve the main dashboard."""
    return render_template("index.html")
 
 
@app.route("/data")
def get_data():
    """
    GET /data
    Returns latest sensor values as JSON.
    Example response:
    {
      "distance": 23,
      "hall_raw": 487,
      "field_base": 25,
      "field_inverted": 536,
      "direction": "FORWARD",
      "speed": 150,
      "connected": true,
      "timestamp": "2024-01-01T12:00:00.000000",
      "height": 12.5,
      "x_pos": 3,
      "y_pos": 2
    }
    """
    with data_lock:
        return jsonify(dict(sensor_data))
 
 
@app.route("/history")
def get_history():
    """
    GET /history?limit=50
    Returns list of recent data snapshots (default last 50).
    """
    limit = request.args.get("limit", 50, type=int)
    with data_lock:
        return jsonify(history[-limit:])
 
 
@app.route("/map")
def get_map():
    """
    GET /map
    Returns 2D grid map data as { "x,y": field_value, … }
    """
    with data_lock:
        return jsonify(dict(map_data))
 
 
@app.route("/export/csv")
def export_csv():
    """
    GET /export/csv
    Streams all history as a downloadable CSV file.
    """
    def generate():
        with data_lock:
            snap = list(history)
 
        if not snap:
            yield "No data recorded yet\n"
            return
 
        headers = list(snap[0].keys())
        yield ",".join(headers) + "\n"
        for row in snap:
            yield ",".join(str(row.get(h, "")) for h in headers) + "\n"
 
    return Response(
        generate(),
        mimetype="text/csv",
        headers={"Content-Disposition": "attachment; filename=robot_data.csv"}
    )
 
 
@app.route("/reset", methods=["POST"])
def reset_data():
    """POST /reset — clears history and map data."""
    with data_lock:
        history.clear()
        map_data.clear()
    return jsonify({"status": "ok", "message": "Data cleared"})
 
 
# ─────────────────────────────────────────────
#  STARTUP
# ─────────────────────────────────────────────
def start_background():
    if DEMO_MODE:
        app.logger.info("⚡ Running in DEMO MODE — generating simulated data")
        t = threading.Thread(target=demo_generator, daemon=True)
    else:
        app.logger.info(f"🔵 Connecting to serial port: {SERIAL_PORT} @ {BAUD_RATE} baud")
        t = threading.Thread(target=serial_reader, daemon=True)
    t.start()
 
 
if __name__ == "__main__":
    start_background()
    app.run(debug=True, host="0.0.0.0", port=5001, use_reloader=False)
 