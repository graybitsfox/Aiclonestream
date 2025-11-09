# modules/audio_tools.py

import sounddevice as sd
import numpy as np
import queue
import logging

# --- Logging Setup ---
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(module)s - %(levelname)s - %(message)s')

# --- Constants ---
# We'll use a sample rate that's common for voice and supported by VAD
VAD_SAMPLE_RATE = 16000
VAD_CHUNK_SIZE = 480  # 30ms chunk for webrtcvad

class AudioProcessor:
    """
    Handles audio input/output operations like listing devices and recording audio.
    """
    def __init__(self, sample_rate=VAD_SAMPLE_RATE, channels=1):
        self.sample_rate = sample_rate
        self.channels = channels
        self.q = queue.Queue()

    @staticmethod
    def list_audio_devices():
        """
        Lists available audio input and output devices.
        Returns a dictionary with 'input' and 'output' keys.
        """
        devices = sd.query_devices()
        input_devices = [d['name'] for d in devices if d['max_input_channels'] > 0]
        output_devices = [d['name'] for d in devices if d['max_output_channels'] > 0]
        logging.info(f"Found input devices: {input_devices}")
        logging.info(f"Found output devices: {output_devices}")
        return {"input": input_devices, "output": output_devices}

    def _audio_callback(self, indata, frames, time, status):
        """This is called (from a separate thread) for each audio block."""
        if status:
            logging.warning(f"Audio stream status: {status}")
        self.q.put(indata.copy())

    def record_audio_stream(self, device=None):
        """
        Starts recording audio from the specified device in a non-blocking way.

        Args:
            device (int or str, optional): The input device index or name. Defaults to system default.

        Returns:
            A sounddevice.InputStream object.
        """
        try:
            stream = sd.InputStream(
                samplerate=self.sample_rate,
                device=device,
                channels=self.channels,
                dtype='int16', # VAD expects 16-bit PCM audio
                callback=self._audio_callback
            )
            logging.info(f"Starting audio stream from device: {device or 'default'}")
            stream.start()
            return stream
        except Exception as e:
            logging.error(f"Failed to start audio stream: {e}")
            return None

    def get_audio_chunk(self):
        """
        Gets an audio chunk from the recording queue.
        This will block until a chunk is available.
        """
        return self.q.get()

if __name__ == '__main__':
    # Example usage: List devices and record a few seconds of audio
    print("Available audio devices:")
    AudioProcessor.list_audio_devices()

    # --- This part is for demonstration and won't be part of the final app ---
    # import time
    # processor = AudioProcessor()
    # stream = processor.record_audio_stream()
    # if stream:
    #     print("\nRecording for 5 seconds... Say something!")
    #     time.sleep(5)
    #     stream.stop()
    #     stream.close()
    #     print("Recording stopped.")
    #     # You can process the queue `processor.q` here.
    #     while not processor.q.empty():
    #         chunk = processor.q.get()
    #         # print(f"Got a chunk of size: {len(chunk)}")
