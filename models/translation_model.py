"""
Enhanced Translation Model with Multiple Translation Services
Handles text translation with improved accuracy for OCR-extracted text
"""

import logging
import time
import re
import requests
from typing import Dict, List, Optional, Union
from dataclasses import dataclass
from enum import Enum
from gtts import gTTS
import os

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class TranslationService(Enum):
    GOOGLE = "google"
    DEEP_L = "deepl"
    MICROSOFT = "microsoft"
    LIBRE = "libre"

@dataclass
class TranslationResult:
    translated_text: str
    source_language: str
    target_language: str
    confidence: float
    service_used: str
    processing_time: float
    word_count: int
    character_count: int

class EnhancedTranslationModel:
    def __init__(self, deepl_api_key: str = None, azure_api_key: str = None):
        """
        Initialize enhanced translation model with multiple service support
        
        Args:
            deepl_api_key: DeepL API key for premium translation
            azure_api_key: Microsoft Azure Translator API key
        """
        self.deepl_api_key = deepl_api_key
        self.azure_api_key = azure_api_key
        self.google_translator = None
        self.available_services = []
        
        # Initialize Google Translate
        try:
            from googletrans import Translator, LANGUAGES
            self.google_translator = Translator()
            self.supported_languages = LANGUAGES
            self.available_services.append(TranslationService.GOOGLE)
            logger.info("Google Translate initialized successfully")
        except ImportError:
            logger.warning("Google Translate not available")
            self.supported_languages = self._get_fallback_languages()
        
        # Initialize DeepL if API key provided
        if deepl_api_key:
            try:
                import deepl
                self.deepl_translator = deepl.Translator(deepl_api_key)
                self.available_services.append(TranslationService.DEEP_L)
                logger.info("DeepL initialized successfully")
            except ImportError:
                logger.warning("DeepL library not available")
        
        # Initialize Azure Translator if API key provided
        if azure_api_key:
            self.azure_endpoint = "https://api.cognitive.microsofttranslator.com"
            self.azure_headers = {
                'Ocp-Apim-Subscription-Key': azure_api_key,
                'Content-type': 'application/json'
            }
            self.available_services.append(TranslationService.MICROSOFT)
            logger.info("Microsoft Azure Translator initialized successfully")
        
        logger.info(f"Available translation services: {[s.value for s in self.available_services]}")
    
    def _get_fallback_languages(self) -> Dict[str, str]:
        """Fallback language dictionary when Google Translate is not available"""
        return {
            'af': 'Afrikaans', 'sq': 'Albanian', 'am': 'Amharic', 'ar': 'Arabic',
            'hy': 'Armenian', 'az': 'Azerbaijani', 'eu': 'Basque', 'be': 'Belarusian',
            'bn': 'Bengali', 'bs': 'Bosnian', 'bg': 'Bulgarian', 'ca': 'Catalan',
            'ceb': 'Cebuano', 'ny': 'Chichewa', 'zh': 'Chinese', 'co': 'Corsican',
            'hr': 'Croatian', 'cs': 'Czech', 'da': 'Danish', 'nl': 'Dutch',
            'en': 'English', 'eo': 'Esperanto', 'et': 'Estonian', 'tl': 'Filipino',
            'fi': 'Finnish', 'fr': 'French', 'fy': 'Frisian', 'gl': 'Galician',
            'ka': 'Georgian', 'de': 'German', 'el': 'Greek', 'gu': 'Gujarati',
            'ht': 'Haitian Creole', 'ha': 'Hausa', 'haw': 'Hawaiian', 'he': 'Hebrew',
            'hi': 'Hindi', 'hmn': 'Hmong', 'hu': 'Hungarian', 'is': 'Icelandic',
            'ig': 'Igbo', 'id': 'Indonesian', 'ga': 'Irish', 'it': 'Italian',
            'ja': 'Japanese', 'jw': 'Javanese', 'kn': 'Kannada', 'kk': 'Kazakh',
            'km': 'Khmer', 'ko': 'Korean', 'ku': 'Kurdish', 'ky': 'Kyrgyz',
            'lo': 'Lao', 'la': 'Latin', 'lv': 'Latvian', 'lt': 'Lithuanian',
            'lb': 'Luxembourgish', 'mk': 'Macedonian', 'mg': 'Malagasy',
            'ms': 'Malay', 'ml': 'Malayalam', 'mt': 'Maltese', 'mi': 'Maori',
            'mr': 'Marathi', 'mn': 'Mongolian', 'my': 'Myanmar', 'ne': 'Nepali',
            'no': 'Norwegian', 'or': 'Odia', 'ps': 'Pashto', 'fa': 'Persian',
            'pl': 'Polish', 'pt': 'Portuguese', 'pa': 'Punjabi', 'ro': 'Romanian',
            'ru': 'Russian', 'sm': 'Samoan', 'gd': 'Scots Gaelic', 'sr': 'Serbian',
            'st': 'Sesotho', 'sn': 'Shona', 'sd': 'Sindhi', 'si': 'Sinhala',
            'sk': 'Slovak', 'sl': 'Slovenian', 'so': 'Somali', 'es': 'Spanish',
            'su': 'Sundanese', 'sw': 'Swahili', 'sv': 'Swedish', 'tg': 'Tajik',
            'ta': 'Tamil', 'te': 'Telugu', 'th': 'Thai', 'tr': 'Turkish',
            'uk': 'Ukrainian', 'ur': 'Urdu', 'ug': 'Uyghur', 'uz': 'Uzbek',
            'vi': 'Vietnamese', 'cy': 'Welsh', 'xh': 'Xhosa', 'yi': 'Yiddish',
            'yo': 'Yoruba', 'zu': 'Zulu'
        }
    
    def preprocess_ocr_text(self, text: str) -> str:
        """
        Preprocess OCR-extracted text for better translation accuracy
        
        Args:
            text: Raw OCR text
            
        Returns:
            str: Cleaned and preprocessed text
        """
        if not text:
            return ""
        
        # Remove excessive whitespace
        text = re.sub(r'\s+', ' ', text)
        
        # Fix common OCR errors
        ocr_corrections = {
            r'\b0\b': 'O',  # Zero to O
            r'\b1\b': 'I',  # One to I in certain contexts
            r'rn': 'm',     # Common OCR mistake
            r'vv': 'w',     # Double v to w
            r'cl': 'd',     # cl to d in certain contexts
            r'([a-z])1([a-z])': r'\1l\2',  # 1 between letters to l
        }
        
        for pattern, replacement in ocr_corrections.items():
            text = re.sub(pattern, replacement, text, flags=re.IGNORECASE)
        
        # Remove page markers and artifacts
        text = re.sub(r'--- PAGE \d+ ---', '', text)
        text = re.sub(r'--- PAGE BREAK ---', '\n', text)
        
        # Clean up punctuation spacing
        text = re.sub(r'\s+([,.!?;:])', r'\1', text)
        text = re.sub(r'([,.!?;:])\s*', r'\1 ', text)
        
        return text.strip()
    
    def detect_language(self, text: str, service: TranslationService = TranslationService.GOOGLE) -> Optional[str]:
        """
        Detect language with enhanced accuracy
        
        Args:
            text: Text to detect language for
            service: Translation service to use
            
        Returns:
            str: Detected language code
        """
        try:
            if not text or not text.strip():
                return None
            
            # Preprocess text for better detection
            clean_text = self.preprocess_ocr_text(text)
            
            if service == TranslationService.GOOGLE and self.google_translator:
                detection = self.google_translator.detect(clean_text)
                return detection.lang
            
            elif service == TranslationService.DEEP_L and hasattr(self, 'deepl_translator'):
                # DeepL doesn't have direct language detection, fallback to Google
                if self.google_translator:
                    detection = self.google_translator.detect(clean_text)
                    return detection.lang
            
            elif service == TranslationService.MICROSOFT and self.azure_api_key:
                url = f"{self.azure_endpoint}/detect?api-version=3.0"
                headers = self.azure_headers.copy()
                body = [{'text': clean_text[:1000]}]  # Limit text length
                
                response = requests.post(url, headers=headers, json=body)
                if response.status_code == 200:
                    result = response.json()
                    if result and len(result) > 0:
                        return result[0]['language']
            
            return None
            
        except Exception as e:
            logger.error(f"Error detecting language: {e}")
            return None
    
    def translate_text(self, 
                      text: str, 
                      target_language: str, 
                      source_language: str = 'auto',
                      service: TranslationService = TranslationService.GOOGLE,
                      preserve_formatting: bool = True,
                      chunk_size: int = 5000) -> TranslationResult:
        """
        Translate text with enhanced accuracy and formatting preservation
        
        Args:
            text: Text to translate
            target_language: Target language code
            source_language: Source language code
            service: Translation service to use
            preserve_formatting: Whether to preserve original formatting
            chunk_size: Maximum characters per translation chunk
            
        Returns:
            TranslationResult: Detailed translation result
        """
        start_time = time.time()
        
        try:
            if not text or not text.strip():
                return TranslationResult("", "unknown", target_language, 0.0, service.value, 0.0, 0, 0)
            
            # Preprocess text
            original_text = text
            processed_text = self.preprocess_ocr_text(text) if preserve_formatting else text
            
            # Handle long texts by chunking
            if len(processed_text) > chunk_size:
                return self._translate_long_text(processed_text, target_language, source_language, service, chunk_size)
            
            # Translate based on service
            if service == TranslationService.GOOGLE and self.google_translator:
                return self._translate_with_google(processed_text, target_language, source_language, start_time)
            
            elif service == TranslationService.DEEP_L and hasattr(self, 'deepl_translator'):
                return self._translate_with_deepl(processed_text, target_language, source_language, start_time)
            
            elif service == TranslationService.MICROSOFT and self.azure_api_key:
                return self._translate_with_azure(processed_text, target_language, source_language, start_time)
            
            else:
                # Fallback to available service
                for available_service in self.available_services:
                    if available_service != service:
                        return self.translate_text(text, target_language, source_language, available_service, preserve_formatting, chunk_size)
                
                raise Exception("No translation service available")
                
        except Exception as e:
            processing_time = time.time() - start_time
            logger.error(f"Translation failed: {e}")
            return TranslationResult(
                f"Translation error: {str(e)}", 
                "unknown", 
                target_language, 
                0.0, 
                service.value, 
                processing_time,
                len(text.split()), 
                len(text)
            )
    
    def _translate_with_google(self, text: str, target_lang: str, source_lang: str, start_time: float) -> TranslationResult:
        """Translate using Google Translate"""
        result = self.google_translator.translate(text, src=source_lang, dest=target_lang)
        processing_time = time.time() - start_time
        
        return TranslationResult(
            result.text,
            result.src,
            target_lang,
            1.0,  # Google doesn't provide confidence scores
            TranslationService.GOOGLE.value,
            processing_time,
            len(text.split()),
            len(text)
        )
    
    def _translate_with_deepl(self, text: str, target_lang: str, source_lang: str, start_time: float) -> TranslationResult:
        """Translate using DeepL"""
        # Map language codes for DeepL
        deepl_target = self._map_to_deepl_lang(target_lang)
        deepl_source = None if source_lang == 'auto' else self._map_to_deepl_lang(source_lang)
        
        result = self.deepl_translator.translate_text(
            text, 
            target_lang=deepl_target, 
            source_lang=deepl_source,
            preserve_formatting=True
        )
        
        processing_time = time.time() - start_time
        
        return TranslationResult(
            result.text,
            result.detected_source_lang.lower() if hasattr(result, 'detected_source_lang') else source_lang,
            target_lang,
            0.95,  # DeepL generally has high accuracy
            TranslationService.DEEP_L.value,
            processing_time,
            len(text.split()),
            len(text)
        )
    
    def _translate_with_azure(self, text: str, target_lang: str, source_lang: str, start_time: float) -> TranslationResult:
        """Translate using Microsoft Azure Translator"""
        url = f"{self.azure_endpoint}/translate?api-version=3.0&to={target_lang}"
        if source_lang != 'auto':
            url += f"&from={source_lang}"
        
        body = [{'text': text}]
        response = requests.post(url, headers=self.azure_headers, json=body)
        
        if response.status_code == 200:
            result = response.json()
            translated_text = result[0]['translations'][0]['text']
            detected_lang = result[0].get('detectedLanguage', {}).get('language', source_lang)
            confidence = result[0].get('detectedLanguage', {}).get('score', 1.0)
            
            processing_time = time.time() - start_time
            
            return TranslationResult(
                translated_text,
                detected_lang,
                target_lang,
                confidence,
                TranslationService.MICROSOFT.value,
                processing_time,
                len(text.split()),
                len(text)
            )
        else:
            raise Exception(f"Azure translation failed: {response.status_code}")
    
    def _translate_long_text(self, text: str, target_lang: str, source_lang: str, service: TranslationService, chunk_size: int) -> TranslationResult:
        """Handle translation of long texts by chunking"""
        chunks = self._split_text_intelligently(text, chunk_size)
        translated_chunks = []
        total_confidence = 0
        detected_lang = source_lang
        
        start_time = time.time()
        
        for i, chunk in enumerate(chunks):
            chunk_result = self.translate_text(
                chunk, target_lang, source_language, service, preserve_formatting=False, chunk_size=chunk_size*2
            )
            
            translated_chunks.append(chunk_result.translated_text)
            total_confidence += chunk_result.confidence
            
            if i == 0:  # Use first chunk's detected language
                detected_lang = chunk_result.source_language
            
            # Small delay to avoid rate limiting
            if i < len(chunks) - 1:
                time.sleep(0.1)
        
        processing_time = time.time() - start_time
        combined_text = ' '.join(translated_chunks)
        avg_confidence = total_confidence / len(chunks) if chunks else 0
        
        return TranslationResult(
            combined_text,
            detected_lang,
            target_lang,
            avg_confidence,
            service.value,
            processing_time,
            len(text.split()),
            len(text)
        )
    
    def _split_text_intelligently(self, text: str, max_size: int) -> List[str]:
        """Split text into chunks at sentence boundaries"""
        if len(text) <= max_size:
            return [text]
        
        # Split by sentences first
        sentences = re.split(r'([.!?]+)', text)
        chunks = []
        current_chunk = ""
        
        for i in range(0, len(sentences), 2):  # Process sentence + punctuation pairs
            sentence = sentences[i]
            punct = sentences[i + 1] if i + 1 < len(sentences) else ""
            full_sentence = sentence + punct
            
            if len(current_chunk + full_sentence) <= max_size:
                current_chunk += full_sentence
            else:
                if current_chunk:
                    chunks.append(current_chunk.strip())
                current_chunk = full_sentence
        
        if current_chunk:
            chunks.append(current_chunk.strip())
        
        return chunks
    
    def _map_to_deepl_lang(self, lang_code: str) -> str:
        """Map language codes to DeepL format"""
        mapping = {
            'zh': 'ZH',
            'en': 'EN-US',
            'pt': 'PT-PT',
            'es': 'ES',
            'fr': 'FR',
            'de': 'DE',
            'it': 'IT',
            'ja': 'JA',
            'ru': 'RU',
            'pl': 'PL',
            'nl': 'NL'
        }
        return mapping.get(lang_code, lang_code.upper())
    
    def get_best_translation(self, text: str, target_language: str, source_language: str = 'auto') -> TranslationResult:
        """
        Get the best translation by trying multiple services and comparing results
        
        Args:
            text: Text to translate
            target_language: Target language code
            source_language: Source language code
            
        Returns:
            TranslationResult: Best translation result
        """
        results = []
        
        for service in self.available_services:
            try:
                result = self.translate_text(text, target_language, source_language, service)
                if not result.translated_text.startswith("Translation error"):
                    results.append(result)
            except Exception as e:
                logger.warning(f"Service {service.value} failed: {e}")
                continue
        
        if not results:
            return TranslationResult("No translation available", "unknown", target_language, 0.0, "none", 0.0, 0, 0)
        
        # Return result with highest confidence, or DeepL if available
        best_result = max(results, key=lambda x: (x.service_used == 'deepl', x.confidence))
        return best_result
    
    def batch_translate_ocr_pages(self, pages: List[str], target_language: str, source_language: str = 'auto') -> List[TranslationResult]:
        """
        Translate multiple OCR pages with optimizations
        
        Args:
            pages: List of page texts from OCR
            target_language: Target language code
            source_language: Source language code
            
        Returns:
            List[TranslationResult]: List of translation results
        """
        results = []
        
        for i, page_text in enumerate(pages):
            logger.info(f"Translating page {i+1}/{len(pages)}")
            
            if i > 0:
                time.sleep(0.2)  # Rate limiting
            
            result = self.get_best_translation(page_text, target_language, source_language)
            results.append(result)
        
        return results
    
    def get_supported_languages(self) -> Dict[str, str]:
        """Get supported languages"""
        return self.supported_languages
    
    def get_translation_summary(self, results: List[TranslationResult]) -> Dict:
        """Generate summary of translation results"""
        if not results:
            return {}
        
        total_chars = sum(r.character_count for r in results)
        total_words = sum(r.word_count for r in results)
        avg_confidence = sum(r.confidence for r in results) / len(results)
        total_time = sum(r.processing_time for r in results)
        
        services_used = list(set(r.service_used for r in results))
        
        return {
            'total_pages': len(results),
            'total_characters': total_chars,
            'total_words': total_words,
            'average_confidence': avg_confidence,
            'total_processing_time': total_time,
            'services_used': services_used,
            'successful_translations': len([r for r in results if not r.translated_text.startswith("Translation error")])
        }

# Factory function for easy initialization
def create_translation_model(deepl_api_key: str = None, azure_api_key: str = None) -> EnhancedTranslationModel:
    """
    Factory function to create translation model with API keys
    
    Args:
        deepl_api_key: DeepL API key for premium translation
        azure_api_key: Microsoft Azure Translator API key
        
    Returns:
        EnhancedTranslationModel: Configured translation model
    """
    return EnhancedTranslationModel(deepl_api_key, azure_api_key)

def text_to_speech(text: str, language: str = 'en', output_path: str = 'output.mp3') -> str:
    """
    Convert text to speech and save as MP3 file.

    Args:
        text (str): The text to convert.
        language (str): Language code (e.g., 'en', 'es').
        output_path (str): Path to save the MP3 file.

    Returns:
        str: Path to the saved MP3 file.
    """
    tts = gTTS(text=text, lang=language)
    tts.save(output_path)
    return output_path

# Example usage
if __name__ == "__main__":
    # Initialize with API keys (optional)
    translator = create_translation_model(
        deepl_api_key="your-deepl-api-key",  # Optional
        azure_api_key="your-azure-api-key"   # Optional
    )
    
    # Example OCR text
    ocr_text = "This is some handwritten text that was extracted using OCR."
    
    # Translate to Spanish
    result = translator.get_best_translation(ocr_text, "es")
    
    print(f"Original: {ocr_text}")
    print(f"Translation: {result.translated_text}")
    print(f"Confidence: {result.confidence}")
    print(f"Service: {result.service_used}")
    
    # Text-to-speech example
    mp3_file = text_to_speech(result.translated_text, language='es', output_path='translation.mp3')
    print(f"Audio saved to {mp3_file}")