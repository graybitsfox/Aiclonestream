# modules/tts_manager.py

import os
import logging
from elevenlabs.client import ElevenLabs
from elevenlabs import save
from dotenv import load_dotenv

# --- Logging Setup ---
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(module)s - %(levelname)s - %(message)s')

# --- Load Environment Variables ---
load_dotenv()

class TTSManager:
    """
    Manages Text-to-Speech conversion using the ElevenLabs API.
    """
    def __init__(self):
        self.api_key = os.getenv("ELEVENLABS_API_KEY")
        if not self.api_key:
            logging.error("ELEVENLABS_API_KEY not found in .env file.")
            raise ValueError("ELEVENLABS_API_KEY is not set.")

        try:
            self.client = ElevenLabs(api_key=self.api_key)
            logging.info("ElevenLabs client initialized successfully.")
        except Exception as e:
            logging.error(f"Failed to initialize ElevenLabs client: {e}")
            self.client = None

    def generate_audio(self, text: str, voice: str = "Kiro", model: str = "eleven_multilingual_v2") -> bytes:
        """
        Generates audio from text using the specified voice and model.

        Args:
            text (str): The text to convert to speech.
            voice (str): The name of the voice to use. Defaults to "Kiro".
            model (str): The TTS model to use.

        Returns:
            bytes: The raw audio data in MP3 format, or None if generation fails.
        """
        if not self.client:
            logging.error("Cannot generate audio, ElevenLabs client is not initialized.")
            return None

        logging.info(f"Generating audio for text: '{text[:30]}...' with voice '{voice}'")

        try:
            # The API call returns a generator of audio chunks (bytes)
            audio_stream = self.client.generate(
                text=text,
                voice=voice,
                model=model,
                stream=True
            )

            # Concatenate the chunks into a single bytes object
            audio_bytes = b"".join(chunk for chunk in audio_stream)

            logging.info(f"Successfully generated {len(audio_bytes)} bytes of audio.")
            return audio_bytes

        except Exception as e:
            logging.error(f"An error occurred during ElevenLabs audio generation: {e}")
            return None

    def save_audio_to_file(self, audio_data: bytes, file_path: str) -> bool:
        """
        Saves audio data to a file.

        Args:
            audio_data (bytes): The raw audio data.
            file_path (str): The path to save the file (e.g., "output.mp3").

        Returns:
            bool: True if saving was successful, False otherwise.
        """
        if not audio_data:
            logging.error("Cannot save audio, audio_data is empty.")
            return False

        try:
            with open(file_path, "wb") as f:
                f.write(audio_data)
            logging.info(f"Audio saved successfully to {file_path}")
            return True
        except Exception as e:
            logging.error(f"Failed to save audio to file {file_path}: {e}")
            return False

if __name__ == '__main__':
    # --- Example Usage ---
    # Make sure you have a .env file with your ELEVENLABS_API_KEY

    tts_manager = TTSManager()

    if tts_manager.client:
        sample_text = "Привет, мир! Это тестовое сообщение от Kiro."
        audio_data = tts_manager.generate_audio(sample_text, voice="Rachel") # Using a default voice

        if audio_data:
            tts_manager.save_audio_to_file(audio_data, "test_output.mp3")
        else:
            print("Failed to generate audio.")
    else:
        print("Could not run example because ElevenLabs client failed to initialize.")
