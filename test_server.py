#!/usr/bin/env python3
"""Test server for HiOrg Calendar integration development."""

import json
from http.server import HTTPServer, BaseHTTPRequestHandler
import logging
from pathlib import Path

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Default address and port
ADDRESS = '0.0.0.0'
PORT = 8080

# Path to the sample JSON file
SAMPLE_FILE = Path(__file__).parent / "sample.json"


class HiOrgTestHandler(BaseHTTPRequestHandler):
    """HTTP request handler for test server."""

    def do_GET(self):
        """Handle GET requests."""
        if self.path.startswith("/calendar"):
            self.send_calendar_response()
        else:
            self.send_404()

    def send_calendar_response(self):
        """Send calendar JSON response."""
        try:
            # Read the sample JSON file
            with open(SAMPLE_FILE, 'r', encoding='utf-8') as f:
                data = json.load(f)

            # Send response
            self.send_response(200)
            self.send_header('Content-Type', 'application/json; charset=utf-8')
            self.send_header('Access-Control-Allow-Origin', '*')
            self.end_headers()

            # Write JSON response
            response_json = json.dumps(data, ensure_ascii=False)
            self.wfile.write(response_json.encode('utf-8'))

            logger.info(f"Served calendar data: {len(data.get('data', []))} entries")

        except FileNotFoundError:
            logger.error(f"Sample file not found: {SAMPLE_FILE}")
            self.send_error(500, "Sample file not found")
        except json.JSONDecodeError as e:
            logger.error(f"Invalid JSON in sample file: {e}")
            self.send_error(500, "Invalid JSON in sample file")
        except Exception as e:
            logger.error(f"Error serving calendar: {e}")
            self.send_error(500, f"Server error: {str(e)}")

    def send_404(self):
        """Send 404 response."""
        self.send_response(404)
        self.send_header('Content-Type', 'application/json')
        self.end_headers()
        response = json.dumps({
            "success": False,
            "status": "404",
            "error": "Not found"
        })
        self.wfile.write(response.encode('utf-8'))

    def log_message(self, format, *args):
        """Override to customize logging."""
        logger.info(f"{self.address_string()} - {format % args}")


def run_server(address=ADDRESS, port=PORT):
    """Run the test server."""
    # Check if sample file exists
    if not SAMPLE_FILE.exists():
        logger.error(f"Sample file not found at: {SAMPLE_FILE}")
        logger.error("Please ensure 'sample.json' exists in the same directory")
        return

    server_address = (address, port)
    httpd = HTTPServer(server_address, HiOrgTestHandler)

    logger.info("=" * 70)
    logger.info("HiOrg Calendar Test Server")
    logger.info("=" * 70)
    logger.info(f"Server running on: http://{address}:{port}")
    logger.info(f"Calendar endpoint: http://{address}:{port}/calendar")
    if address == '0.0.0.0':
        logger.info(f"Accessible via: http://localhost:{port}/calendar")
    logger.info(f"Sample data file: {SAMPLE_FILE}")
    logger.info("=" * 70)
    logger.info("Press Ctrl+C to stop the server")
    logger.info("")

    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        logger.info("\nShutting down server...")
        httpd.shutdown()
        logger.info("Server stopped")


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="HiOrg Calendar Test Server")
    parser.add_argument(
        '-a', '--address',
        type=str,
        default=ADDRESS,
        help=f'Address to bind the server to (default: {ADDRESS}, use 0.0.0.0 for all interfaces, 127.0.0.1 for localhost only)'
    )
    parser.add_argument(
        '-p', '--port',
        type=int,
        default=PORT,
        help=f'Port to run the server on (default: {PORT})'
    )

    args = parser.parse_args()
    run_server(args.address, args.port)
