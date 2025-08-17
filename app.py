from flask import Flask, request, jsonify, send_file
from flask_cors import CORS
import os
import time
import logging
from datetime import datetime
from werkzeug.utils import secure_filename
import tempfile
import shutil
from pathlib import Path
import json

# Import your existing models
from models.ocr_model import HandwrittenOCR
from models.translation_model import create_translation_model
from models.export_model import ExportModel
from utils import ExportModel as UtilsExportModel  # Fixed export model
from models.tts_model import text_to_speech
from models.ner_model import extract_entities

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Flask app configuration
app = Flask(__name__)
app.config['MAX_CONTENT_LENGTH'] = 50 * 1024 * 1024  # 50MB max file size
CORS(app)

# Initialize models
ocr_model = HandwrittenOCR("K86368317888957")  # Your OCR.space API key
translation_model = create_translation_model()
export_model = UtilsExportModel()

# Configuration
UPLOAD_FOLDER = 'uploads'
ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif', 'bmp', 'tiff', 'pdf'}
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER

# Create upload directory if it doesn't exist
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

def allowed_file(filename):
    """Check if file extension is allowed"""
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

def cleanup_files(file_paths):
    """Clean up temporary files"""
    for file_path in file_paths:
        try:
            if os.path.exists(file_path):
                os.remove(file_path)
        except Exception as e:
            logger.warning(f"Could not remove file {file_path}: {e}")

@app.route('/')
def index():
    """Serve the main HTML page"""
    return send_file('templates/index.html')

@app.route('/static/<path:filename>')
def static_files(filename):
    """Serve static files"""
    return send_file(f'static/{filename}')

@app.route('/api/extract-text', methods=['POST'])
def extract_text():
    """Extract text from uploaded files using OCR"""
    try:
        start_time = time.time()
        
        # Check if files were uploaded
        if 'files' not in request.files:
            return jsonify({'success': False, 'error': 'No files uploaded'})
        
        files = request.files.getlist('files')
        if not files or all(file.filename == '' for file in files):
            return jsonify({'success': False, 'error': 'No files selected'})
        
        # Save uploaded files temporarily
        temp_files = []
        extracted_texts = []
        file_names = []
        
        for file in files:
            if file and allowed_file(file.filename):
                filename = secure_filename(file.filename)
                timestamp = str(int(time.time()))
                unique_filename = f"{timestamp}_{filename}"
                file_path = os.path.join(app.config['UPLOAD_FOLDER'], unique_filename)
                
                file.save(file_path)
                temp_files.append(file_path)
                file_names.append(filename)
                
                # Extract text using OCR
                logger.info(f"Processing file: {filename}")
                
                if filename.lower().endswith('.pdf'):
                    # Handle PDF files
                    ocr_result = ocr_model.extract_text_with_pages(file_path)
                else:
                    # Handle image files
                    ocr_result = ocr_model.extract_text_from_file(file_path)
                
                if 'error' in ocr_result:
                    logger.error(f"OCR failed for {filename}: {ocr_result['error']}")
                    extracted_texts.append(f"Error processing {filename}: {ocr_result['error']}")
                else:
                    # Extract text content
                    if 'pages' in ocr_result:
                        # Multi-page result
                        page_texts = [page['text'] for page in ocr_result['pages'] if page.get('has_content', True)]
                        extracted_texts.extend(page_texts)
                    else:
                        # Single page result
                        text_content = ocr_result.get('text', '').strip()
                        extracted_texts.append(text_content if text_content else f"No text found in {filename}")
            else:
                return jsonify({'success': False, 'error': f'Invalid file type: {file.filename}'})
        
        processing_time = time.time() - start_time
        
        # Clean up temporary files
        cleanup_files(temp_files)
        
        return jsonify({
            'success': True,
            'extracted_texts': extracted_texts,
            'file_names': file_names,
            'total_files': len(files),
            'processing_time': processing_time
        })
        
    except Exception as e:
        logger.error(f"Text extraction error: {e}")
        if 'temp_files' in locals():
            cleanup_files(temp_files)
        return jsonify({'success': False, 'error': str(e)})

@app.route('/api/translate-text', methods=['POST'])
def translate_text():
    """Translate extracted text"""
    try:
        data = request.get_json()
        
        if not data or 'texts' not in data:
            return jsonify({'success': False, 'error': 'No text provided for translation'})
        
        texts = data.get('texts', [])
        source_lang = data.get('source_language', 'auto')
        target_lang = data.get('target_language', 'en')
        
        if not texts:
            return jsonify({'success': False, 'error': 'No text to translate'})
        
        if target_lang == source_lang and source_lang != 'auto':
            return jsonify({'success': False, 'error': 'Source and target languages cannot be the same'})
        
        logger.info(f"Translating {len(texts)} texts from {source_lang} to {target_lang}")
        
        # Translate each text
        translations = []
        for i, text in enumerate(texts):
            if not text or not text.strip():
                translations.append({
                    'translated_text': '',
                    'source_language': source_lang,
                    'target_language': target_lang,
                    'confidence': 0.0,
                    'service_used': 'none',
                    'processing_time': 0.0,
                    'word_count': 0,
                    'character_count': 0
                })
                continue
            
            # Use the enhanced translation model
            result = translation_model.get_best_translation(
                text=text,
                target_language=target_lang,
                source_language=source_lang
            )
            
            translations.append({
                'translated_text': result.translated_text,
                'source_language': result.source_language,
                'target_language': result.target_language,
                'confidence': result.confidence,
                'service_used': result.service_used,
                'processing_time': result.processing_time,
                'word_count': result.word_count,
                'character_count': result.character_count
            })
            
            # Add small delay to avoid rate limiting
            if i < len(texts) - 1:
                time.sleep(0.1)
        
        return jsonify({
            'success': True,
            'translations': translations,
            'total_texts': len(texts)
        })
        
    except Exception as e:
        logger.error(f"Translation error: {e}")
        return jsonify({'success': False, 'error': str(e)})
# Fixed app.py export route - Replace the /api/export-file route in your app.py

@app.route('/api/export-file', methods=['POST'])
def export_file():
    """Export translated text to various formats"""
    try:
        data = request.get_json()
        
        if not data:
            return jsonify({'success': False, 'error': 'No data provided'})
        
        export_format = data.get('format', 'pdf')
        original_texts = data.get('original_texts', [])
        translated_texts = data.get('translated_texts', [])
        
        # Debug logging
        logger.info(f"Export format: {export_format}")
        logger.info(f"Raw translated_texts type: {type(translated_texts)}")
        logger.info(f"Raw translated_texts preview: {str(translated_texts)[:200]}")
        
        # FIXED: Properly extract translated text from response data
        cleaned_translated_texts = []
        for i, text_data in enumerate(translated_texts):
            try:
                translated_content = ""
                
                if isinstance(text_data, dict):
                    # Extract from translation response object
                    translated_content = text_data.get('translated_text', '')
                    if not translated_content:
                        translated_content = text_data.get('text', '')
                    
                        # Check if it's nested
                        if 'translation' in text_data:
                            translated_content = text_data['translation'].get('translated_text', '')
                elif isinstance(text_data, str):
                    translated_content = text_data
                elif isinstance(text_data, bytes):
                    translated_content = text_data.decode('utf-8', errors='replace')
                else:
                    translated_content = str(text_data) if text_data else ""
                
                # Clean the text
                if translated_content:
                    # Remove any control characters and normalize
                    cleaned_content = ''.join(
                        char if char.isprintable() or char in ['\n', '\t', '\r'] else ' ' 
                        for char in str(translated_content)
                    ).strip()
                    cleaned_translated_texts.append(cleaned_content)
                else:
                    cleaned_translated_texts.append(f"[No translation available for item {i+1}]")
                    
            except Exception as e:
                logger.error(f"Error processing translated text at index {i}: {e}")
                cleaned_translated_texts.append(f"[Error processing translation {i+1}: {str(e)}]")
        
        translated_texts = cleaned_translated_texts
        
        # Debug: Log cleaned results
        logger.info(f"Number of cleaned translated texts: {len(translated_texts)}")
        if translated_texts:
            logger.info(f"First cleaned translation preview: {translated_texts[0][:100]}")
        
        include_metadata = data.get('include_metadata', True)
        source_language = data.get('source_language', 'unknown')
        target_language = data.get('target_language', 'unknown')
        translation_summary = data.get('translation_summary', {})
        
        if not translated_texts or all(not text.strip() for text in translated_texts):
            return jsonify({'success': False, 'error': 'No valid translated text available'})
        
        # Prepare content based on format
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        title = f"Translation Results - {timestamp}"
        
        # Prepare metadata
        metadata = None
        if include_metadata:
            metadata = {
                'Generated': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
                'Source Language': get_language_name(source_language),
                'Target Language': get_language_name(target_language),
                'Total Pages': len(translated_texts),
                'Processing Time': f"{translation_summary.get('processing_time', 0):.2f}s"
            }
            
            if translation_summary.get('avg_confidence'):
                metadata['Average Confidence'] = f"{translation_summary['avg_confidence']*100:.1f}%"
        
        # Generate file based on format
        if export_format == 'txt':
            # Text format
            content = prepare_text_content(original_texts, translated_texts, include_metadata, metadata)
            
            # Create temporary file
            temp_file = tempfile.NamedTemporaryFile(mode='w', suffix='.txt', delete=False, encoding='utf-8')
            temp_file.write(content)
            temp_file.close()
            
            filename = f"translation_results_{timestamp}.txt"
            
            return send_file(
                temp_file.name,
                as_attachment=True,
                download_name=filename,
                mimetype='text/plain'
            )
            
        elif export_format == 'pdf':
            # PDF format with proper text handling
            logger.info(f"Creating PDF with {len(translated_texts)} translated texts")
            
            if original_texts and len(original_texts) == len(translated_texts):
                # Create pages data for PDF with original and translated pairs
                pages_data = []
                for i, (original, translated) in enumerate(zip(original_texts, translated_texts)):
                    original_str = str(original).strip() if original else ""
                    translated_str = str(translated).strip() if translated else ""
                    
                    if original_str and translated_str:
                        page_content = f"ORIGINAL:\n{original_str}\n\nTRANSLATED:\n{translated_str}"
                    elif translated_str:
                        page_content = f"TRANSLATED:\n{translated_str}"
                    else:
                        page_content = f"Page {i+1}: No content available"
                    
                    pages_data.append({
                        'page_number': i + 1,
                        'text': page_content,
                        'has_content': bool(page_content.strip())
                    })
                
                pdf_bytes = export_model.create_pdf_with_pages(pages_data, title, metadata)
            else:
                # Single content PDF with all translations
                if len(translated_texts) == 1:
                    # Single translation
                    combined_content = translated_texts[0]
                else:
                    # Multiple translations as pages
                    text_parts = []
                    for i, translated in enumerate(translated_texts):
                        if translated and translated.strip():
                            text_parts.append(f"Page {i+1}:\n{translated}")
                    
                    combined_content = '\n\n--- PAGE BREAK ---\n\n'.join(text_parts) if text_parts else "No translations available"
                
                pdf_bytes = export_model.create_pdf(combined_content, title, metadata)
            
            # Create temporary file
            temp_file = tempfile.NamedTemporaryFile(suffix='.pdf', delete=False)
            temp_file.write(pdf_bytes)
            temp_file.close()
            
            filename = f"translation_results_{timestamp}.pdf"
            
            return send_file(
                temp_file.name,
                as_attachment=True,
                download_name=filename,
                mimetype='application/pdf'
            )
            
        elif export_format == 'docx':
            # DOCX format
            if original_texts and len(original_texts) == len(translated_texts):
                # Create pages data for DOCX with original and translated pairs
                pages_data = []
                for i, (original, translated) in enumerate(zip(original_texts, translated_texts)):
                    original_str = str(original).strip() if original else ""
                    translated_str = str(translated).strip() if translated else ""
                    
                    if original_str and translated_str:
                        page_content = f"ORIGINAL:\n{original_str}\n\nTRANSLATED:\n{translated_str}"
                    elif translated_str:
                        page_content = f"TRANSLATED:\n{translated_str}"
                    else:
                        page_content = f"Page {i+1}: No content available"
                    
                    pages_data.append({
                        'page_number': i + 1,
                        'text': page_content,
                        'has_content': bool(page_content.strip())
                    })
                
                docx_bytes = export_model.create_docx_with_pages(pages_data, title, metadata)
            else:
                # Single content DOCX
                if len(translated_texts) == 1:
                    combined_content = translated_texts[0]
                else:
                    text_parts = []
                    for i, translated in enumerate(translated_texts):
                        if translated and translated.strip():
                            text_parts.append(f"Page {i+1}:\n{translated}")
                    
                    combined_content = '\n\n--- PAGE BREAK ---\n\n'.join(text_parts) if text_parts else "No translations available"
                
                docx_bytes = export_model.create_docx(combined_content, title, metadata)
            
            # Create temporary file
            temp_file = tempfile.NamedTemporaryFile(suffix='.docx', delete=False)
            temp_file.write(docx_bytes)
            temp_file.close()
            
            filename = f"translation_results_{timestamp}.docx"
            
            return send_file(
                temp_file.name,
                as_attachment=True,
                download_name=filename,
                mimetype='application/vnd.openxmlformats-officedocument.wordprocessingml.document'
            )
            
        elif export_format == 'excel':
            # Excel format - structured data
            excel_data = []
            for i, translated in enumerate(translated_texts):
                translated_str = str(translated).strip() if translated else ""
                
                row = {
                    'Page': i + 1,
                    'Translated_Text': translated_str,
                    'Character_Count': len(translated_str),
                    'Word_Count': len(translated_str.split()) if translated_str else 0
                }
                
                if original_texts and i < len(original_texts):
                    original_str = str(original_texts[i]).strip() if original_texts[i] else ""
                    row['Original_Text'] = original_str
                    row['Original_Character_Count'] = len(original_str)
                    row['Original_Word_Count'] = len(original_str.split()) if original_str else 0
                
                excel_data.append(row)
            
            excel_bytes = export_model.create_excel(
                content=excel_data,
                title=title,
                metadata=metadata,
                format_type="structured"
            )
            
            # Create temporary file
            temp_file = tempfile.NamedTemporaryFile(suffix='.xlsx', delete=False)
            temp_file.write(excel_bytes)
            temp_file.close()
            
            filename = f"translation_results_{timestamp}.xlsx"
            
            return send_file(
                temp_file.name,
                as_attachment=True,
                download_name=filename,
                mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
            )
        
        else:
            return jsonify({'success': False, 'error': f'Unsupported export format: {export_format}'})
            
    except Exception as e:
        logger.error(f"Export error: {e}")
        import traceback
        logger.error(f"Export traceback: {traceback.format_exc()}")
        return jsonify({'success': False, 'error': str(e)})


# Add this debug route to your app.py to understand the data structure
@app.route('/api/debug-export', methods=['POST'])
def debug_export():
    """Debug endpoint to understand the translation data structure"""
    try:
        data = request.get_json()
        
        logger.info("=== DEBUGGING EXPORT DATA ===")
        logger.info(f"Full request data keys: {list(data.keys()) if data else 'None'}")
        
        if 'translated_texts' in data:
            translated_texts = data['translated_texts']
            logger.info(f"translated_texts type: {type(translated_texts)}")
            logger.info(f"translated_texts length: {len(translated_texts) if hasattr(translated_texts, '__len__') else 'N/A'}")
            
            if isinstance(translated_texts, list) and translated_texts:
                for i, item in enumerate(translated_texts[:3]):  # Check first 3 items
                    logger.info(f"Item {i} type: {type(item)}")
                    logger.info(f"Item {i} content: {str(item)[:200]}...")
                    
                    if isinstance(item, dict):
                        logger.info(f"Item {i} keys: {list(item.keys())}")
                        if 'translated_text' in item:
                            logger.info(f"Item {i} translated_text: {item['translated_text'][:100]}...")
                        if 'text' in item:
                            logger.info(f"Item {i} text: {item['text'][:100]}...")
            
            elif isinstance(translated_texts, dict):
                logger.info(f"translated_texts dict keys: {list(translated_texts.keys())}")
                
        if 'original_texts' in data:
            original_texts = data['original_texts']
            logger.info(f"original_texts type: {type(original_texts)}")
            logger.info(f"original_texts length: {len(original_texts) if hasattr(original_texts, '__len__') else 'N/A'}")
        
        logger.info("=== END DEBUG ===")
        
        return jsonify({
            'success': True,
            'debug_info': {
                'data_keys': list(data.keys()) if data else [],
                'translated_texts_type': str(type(data.get('translated_texts'))),
                'translated_texts_sample': str(data.get('translated_texts'))[:500] if data.get('translated_texts') else None
            }
        })
        
    except Exception as e:
        logger.error(f"Debug error: {e}")
        return jsonify({'success': False, 'error': str(e)})

def prepare_text_content(original_texts, translated_texts, include_metadata, metadata):
    """Prepare content for text export"""
    content = []
    
    if include_metadata and metadata:
        content.append("TRANSLATION RESULTS")
        content.append("=" * 50)
        content.append("")
        
        for key, value in metadata.items():
            content.append(f"{key}: {value}")
        
        content.append("")
        content.append("=" * 50)
        content.append("")
    
    # Add content
    for i, translated in enumerate(translated_texts):
        content.append(f"PAGE {i + 1}")
        content.append("-" * 20)
        content.append("")
        
        if original_texts and i < len(original_texts):
            content.append("ORIGINAL:")
            content.append(original_texts[i])
            content.append("")
            content.append("TRANSLATED:")
        
        content.append(translated)
        content.append("")
        content.append("")
    
    return '\n'.join(content)

def get_language_name(code):
    """Get language name from code"""
    languages = {
        'auto': 'Auto-detect',
        'en': 'English',
        'es': 'Spanish',
        'fr': 'French',
        'de': 'German',
        'it': 'Italian',
        'pt': 'Portuguese',
        'ru': 'Russian',
        'zh': 'Chinese',
        'ja': 'Japanese',
        'ko': 'Korean',
        'ar': 'Arabic',
        'hi': 'Hindi',
        'ta': 'Tamil'
    }
    return languages.get(code, code.upper())

@app.route('/api/health', methods=['GET'])
def health_check():
    """Health check endpoint"""
    return jsonify({
        'status': 'healthy',
        'timestamp': datetime.now().isoformat(),
        'services': {
            'ocr': bool(ocr_model),
            'translation': bool(translation_model),
            'export': bool(export_model)
        }
    })

@app.route('/api/supported-languages', methods=['GET'])
def get_supported_languages():
    """Get list of supported languages for translation"""
    languages = {
        'auto': 'Auto-detect',
        'en': 'English',
        'es': 'Spanish',
        'fr': 'French',
        'de': 'German',
        'it': 'Italian',
        'pt': 'Portuguese',
        'ru': 'Russian',
        'zh': 'Chinese',
        'ja': 'Japanese',
        'ko': 'Korean',
        'ar': 'Arabic',
        'hi': 'Hindi',
        'ta': 'Tamil',
        'bn': 'Bengali',
        'ur': 'Urdu',
        'th': 'Thai',
        'vi': 'Vietnamese',
        'tr': 'Turkish',
        'pl': 'Polish',
        'nl': 'Dutch',
        'sv': 'Swedish',
        'da': 'Danish',
        'no': 'Norwegian',
        'fi': 'Finnish',
        'el': 'Greek',
        'he': 'Hebrew',
        'cs': 'Czech',
        'sk': 'Slovak',
        'hu': 'Hungarian',
        'ro': 'Romanian',
        'bg': 'Bulgarian',
        'hr': 'Croatian',
        'sr': 'Serbian',
        'sl': 'Slovenian',
        'et': 'Estonian',
        'lv': 'Latvian',
        'lt': 'Lithuanian',
        'mt': 'Maltese',
        'is': 'Icelandic'
    }
    
    return jsonify({
        'success': True,
        'languages': languages
    })

@app.errorhandler(413)
def too_large(e):
    """Handle file too large error"""
    return jsonify({
        'success': False,
        'error': 'File too large. Maximum size allowed is 50MB.'
    }), 413

@app.errorhandler(404)
def not_found(e):
    """Handle 404 errors"""
    return jsonify({
        'success': False,
        'error': 'Endpoint not found'
    }), 404

@app.errorhandler(500)
def internal_error(e):
    """Handle internal server errors"""
    logger.error(f"Internal server error: {e}")
    return jsonify({
        'success': False,
        'error': 'Internal server error'
    }), 500

# Cleanup function for temporary files
import atexit
def cleanup_temp_files():
    """Clean up temporary files on app shutdown"""
    try:
        temp_dir = tempfile.gettempdir()
        for filename in os.listdir(temp_dir):
            if filename.startswith('tmp') and (
                filename.endswith('.pdf') or 
                filename.endswith('.docx') or 
                filename.endswith('.xlsx') or 
                filename.endswith('.txt')
            ):
                try:
                    os.remove(os.path.join(temp_dir, filename))
                except:
                    pass
    except:
        pass

atexit.register(cleanup_temp_files)

@app.route('/tts', methods=['POST'])
def tts():
    data = request.json
    text = data.get('text', '')
    language = data.get('language', 'en')
    output_path = 'static/tts_output.mp3'
    if not text:
        return jsonify({'error': 'No text provided'}), 400
    text_to_speech(text, language, output_path)
    return jsonify({'audio_url': output_path})

@app.route('/tts_translated', methods=['POST'])
def tts_translated():
    data = request.json
    text = data.get('text', '')
    language = data.get('language', 'en')
    output_path = 'static/tts_translated.mp3'
    if not text:
        return jsonify({'error': 'No text provided'}), 400
    text_to_speech(text, language, output_path)
    return jsonify({'audio_url': output_path})

@app.route('/ner', methods=['POST'])
def ner():
    data = request.json
    text = data.get('text', '')
    if not text:
        return jsonify({'error': 'No text provided'}), 400
    entities = extract_entities(text)
    return jsonify({'entities': entities})

if __name__ == '__main__':
    # Create necessary directories
    os.makedirs('templates', exist_ok=True)
    os.makedirs('static/css', exist_ok=True)
    os.makedirs('static/js', exist_ok=True)
    
    # Print startup information
    print("=" * 60)
    print("OCR Translation Web Application")
    print("=" * 60)
    print(f"Upload folder: {app.config['UPLOAD_FOLDER']}")
    print(f"Max file size: {app.config['MAX_CONTENT_LENGTH'] // (1024*1024)}MB")
    print(f"Allowed extensions: {', '.join(ALLOWED_EXTENSIONS)}")
    print("=" * 60)
    print("Available endpoints:")
    print("  GET  /                     - Main application")
    print("  POST /api/extract-text    - Extract text from images/PDFs")
    print("  POST /api/translate-text  - Translate extracted text")
    print("  POST /api/export-file     - Export results to file")
    print("  GET  /api/health          - Health check")
    print("  GET  /api/supported-languages - Get supported languages")
    print("=" * 60)
    
    # Run the application
    app.run(
        host='0.0.0.0',
        port=5000,
        debug=True,
        threaded=True
    )