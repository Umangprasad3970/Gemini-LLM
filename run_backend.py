import sys
import socket
import argparse
import uvicorn
from pathlib import Path

# Add backend directory to sys.path
backend_dir = Path(__file__).resolve().parent / "backend"
sys.path.insert(0, str(backend_dir))

from app.core.config import settings

def is_port_in_use(host: str, port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        return s.connect_ex((host, port)) == 0

def find_available_port(host: str, starting_port: int = 8000) -> int:
    port = starting_port
    while port < starting_port + 20:
        if not is_port_in_use(host, port):
            return port
        port += 1
    return starting_port

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="AI Web QA Platform Backend Server")
    parser.add_argument("--port", type=int, default=settings.PORT, help="Port to listen on (default 8000)")
    parser.add_argument("--host", type=str, default=settings.HOST, help="Host to listen on (default 127.0.0.1)")
    args = parser.parse_args()

    port = args.port
    host = args.host

    if is_port_in_use(host, port):
        free_port = find_available_port(host, port + 1)
        print(f"[!] Warning: Port {port} is already in use by another running instance.")
        print(f"[*] Automatically falling back to available port: {free_port}")
        port = free_port

    print(f"============================================================")
    print(f"Starting {settings.PROJECT_NAME} v{settings.VERSION}")
    print(f"API Server listening on: http://{host}:{port}")
    print(f"Interactive Swagger Docs: http://{host}:{port}/docs")
    print(f"Health Check: http://{host}:{port}{settings.API_V1_PREFIX}/system/health")
    print(f"============================================================")

    uvicorn.run("app.main:app", host=host, port=port, reload=False, app_dir=str(backend_dir))
