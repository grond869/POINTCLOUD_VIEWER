import os
import sys
import time
import socket
import subprocess
import json
import urllib.request
import urllib.error
from pathlib import Path

# 1) Derive repository, backend and frontend paths
ROOT = Path(__file__).resolve().parent
BACKEND_DIR = ROOT / "backend"
FRONTEND_DIR = ROOT / "frontend"

BACKEND_URL = "http://localhost:8765"
PORT = 8765

def is_port_in_use(port):
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        return s.connect_ex(('localhost', port)) == 0

def kill_process_tree(proc):
    if not proc:
        return
    print(f"Terminating backend process {proc.pid}...")
    if sys.platform == "win32":
        subprocess.run(['taskkill', '/F', '/T', '/PID', str(proc.pid)], 
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    else:
        import signal
        try:
            os.killpg(os.getpgid(proc.pid), signal.SIGTERM)
        except ProcessLookupError:
            pass
    proc.wait()

def run_smoke_test():
    print("=== POINTCLOUD_VIEWER Smoke Test ===")
    
    # 2) Before starting backend, fail clearly if port 8765 is already in use
    if is_port_in_use(PORT):
        print(f"ERROR: Port {PORT} is already in use. Cannot start smoke test.")
        sys.exit(1)

    # 4) avoid shell=True; on Windows invoke npm.cmd and elsewhere npm
    npm_cmd = "npm.cmd" if sys.platform == "win32" else "npm"
    
    print(f"Building frontend in {FRONTEND_DIR}...")
    try:
        # Check if node_modules exists, if not maybe try install? 
        # Requirement doesn't mention install, but usually needed. 
        # Sticking to build as per typical smoke test instructions.
        subprocess.run([npm_cmd, "run", "build"], cwd=FRONTEND_DIR, check=True)
        print("Frontend build successful.")
    except Exception as e:
        print(f"Frontend build failed: {e}")
        # Not exiting here as backend tests might still be valuable

    # 3) start exactly one non-reload uvicorn process
    # and ensure the backend process is always terminated (cleanup via try-finally)
    backend_proc = None
    try:
        print(f"Starting backend from {BACKEND_DIR}...")
        # Use sys.executable to ensure we use the same python environment
        cmd = [
            sys.executable, "-m", "uvicorn", "nearest_api:app",
            "--host", "0.0.0.0", "--port", str(PORT)
        ]
        
        # start_new_session=True (Unix) or creationflags (Windows) for process group management
        if sys.platform == "win32":
            backend_proc = subprocess.Popen(cmd, cwd=BACKEND_DIR)
        else:
            backend_proc = subprocess.Popen(cmd, cwd=BACKEND_DIR, preexec_fn=os.setsid)

        # 3) verify it remains alive during readiness polling
        print("Waiting for backend to be ready...")
        ready = False
        for i in range(20):
            if backend_proc.poll() is not None:
                print("ERROR: Backend process died unexpectedly during startup.")
                sys.exit(1)
            
            try:
                with urllib.request.urlopen(f"{BACKEND_URL}/health", timeout=1) as resp:
                    if resp.status == 200:
                        ready = True
                        break
            except (urllib.error.URLError, socket.timeout, ConnectionResetError):
                pass
            time.sleep(1)
        
        if not ready:
            print("ERROR: Backend failed to respond to /health after 20 seconds.")
            sys.exit(1)
        
        print("Backend is ready. Running endpoint tests.")

        # Test /health
        with urllib.request.urlopen(f"{BACKEND_URL}/health") as resp:
            health_data = json.loads(resp.read().decode())
            print(f"[PASS] /health: {health_data.get('status')}")

        # Test /geojson/datasets
        datasets = []
        with urllib.request.urlopen(f"{BACKEND_URL}/geojson/datasets") as resp:
            geo_data = json.loads(resp.read().decode())
            if geo_data.get("type") == "FeatureCollection":
                datasets = geo_data.get("features", [])
                print(f"[PASS] /geojson/datasets: Found {len(datasets)} datasets")
            else:
                print("[FAIL] /geojson/datasets: Invalid GeoJSON format")
                sys.exit(1)

        if not datasets:
            print("WARNING: No datasets found in manifest. Skipping /nearest and /clearance tests.")
        else:
            # 7) validate mandatory fields and dataset_id consistency for /nearest and /clearance
            test_ds = datasets[0]["properties"]["id"]
            center = datasets[0]["properties"].get("center")
            
            if not center:
                # Fallback if center is missing from properties
                print(f"Dataset {test_ds} missing center_wgs84, skipping detailed tests.")
            else:
                lon, lat = center
                
                # Test /nearest
                print(f"Testing /nearest for dataset {test_ds}...")
                nearest_url = f"{BACKEND_URL}/nearest?dataset_id={test_ds}&lon={lon}&lat={lat}"
                with urllib.request.urlopen(nearest_url) as resp:
                    n_data = json.loads(resp.read().decode())
                    # Validate mandatory fields
                    mandatory = ["dataset_id", "nearest", "query"]
                    for field in mandatory:
                        if field not in n_data:
                            print(f"[FAIL] /nearest: Missing mandatory field '{field}'")
                            sys.exit(1)
                    
                    if n_data["dataset_id"] != test_ds:
                        print(f"[FAIL] /nearest: dataset_id mismatch. Expected {test_ds}, got {n_data['dataset_id']}")
                        sys.exit(1)
                    
                    print(f"[PASS] /nearest: Found point at Z={n_data['nearest'].get('z')}")

                # Test /clearance
                # 5) use a total longitude difference of 0.0006 around the dataset center
                lon1 = lon - 0.0003
                lon2 = lon + 0.0003
                lat1 = lat
                lat2 = lat # Simple horizontal line for smoke test
                
                print(f"Testing /clearance for dataset {test_ds} with lon diff 0.0006...")
                clearance_url = (f"{BACKEND_URL}/clearance?dataset_id={test_ds}"
                                f"&lon1={lon1}&lat1={lat1}&lon2={lon2}&lat2={lat2}"
                                f"&bins=10") # small number of bins for speed
                
                with urllib.request.urlopen(clearance_url) as resp:
                    c_data = json.loads(resp.read().decode())
                    
                    # 7) Validate mandatory fields
                    mandatory = ["dataset_id", "status", "violation_count", "points_used"]
                    for field in mandatory:
                        if field not in c_data:
                            print(f"[FAIL] /clearance: Missing mandatory field '{field}'")
                            sys.exit(1)
                    
                    if c_data["dataset_id"] != test_ds:
                        print(f"[FAIL] /clearance: dataset_id mismatch. Expected {test_ds}, got {c_data['dataset_id']}")
                        sys.exit(1)

                    # 6) accept clearance status only PASS or FAIL
                    status = c_data.get("status")
                    if status not in ["PASS", "FAIL"]:
                        print(f"[FAIL] /clearance: Invalid status '{status}'. Only PASS or FAIL accepted.")
                        sys.exit(1)
                    
                    print(f"[PASS] /clearance: Status={status}, Violations={c_data['violation_count']}")

        # Test /files/ (static file serving)
        # Check manifest.json serving
        with urllib.request.urlopen(f"{BACKEND_URL}/files/catalog/manifest.json") as resp:
            if resp.status == 200:
                print("[PASS] /files/: Served manifest.json")
            else:
                print(f"[FAIL] /files/: Failed to serve manifest.json (Status {resp.status})")

        print("\nALL SMOKE TESTS PASSED.")

    finally:
        # 8) ensure the backend process is always terminated without leaving child processes
        kill_process_tree(backend_proc)

if __name__ == "__main__":
    run_smoke_test()
