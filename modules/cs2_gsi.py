# modules/cs2_gsi.py

import os
import logging
from flask import Flask, request, jsonify
from threading import Thread
from dotenv import load_dotenv

# --- Logging Setup ---
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(module)s - %(levelname)s - %(message)s')

# --- Load Environment Variables ---
load_dotenv()

class CS2GSI_Server:
    """
    A Flask server to receive Game State Integration data from CS2.
    """
    def __init__(self, host='127.0.0.1'):
        self.app = Flask(__name__)
        self.host = host
        self.port = int(os.getenv("HTTP_PORT", 3000))
        self.latest_gamestate = None

        # --- Route to handle GSI data ---
        @self.app.route('/', methods=['POST'])
        def handle_gsi():
            if request.is_json:
                data = request.get_json()
                self.latest_gamestate = data
                logging.info(f"Received CS2 GSI data: {str(data)[:200]}...") # Log a snippet

                # --- Callback to process the data ---
                if 'gsi_callback' in self.app.config:
                    self.app.config['gsi_callback'](data)

                return jsonify({"status": "success"}), 200
            else:
                logging.warning("Received non-JSON request to GSI endpoint.")
                return jsonify({"status": "error", "message": "Request must be JSON"}), 400

    def run(self):
        """
        Runs the Flask server in a separate thread.
        """
        # Running Flask in a thread is common for embedding in other apps
        # Use werkzeug's development server for simplicity. For production, a more robust
        # server like Gunicorn or Waitress would be used.
        server_thread = Thread(target=lambda: self.app.run(host=self.host, port=self.port, debug=False))
        server_thread.daemon = True
        server_thread.start()
        logging.info(f"CS2 GSI Server started and listening on http://{self.host}:{self.port}")

    def get_latest_gamestate(self):
        """
        Returns the most recently received game state.
        """
        return self.latest_gamestate

if __name__ == '__main__':
    # --- Example Usage ---
    import time

    print("Starting CS2 GSI Server for demonstration.")
    print("To test, you need to configure CS2 to send GSI data to this server.")
    print("Create a file named 'gamestate_integration_kiro.cfg' in 'csgo/cfg' folder with the following content:")
    print(f"""
    "Kiro GSI"
    {{
     "uri" "http://127.0.0.1:{os.getenv("HTTP_PORT", 3000)}"
     "timeout" "5.0"
     "buffer"  "0.1"
     "throttle" "0.5"
     "heartbeat" "15.0"
     "data"
     {{
      "provider"            "1"
      "map"                 "1"
      "round"               "1"
      "player_id"           "1"
      "player_state"        "1"
      "player_weapons"      "1"
      "player_match_stats"  "1"
     }}
    }}
    """)

    gsi_server = CS2GSI_Server()
    gsi_server.run()

    # Keep the main thread alive to see logs
    try:
        while True:
            time.sleep(10)
            latest_state = gsi_server.get_latest_gamestate()
            if latest_state:
                print("\n--- Latest Game State Snippet ---")
                print(latest_state.get('round', 'No round data yet.'))
                print("---------------------------------")

    except KeyboardInterrupt:
        print("Stopping GSI server.")
