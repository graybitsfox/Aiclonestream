# main.py

import logging
import time
import os
import numpy as np
import wave
import tempfile
import asyncio
import concurrent.futures
from dotenv import load_dotenv
from openai import OpenAI

from modules.audio_tools import AudioProcessor
from modules.vad_detector import VADDetector
from modules.tts_manager import TTSManager
from modules.realtime_streamer import RealtimeStreamer
from modules.obs_stream import OBSManager
from modules.cs2_gsi import CS2GSI_Server
from modules.persona_bridge import PersonaBridge
from modules.persona import Persona
from modules.cs2_log_watcher import CS2LogWatcher

load_dotenv()
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
log = logging.getLogger(__name__)

SILENCE_THRESHOLD_SECONDS = 1.5
VAD_SENSITIVITY = 3
SAMPLE_RATE = 16000
CHANNELS = 1
SAMPLE_WIDTH = 2

class AiStreamTwin:
    def __init__(self, loop):
        self.loop = loop
        log.info("Initializing Kiro, the AI Stream Twin...")

        self.openai_client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))

        self.audio_processor = AudioProcessor(sample_rate=SAMPLE_RATE, channels=CHANNELS)
        self.vad_detector = VADDetector(VAD_SENSITIVITY)
        self.tts_manager = TTSManager()
        self.streamer = RealtimeStreamer()
        self.obs_manager = OBSManager()

        self.persona = Persona(self.tts_manager, self.streamer, self.obs_manager, self.loop) # Pass the loop here
        self.persona_bridge = PersonaBridge(self.persona, self.loop)

        self.gsi_server = CS2GSI_Server()
        self.gsi_server.app.config['gsi_callback'] = self.persona_bridge.process_gsi_event

        cs2_log_path = os.getenv("CS2_CONSOLE_LOG_PATH")
        self.log_watcher = CS2LogWatcher(cs2_log_path, self.persona_bridge) if cs2_log_path else None

        self.is_running = False
        self.executor = concurrent.futures.ThreadPoolExecutor(max_workers=3) # VAD, GSI, Log

    async def start(self):
        self.is_running = True
        self.obs_manager.connect()
        await self.persona.vts_manager.connect()

        self.loop.run_in_executor(self.executor, self.gsi_server.run)
        if self.log_watcher:
            self.loop.run_in_executor(self.executor, self.log_watcher.start)

        log.info("Starting VAD loop in a separate thread...")
        self.loop.run_in_executor(self.executor, self.run_vad_loop)

    async def stop(self):
        self.is_running = False
        if self.log_watcher: self.log_watcher.stop()
        self.executor.shutdown(wait=True)
        self.obs_manager.disconnect()
        await self.persona.vts_manager.disconnect()
        log.info("Kiro is shutting down.")

    def _transcribe_audio(self, audio_data: bytes) -> str:
        with tempfile.NamedTemporaryFile(delete=False, suffix=".wav") as tmp_file:
            with wave.open(tmp_file, 'wb') as wf:
                wf.setnchannels(CHANNELS); wf.setsampwidth(SAMPLE_WIDTH); wf.setframerate(SAMPLE_RATE)
                wf.writeframes(audio_data)
        try:
            with open(tmp_file.name, 'rb') as f:
                return self.openai_client.audio.transcriptions.create(model="whisper-1", file=f, language="ru").text
        except Exception as e:
            log.error(f"Transcription failed: {e}")
            return ""
        finally:
            os.remove(tmp_file.name)

    def run_vad_loop(self):
        stream = self.audio_processor.record_audio_stream()
        if not stream: return

        speech_buffer, silence_counter, is_speaking = [], 0, False
        silence_frames = int((SILENCE_THRESHOLD_SECONDS * 1000) / VADDetector.frame_duration_ms)

        while self.is_running:
            try:
                chunk = self.audio_processor.get_audio_chunk()
                if self.vad_detector.is_speech(chunk):
                    speech_buffer.append(chunk); is_speaking = True; silence_counter = 0
                elif is_speaking:
                    silence_counter += 1
                    if silence_counter > silence_frames:
                        audio_data = b''.join(np.concatenate(speech_buffer).tobytes())
                        text = self._transcribe_audio(audio_data)
                        if text:
                            log.info(f"Transcription: '{text}'")
                            asyncio.run_coroutine_threadsafe(self.persona.on_event("user_speech", text=text), self.loop)
                        speech_buffer, is_speaking, silence_counter = [], False, 0
            except Exception as e:
                log.error(f"Error in VAD loop: {e}", exc_info=True)
                time.sleep(1)

async def main():
    loop = asyncio.get_running_loop()
    ai_twin = AiStreamTwin(loop)
    try:
        await ai_twin.start()
        while ai_twin.is_running: await asyncio.sleep(1)
    except KeyboardInterrupt:
        log.info("Shutdown signal received.")
    finally:
        await ai_twin.stop()

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        log.info("Application terminated.")
