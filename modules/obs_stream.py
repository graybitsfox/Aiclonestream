# modules/obs_stream.py

import websocket
import json
import threading
import time
import os
import logging
from dotenv import load_dotenv

# --- Logging Setup ---
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(module)s - %(levelname)s - %(message)s')

# --- Load Environment Variables ---
load_dotenv()

class OBSManager:
    """
    Manages the connection and interaction with OBS via the WebSocket API.
    """
    def __init__(self):
        self.host = os.getenv("OBS_HOST", "localhost")
        self.port = os.getenv("OBS_PORT", 4455)
        self.password = os.getenv("OBS_PASSWORD")

        self.ws_url = f"ws://{self.host}:{self.port}"
        self.ws = None
        self.thread = None
        self.is_connected = False
        self.request_id_counter = 1

    def connect(self):
        """
        Connects to the OBS WebSocket in a separate thread.
        """
        if self.is_connected:
            logging.warning("Already connected to OBS.")
            return

        self.ws = websocket.WebSocketApp(
            self.ws_url,
            on_open=self._on_open,
            on_message=self._on_message,
            on_error=self._on_error,
            on_close=self._on_close
        )
        self.thread = threading.Thread(target=self.ws.run_forever)
        self.thread.daemon = True
        self.thread.start()
        logging.info("Attempting to connect to OBS WebSocket...")

    def disconnect(self):
        """
        Disconnects from the OBS WebSocket.
        """
        if self.ws:
            self.ws.close()
            logging.info("Disconnected from OBS WebSocket.")
            self.is_connected = False

    def _on_open(self, ws):
        logging.info("OBS WebSocket connection opened.")
        # OBS WebSocket v5 requires an identification step
        identify_payload = {
            "op": 1,
            "d": {
                "rpcVersion": 1,
                "authentication": self.password if self.password else "",
                "eventSubscriptions": 0 # We are not subscribing to events for now
            }
        }
        ws.send(json.dumps(identify_payload))

    def _on_message(self, ws, message):
        msg = json.loads(message)
        # Check for the result of the identification handshake
        if msg['op'] == 2: # Identified
            logging.info("Successfully identified with OBS WebSocket.")
            self.is_connected = True
        elif 'd' in msg and 'requestStatus' in msg['d']:
             # This is a response to a request we sent
            if msg['d']['requestStatus']['result']:
                 logging.info(f"OBS Request successful: {msg['d']['requestType']}")
            else:
                 logging.error(f"OBS Request failed: {msg['d']['requestType']} - {msg['d']['requestStatus']['comment']}")

    def _on_error(self, ws, error):
        logging.error(f"OBS WebSocket error: {error}")
        self.is_connected = False

    def _on_close(self, ws, close_status_code, close_msg):
        logging.info(f"OBS WebSocket connection closed. Code: {close_status_code}, Msg: {close_msg}")
        self.is_connected = False

    def _send_request(self, request_type, request_data={}):
        """Helper to send a request to OBS."""
        if not self.is_connected:
            logging.error("Cannot send request, not connected to OBS.")
            return

        payload = {
            "op": 6, # Request
            "d": {
                "requestType": request_type,
                "requestId": str(self.request_id_counter),
                "requestData": request_data
            }
        }
        self.ws.send(json.dumps(payload))
        self.request_id_counter += 1

    def set_text_source_content(self, source_name: str, text: str, scene_name: str = None):
        """
        Sets the text of a GDI Text or Text (FreeType 2) source in OBS.

        Args:
            source_name (str): The name of the text source in OBS.
            text (str): The text to display.
            scene_name (str, optional): The scene the source is in. If not provided,
                                        OBS will search for the source.
        """
        request_data = {
            "inputName": source_name,
            "inputSettings": {
                "text": text
            }
        }
        self._send_request("SetInputSettings", request_data)

if __name__ == '__main__':
    # --- Example Usage ---
    # Make sure OBS is running and the WebSocket server is enabled.
    # Set your OBS_PASSWORD in the .env file.

    obs_manager = OBSManager()
    obs_manager.connect()

    # Wait for connection
    time.sleep(3)

    if obs_manager.is_connected:
        print("Connected to OBS. Sending a test message to a text source.")
        # IMPORTANT: You must have a text source named "Kiro_Subtitles" in OBS for this to work.
        obs_manager.set_text_source_content("Kiro_Subtitles", "Это тестовое сообщение от Kiro.")
        time.sleep(5)
        obs_manager.set_text_source_content("Kiro_Subtitles", "") # Clear the text
        obs_manager.disconnect()
    else:
        print("Failed to connect to OBS. Please check your settings in .env and ensure OBS is running.")
