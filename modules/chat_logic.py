# modules/chat_logic.py

import logging
import re

# --- Logging Setup ---
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(module)s - %(levelname)s - %(message)s')

class ChatLogic:
    """
    Handles dialogue-related logic, such as profanity filtering and response generation rules.
    """
    def __init__(self):
        # A basic list of Russian profanities.
        # In a real application, this would be much more extensive.
        self.profanity_list = [
            r'\bхуй\w*\b', r'\bпизд\w*\b', r'\bеба\w*\b',
            r'\bблять\b', r'\bбля\b', r'\bсука\b'
        ]
        # A compiled regex for efficiency
        self.profanity_regex = re.compile(
            '|'.join(self.profanity_list),
            re.IGNORECASE
        )
        self.censor_sound = "пи"

    def censor_text(self, text: str) -> str:
        """
        Replaces profanities in a string with a "bleep" sound word.

        Args:
            text (str): The input text from the language model.

        Returns:
            str: The censored text, ready for TTS.
        """
        censored_text = self.profanity_regex.sub(self.censor_sound, text)

        if censored_text != text:
            logging.info(f"Censored text. Original: '{text}', Censored: '{censored_text}'")

        return censored_text

if __name__ == '__main__':
    # --- Example Usage ---
    chat_logic = ChatLogic()

    test_phrases = [
        "Это просто охуенно!",
        "Ну блять, опять!",
        "Какая-то хуйня происходит.",
        "Сука, он меня убил.",
        "Я пошел нахер.",
        "This is a clean sentence."
    ]

    print("--- Testing Profanity Censor ---")
    for phrase in test_phrases:
        censored = chat_logic.censor_text(phrase)
        print(f"Original:  '{phrase}'")
        print(f"Censored:  '{censored}'\n")

    # Example of a more complex sentence
    complex_phrase = "Ебать, этот хуй убил меня, бля!"
    censored_complex = chat_logic.censor_text(complex_phrase)
    print(f"Original:  '{complex_phrase}'")
    print(f"Censored:  '{censored_complex}'")
