# modules/cs2_log_watcher.py

import time
import threading
import logging
import re
import os

# --- Logging Setup ---
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(module)s - %(levelname)s - %(message)s')

class CS2LogWatcher:
    """
    Watches the CS2 console.log file for specific events, like killfeeds.
    """
    def __init__(self, log_file_path, persona_bridge):
        # A typical path might be: "C:/Program Files (x86)/Steam/steamapps/common/Counter-Strike Global Offensive/game/csgo/console.log"
        # This should be configured by the user.
        self.log_file_path = log_file_path
        self.persona_bridge = persona_bridge
        self.running = False
        self.thread = None
        # Regex to capture simple kill events. Example: "Player1 killed Player2 with ak47"
        self.kill_regex = re.compile(r"(.+?) killed (.+?) with (\w+)")

    def start(self):
        """Starts the log watching thread."""
        if not os.path.exists(self.log_file_path):
            logging.error(f"CS2 log file not found at: {self.log_file_path}. Log watcher will not start.")
            return

        self.running = True
        self.thread = threading.Thread(target=self._watch_log, daemon=True)
        self.thread.start()
        logging.info(f"Started watching CS2 log file: {self.log_file_path}")

    def stop(self):
        """Stops the log watching thread."""
        self.running = False
        if self.thread:
            self.thread.join()
        logging.info("Stopped watching CS2 log file.")

    def _watch_log(self):
        """The core method that 'tails' the log file."""
        with open(self.log_file_path, 'r', encoding='utf-8', errors='ignore') as file:
            # Go to the end of the file
            file.seek(0, 2)
            while self.running:
                line = file.readline()
                if not line:
                    time.sleep(0.1)  # Sleep briefly
                    continue

                self._parse_line(line.strip())

    def _parse_line(self, line):
        """Parses a line from the log and triggers events if a pattern matches."""
        kill_match = self.kill_regex.search(line)
        if kill_match:
            killer, victim, weapon = kill_match.groups()
            logging.info(f"LOG EVENT: Kill detected. Killer: {killer}, Victim: {victim}, Weapon: {weapon}")
            # This is where you would trigger a persona event.
            self.persona_bridge.process_log_event("kill", killer=killer, victim=victim, weapon=weapon)


if __name__ == '__main__':
    # --- Example Usage ---
    # To test this, you need a dummy log file.

    dummy_log_path = "dummy_console.log"

    # Create the dummy file
    with open(dummy_log_path, "w") as f:
        f.write("Game started...\n")
        f.write("Player connected.\n")

    # Mock Persona Bridge for testing
    class MockBridge:
        def process_log_event(self, event_type, **kwargs):
            print(f"[MockBridge] Received log event: {event_type} with data {kwargs}")

    watcher = CS2LogWatcher(dummy_log_path, MockBridge())
    watcher.start()

    print(f"Watching '{dummy_log_path}' for new lines. Add a kill event to the file.")
    print("Example: 'Streamer killed Enemy with awp'")

    # Simulate new lines being added to the log
    try:
        time.sleep(5)
        with open(dummy_log_path, "a") as f:
            f.write("Streamer killed Enemy with awp\n")
        time.sleep(5)
    except KeyboardInterrupt:
        pass
    finally:
        watcher.stop()
        os.remove(dummy_log_path) # Clean up the dummy file
        print("\nLog watcher stopped.")
