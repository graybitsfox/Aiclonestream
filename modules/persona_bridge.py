# modules/persona_bridge.py

import logging
import os
from threading import Lock
import asyncio

# --- Logging Setup ---
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(module)s - %(levelname)s - %(message)s')

class PersonaBridge:
    """
    Analyzes game state data and translates it into events for the Persona module.
    This acts as a "bridge" between raw game data and AI personality logic.
    It is designed to be called from synchronous threads and will safely schedule
    coroutines on the main asyncio event loop.
    """
    def __init__(self, persona, loop):
        self.persona = persona
        self.loop = loop  # The main asyncio event loop
        self.previous_state = {}
        self.state_lock = Lock()

    def _trigger_event(self, event_name: str, **kwargs):
        """Safely schedules the persona event on the main asyncio loop from a thread."""
        asyncio.run_coroutine_threadsafe(
            self.persona.on_event(event_name, **kwargs), self.loop
        )

    def process_gsi_event(self, new_state: dict):
        """
        Processes a new game state from the CS2 GSI server and triggers persona events.
        """
        with self.state_lock:
            # --- Check for significant changes to trigger events ---
            self._check_round_phase(new_state)
            self._check_player_health(new_state)
            self._check_win_loss(new_state)

            # Update the previous state for the next comparison
            self.previous_state = new_state.copy()

    def _get_nested_value(self, state, keys, default=None):
        """Helper to safely get a value from a nested dictionary."""
        val = state
        for key in keys:
            if isinstance(val, dict) and key in val:
                val = val[key]
            else:
                return default
        return val

    def _check_round_phase(self, state):
        """Check for round start or end."""
        current_phase = self._get_nested_value(state, ['round', 'phase'])
        previous_phase = self._get_nested_value(self.previous_state, ['round', 'phase'])

        if current_phase != previous_phase:
            if current_phase == 'live':
                logging.info("EVENT: Round has started.")
                self._trigger_event("round_start")
            elif current_phase == 'over':
                logging.info("EVENT: Round is over.")
                self._trigger_event("round_over")

    def _check_player_health(self, state):
        """Check if player health has dropped to a critical level."""
        current_health = self._get_nested_value(state, ['player', 'state', 'health'])
        previous_health = self._get_nested_value(self.previous_state, ['player', 'state', 'health'], 100)

        if current_health is not None and current_health <= 30 and previous_health > 30:
            logging.info(f"EVENT: Player health is low ({current_health} HP).")
            self._trigger_event("low_hp", health=current_health)

    def _check_win_loss(self, state):
        """Check for round win/loss event for the player's team."""
        round_wins = self._get_nested_value(state, ['map', 'round_wins'])
        prev_round_wins = self._get_nested_value(self.previous_state, ['map', 'round_wins'], {})

        if not round_wins or not prev_round_wins: return

        player_team = self._get_nested_value(state, ['player', 'team'])

        if player_team:
            team_key = 'CT' if player_team == 'CT' else 'T'
            if round_wins.get(team_key, 0) > prev_round_wins.get(team_key, 0):
                 logging.info(f"EVENT: Player's team ({player_team}) won the round.")
                 self._trigger_event("round_win")

    def process_log_event(self, event_name: str, **kwargs):
        """Processes an event from the CS2LogWatcher."""
        if event_name == "kill":
            killer = kwargs.get('killer')
            victim = kwargs.get('victim')
            streamer_name = os.getenv("STREAMER_NAME", "Streamer")
            if killer == streamer_name:
                self._trigger_event("player_kill", victim=victim)
            elif victim == streamer_name:
                self._trigger_event("player_death", killer=killer)
