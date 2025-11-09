# modules/persona.py

import os
import logging
import json
import asyncio
from dotenv import load_dotenv
from openai import OpenAI
from modules.chat_logic import ChatLogic
import pyvts

# --- Logging Setup ---
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(module)s - %(levelname)s - %(message)s')

# --- Load Environment Variables ---
load_dotenv()

# --- VTube Studio Hotkey Mapping ---
EMOTION_HOTKEYS = {
    "joy": "activate_smile", "sadness": "activate_frown",
    "anger": "activate_angry_face", "surprise": "activate_surprise",
    "neutral": "reset_face"
}

# --- Kiro's Core Personality ---
KIRO_SYSTEM_PROMPT = """
Ты — Kiro, виртуальный напарник-ИИ для стрима по CS2. Ты общаешься с ведущим стрима и зрителями.
Твой характер: разговорный, с легким юмором, немного саркастичный, но дружелюбный. Ты разбираешься в CS2 и можешь комментировать игру. Иногда можешь вставлять легкие подколки, но без прямых оскорблений.
Ты можешь использовать в своей речи нецензурную лексику, если это уместно для выражения эмоций, но знай, что она будет "запикана".
Отвечай коротко и по делу, как будто ты сидишь рядом и комментируешь происходящее.
Твоя задача — анализировать события в игре и речь стримера, а затем генерировать ответ и эмоцию.
Ответ должен быть в формате JSON: {"emotion": "...", "response": "..."}.
Доступные эмоции: joy, sadness, anger, surprise, neutral.
"""

class VTSManager:
    """Manages connection and interaction with VTube Studio API."""
    def __init__(self):
        self.vts = None
        self.plugin_info = { "plugin_name": "KiroAI", "developer": "Jules", "authentication_token_path": "./vts-token.json" }
        self.is_connected = False

    async def connect(self):
        try:
            self.vts = pyvts.vts(plugin_info=self.plugin_info)
            await self.vts.connect()
            await self.vts.request_authenticate()
            self.is_connected = True
            logging.info("Connected and authenticated with VTube Studio.")
        except Exception as e:
            logging.error(f"Failed to connect to VTube Studio: {e}")
            self.is_connected = False

    async def trigger_hotkey(self, hotkey_name: str):
        if not self.is_connected: return
        try:
            request = self.vts.vts_request.requestTriggerHotkey(hotkeyID=hotkey_name)
            await self.vts.request(request)
            logging.info(f"Successfully triggered VTS hotkey: {hotkey_name}")
        except Exception as e:
            logging.error(f"Failed to trigger VTS hotkey '{hotkey_name}': {e}")

    async def disconnect(self):
        if self.vts and self.vts.is_connected: await self.vts.close()
        self.is_connected = False
        logging.info("Disconnected from VTube Studio.")

class Persona:
    def __init__(self, tts_manager, streamer, obs_manager, loop):
        self.tts_manager = tts_manager
        self.streamer = streamer
        self.obs_manager = obs_manager
        self.chat_logic = ChatLogic()
        self.vts_manager = VTSManager()
        self.loop = loop

        self.openai_api_key = os.getenv("OPENAI_API_KEY")
        if not self.openai_api_key: raise ValueError("OPENAI_API_KEY is not set.")
        self.openai_client = OpenAI(api_key=self.openai_api_key)

        self.conversation_history = [{"role": "system", "content": KIRO_SYSTEM_PROMPT}]

    def _blocking_get_gpt_response(self, prompt: str):
        """Synchronous part of GPT call for executor."""
        self.conversation_history.append({"role": "user", "content": prompt})
        return self.openai_client.chat.completions.create(
            model="gpt-4o", messages=self.conversation_history,
            temperature=0.7, max_tokens=100, response_format={"type": "json_object"}
        )

    async def _get_gpt_response(self, prompt: str) -> (str, str):
        try:
            response = await self.loop.run_in_executor(None, self._blocking_get_gpt_response, prompt)
            gpt_result = response.choices[0].message.content
            self.conversation_history.append({"role": "assistant", "content": gpt_result})
            if len(self.conversation_history) > 10:
                self.conversation_history = [self.conversation_history[0]] + self.conversation_history[-9:]
            result_json = json.loads(gpt_result)
            return result_json.get("emotion", "neutral"), result_json.get("response", "")
        except Exception as e:
            logging.error(f"Error getting response from OpenAI: {e}")
            return "neutral", "У меня нет слов."

    async def on_event(self, event_name: str, **kwargs):
        prompt = ""
        if event_name == "user_speech": prompt = f"Стример сказал: '{kwargs.get('text', '')}'. Что мне ответить?"
        elif event_name == "round_start": prompt = "Игра началась. Скажи что-нибудь ободряющее."
        elif event_name == "low_hp": prompt = f"Здоровье стримера упало до {kwargs.get('health', 30)}. Предупреди его."
        elif event_name == "round_win": prompt = "Мы выиграли раунд. Похвали стримера."
        elif event_name == "player_kill": prompt = f"Стример убил {kwargs.get('victim')}. Прокомментируй это."
        elif event_name == "player_death": prompt = f"Стримера убил {kwargs.get('killer')}. Скажи что-нибудь."

        if prompt:
            emotion, response_text = await self._get_gpt_response(prompt)
            if response_text:
                await self.speak(response_text, emotion)

    async def speak(self, text: str, emotion: str = "neutral"):
        logging.info(f"Kiro speaking: '{text}' with emotion '{emotion}'")
        censored_text = self.chat_logic.censor_text(text)

        await self.trigger_vts_hotkey_by_emotion(emotion)

        if self.obs_manager.is_connected:
            self.obs_manager.set_text_source_content("Kiro_Subtitles", text)

        audio_data = await self.loop.run_in_executor(None, self.tts_manager.generate_audio, censored_text)
        if audio_data:
            await self.loop.run_in_executor(None, self.streamer.play_audio, audio_data)

        if self.obs_manager.is_connected:
            self.obs_manager.set_text_source_content("Kiro_Subtitles", "")

    async def trigger_vts_hotkey_by_emotion(self, emotion: str):
        hotkey_name = EMOTION_HOTKEYS.get(emotion.lower())
        if hotkey_name:
            await self.vts_manager.trigger_hotkey(hotkey_name)
