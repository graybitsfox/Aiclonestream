# modules/vad_detector.py

import webrtcvad
import numpy as np
import logging
from collections import deque

# --- Logging Setup ---
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(module)s - %(levelname)s - %(message)s')

# --- Constants ---
VAD_AGGRESSIVENESS = 3  # 0 to 3. 3 is the most aggressive in filtering out non-speech.
VAD_FRAME_MS = 30  # Duration of a frame in ms, must be 10, 20, or 30
VAD_SAMPLE_RATE = 16000  # Must be 8000, 16000, 32000, or 48000
VAD_CHUNK_SIZE = int(VAD_SAMPLE_RATE * (VAD_FRAME_MS / 1000.0)) # Bytes per frame

class VADDetector:
    """
    Detects voice activity in a stream of audio data.
    """
    def __init__(self, aggressiveness=VAD_AGGRESSIVENESS):
        self.vad = webrtcvad.Vad(aggressiveness)
        self.sample_rate = VAD_SAMPLE_RATE
        self.frame_duration_ms = VAD_FRAME_MS

        # Ring buffer to hold audio data for analysis
        self.buffer = deque(maxlen=50) # Buffer about 1.5 seconds of audio history
        self.voiced_frames_count = 0

    def is_speech(self, audio_frame):
        """
        Analyzes an audio frame to determine if it contains speech.

        Args:
            audio_frame (bytes or np.ndarray): A single frame of audio data.
                                               Must be 16-bit PCM mono.
                                               Length must be VAD_CHUNK_SIZE.

        Returns:
            bool: True if the frame is considered speech, False otherwise.
        """
        # webrtcvad expects bytes
        if isinstance(audio_frame, np.ndarray):
            # Ensure it's 16-bit integer
            if audio_frame.dtype != np.int16:
                logging.warning("Audio frame is not int16, VAD might be inaccurate.")
            audio_frame = audio_frame.tobytes()

        if len(audio_frame) != VAD_CHUNK_SIZE * 2: # 2 bytes per 16-bit sample
             logging.warning(f"Incorrect frame size for VAD: {len(audio_frame)}. Expected {VAD_CHUNK_SIZE * 2}")
             return False

        try:
            return self.vad.is_speech(audio_frame, self.sample_rate)
        except Exception as e:
            logging.error(f"Error in VAD processing: {e}")
            return False

if __name__ == '__main__':
    # This is a simple demonstration of the VAD detector.
    # It creates a dummy audio frame and checks if it's speech.

    vad_detector = VADDetector()

    # Create a dummy silent frame (zeros)
    silent_frame = np.zeros(VAD_CHUNK_SIZE, dtype=np.int16)
    is_speech = vad_detector.is_speech(silent_frame)
    print(f"Is the silent frame detected as speech? {'Yes' if is_speech else 'No'}") # Expected: No

    # Create a dummy noisy frame (random data)
    # This is not a perfect representation of voice, but it's not silence.
    noisy_frame = (np.random.rand(VAD_CHUNK_SIZE) * 30000).astype(np.int16)
    is_speech = vad_detector.is_speech(noisy_frame)
    print(f"Is the noisy frame detected as speech? {'Yes' if is_speech else 'No'}") # Expected: Yes (usually)
