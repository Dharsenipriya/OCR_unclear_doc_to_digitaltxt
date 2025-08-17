# filepath: c:\Users\dhars\Downloads\Handwritten-Digital-Converter-main\Handwritten-Digital-Converter-main\models\tts_model.py
from gtts import gTTS

def text_to_speech(text: str, language: str = 'en', output_path: str = 'static/tts_output.mp3') -> str:
    tts = gTTS(text=text, lang=language)
    tts.save(output_path)
    return output_path