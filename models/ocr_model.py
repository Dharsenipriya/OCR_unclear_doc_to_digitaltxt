import requests
import json
import os
import time
from typing import List, Dict, Optional, Union
from pathlib import Path
import base64
from PIL import Image
import io

class HandwrittenOCR:
    def __init__(self, api_key: str):
        """
        Initialize OCR extractor with OCR.space API key
        
        Args:
            api_key (str): Your OCR.space API key
        """
        self.api_key = "K86368317888957"
        self.base_url = "https://api.ocr.space/parse/image"
        self.supported_formats = {'.jpg', '.jpeg', '.png', '.bmp', '.tiff', '.gif', '.pdf'}
        
    def extract_text_from_file(self, 
                              file_path: str, 
                              language: str = 'eng',
                              engine: int = 2,
                              scale: bool = True,
                              is_table: bool = False,
                              detect_orientation: bool = True) -> Dict:
        """
        Extract text from a single image file
        
        Args:
            file_path (str): Path to the image file
            language (str): Language code (eng, ara, chs, cht, cze, dan, dut, fin, fre, ger, hun, ita, jpn, kor, nor, pol, por, rus, slv, spa, swe, tur)
            engine (int): OCR engine (1, 2, or 3). Engine 2 is best for handwritten text
            scale (bool): Scale image for better OCR
            is_table (bool): Optimize for table structure
            detect_orientation (bool): Auto-rotate image if needed
            
        Returns:
            Dict: OCR results with extracted text and metadata
        """
        if not os.path.exists(file_path):
            raise FileNotFoundError(f"File not found: {file_path}")
            
        file_ext = Path(file_path).suffix.lower()
        if file_ext not in self.supported_formats:
            raise ValueError(f"Unsupported file format: {file_ext}")
        
        payload = {
            'apikey': self.api_key,
            'language': language,
            'OCREngine': engine,
            'scale': str(scale).lower(),
            'isTable': str(is_table).lower(),
            'detectOrientation': str(detect_orientation).lower(),
            'isCreateSearchablePdf': 'false',
            'isSearchablePdfHideTextLayer': 'false'
        }
        
        try:
            with open(file_path, 'rb') as file:
                files = {'file': (os.path.basename(file_path), file, 'multipart/form-data')}
                response = requests.post(self.base_url, data=payload, files=files, timeout=60)
                
            response.raise_for_status()
            return self._process_response(response.json(), file_path)
            
        except requests.exceptions.RequestException as e:
            return {'error': f"API request failed: {str(e)}", 'file': file_path}
        except Exception as e:
            return {'error': f"Unexpected error: {str(e)}", 'file': file_path}
    
    def extract_text_from_url(self, 
                             image_url: str,
                             language: str = 'eng',
                             engine: int = 2) -> Dict:
        """
        Extract text from image URL
        
        Args:
            image_url (str): URL of the image
            language (str): Language code
            engine (int): OCR engine
            
        Returns:
            Dict: OCR results
        """
        payload = {
            'apikey': self.api_key,
            'url': image_url,
            'language': language,
            'OCREngine': engine,
            'scale': 'true',
            'detectOrientation': 'true'
        }
        
        try:
            response = requests.post(self.base_url, data=payload, timeout=60)
            response.raise_for_status()
            return self._process_response(response.json(), image_url)
            
        except requests.exceptions.RequestException as e:
            return {'error': f"API request failed: {str(e)}", 'url': image_url}
        except Exception as e:
            return {'error': f"Unexpected error: {str(e)}", 'url': image_url}
    
    def extract_text_from_base64(self, 
                                base64_string: str,
                                language: str = 'eng',
                                engine: int = 2) -> Dict:
        """
        Extract text from base64 encoded image
        
        Args:
            base64_string (str): Base64 encoded image
            language (str): Language code
            engine (int): OCR engine
            
        Returns:
            Dict: OCR results
        """
        payload = {
            'apikey': self.api_key,
            'base64Image': f"data:image/png;base64,{base64_string}",
            'language': language,
            'OCREngine': engine,
            'scale': 'true',
            'detectOrientation': 'true'
        }
        
        try:
            response = requests.post(self.base_url, data=payload, timeout=60)
            response.raise_for_status()
            return self._process_response(response.json(), "base64_image")
            
        except requests.exceptions.RequestException as e:
            return {'error': f"API request failed: {str(e)}", 'source': 'base64_image'}
        except Exception as e:
            return {'error': f"Unexpected error: {str(e)}", 'source': 'base64_image'}
    
    def process_multiple_images(self, 
                               image_paths: List[str],
                               language: str = 'eng',
                               engine: int = 2,
                               delay: float = 1.0,
                               save_results: bool = True,
                               output_dir: str = "ocr_results") -> Dict:
        """
        Process multiple images and extract text
        
        Args:
            image_paths (List[str]): List of image file paths
            language (str): Language code
            engine (int): OCR engine
            delay (float): Delay between API calls (seconds)
            save_results (bool): Save results to files
            output_dir (str): Directory to save results
            
        Returns:
            Dict: Combined results from all images
        """
        results = {
            'total_images': len(image_paths),
            'successful': 0,
            'failed': 0,
            'results': [],
            'combined_text': '',
            'errors': []
        }
        
        if save_results:
            os.makedirs(output_dir, exist_ok=True)
        
        for i, image_path in enumerate(image_paths, 1):
            print(f"Processing image {i}/{len(image_paths)}: {os.path.basename(image_path)}")
            
            result = self.extract_text_from_file(image_path, language, engine)
            results['results'].append(result)
            
            if 'error' in result:
                results['failed'] += 1
                results['errors'].append(f"{image_path}: {result['error']}")
            else:
                results['successful'] += 1
                if result['text']:
                    results['combined_text'] += f"\n--- Page {i}: {os.path.basename(image_path)} ---\n"
                    results['combined_text'] += result['text'] + "\n"
            
            # Add delay to avoid rate limiting
            if i < len(image_paths):
                time.sleep(delay)
        
        if save_results:
            self._save_results(results, output_dir)
        
        return results
    
    def process_directory(self, 
                         directory_path: str,
                         language: str = 'eng',
                         engine: int = 2,
                         recursive: bool = True,
                         delay: float = 1.0,
                         save_results: bool = True) -> Dict:
        """
        Process all images in a directory
        
        Args:
            directory_path (str): Directory containing images
            language (str): Language code
            engine (int): OCR engine
            recursive (bool): Search subdirectories
            delay (float): Delay between API calls
            save_results (bool): Save results to files
            
        Returns:
            Dict: Combined results from all images
        """
        if not os.path.exists(directory_path):
            raise FileNotFoundError(f"Directory not found: {directory_path}")
        
        image_files = []
        search_pattern = "**/*" if recursive else "*"
        
        for ext in self.supported_formats:
            if ext != '.pdf':  # Handle PDF separately if needed
                pattern = os.path.join(directory_path, search_pattern + ext)
                image_files.extend(Path(directory_path).glob(search_pattern + ext))
        
        image_paths = [str(p) for p in image_files]
        
        if not image_paths:
            return {'error': f"No supported image files found in {directory_path}"}
        
        return self.process_multiple_images(image_paths, language, engine, delay, save_results, 
                                          os.path.join(directory_path, "ocr_results"))
    
    def _process_response(self, response_data: Dict, source: str) -> Dict:
        """Process OCR API response and extract relevant information"""
        if not response_data.get('IsErroredOnProcessing', True):
            parsed_results = response_data.get('ParsedResults', [])
            if parsed_results:
                text_overlay = parsed_results[0].get('TextOverlay', {})
                return {
                    'source': source,
                    'text': parsed_results[0].get('ParsedText', '').strip(),
                    'confidence': text_overlay.get('MeanConfidenceLevel', 0),
                    'processing_time': response_data.get('ProcessingTimeInMilliseconds', 0),
                    'engine_used': response_data.get('OCRExitCode', 0),
                    'raw_response': response_data
                }
        
        error_msg = response_data.get('ErrorMessage', ['Unknown error'])
        if isinstance(error_msg, list):
            error_msg = '; '.join(error_msg)
            
        return {
            'source': source,
            'error': error_msg,
            'raw_response': response_data
        }
    
    def _save_results(self, results: Dict, output_dir: str):
        """Save OCR results to files"""
        # Save combined text
        if results['combined_text']:
            with open(os.path.join(output_dir, 'combined_text.txt'), 'w', encoding='utf-8') as f:
                f.write(results['combined_text'])
        
        # Save detailed results as JSON
        with open(os.path.join(output_dir, 'detailed_results.json'), 'w', encoding='utf-8') as f:
            json.dump(results, f, indent=2, ensure_ascii=False)
        
        # Save summary
        summary = f"""OCR Processing Summary
========================
Total Images: {results['total_images']}
Successful: {results['successful']}
Failed: {results['failed']}

Errors:
{chr(10).join(results['errors']) if results['errors'] else 'None'}
"""
        with open(os.path.join(output_dir, 'summary.txt'), 'w', encoding='utf-8') as f:
            f.write(summary)
    
    def preprocess_image(self, image_path: str, output_path: str = None) -> str:
        """
        Preprocess image for better OCR results
        
        Args:
            image_path (str): Input image path
            output_path (str): Output image path (optional)
            
        Returns:
            str: Path to processed image
        """
        try:
            from PIL import Image, ImageEnhance, ImageFilter
            
            if output_path is None:
                name, ext = os.path.splitext(image_path)
                output_path = f"{name}_processed{ext}"
            
            with Image.open(image_path) as img:
                # Convert to grayscale
                img = img.convert('L')
                
                # Enhance contrast
                enhancer = ImageEnhance.Contrast(img)
                img = enhancer.enhance(1.5)
                
                # Enhance sharpness
                enhancer = ImageEnhance.Sharpness(img)
                img = enhancer.enhance(2.0)
                
                # Apply slight blur to reduce noise
                img = img.filter(ImageFilter.MedianFilter(size=1))
                
                img.save(output_path, quality=95, optimize=True)
                
            return output_path
            
        except Exception as e:
            print(f"Preprocessing failed: {e}")
            return image_path

# Example usage and utility functions
def main():
    """Example usage of the HandwrittenOCR class"""
    
    # Initialize with your API key
    api_key = "K86368317888957"  # Replace with your actual API key
    ocr = HandwrittenOCR(api_key)

def extract_text_with_pages(self, 
                           file_path: str, 
                           language: str = 'eng',
                           engine: int = 2,
                           preserve_layout: bool = True) -> Dict:
    """
    Extract text while preserving page structure and order
    """
    if not os.path.exists(file_path):
        raise FileNotFoundError(f"File not found: {file_path}")
    
    payload = {
        'apikey': self.api_key,
        'language': language,
        'OCREngine': engine,
        'scale': 'true',
        'detectOrientation': 'true',
        'isTable': str(preserve_layout).lower(),  # Better layout preservation
        'isCreateSearchablePdf': 'false'
    }
    
    try:
        with open(file_path, 'rb') as file:
            files = {'file': (os.path.basename(file_path), file, 'multipart/form-data')}
            response = requests.post(self.base_url, data=payload, files=files, timeout=60)
            
        response.raise_for_status()
        return self._process_page_response(response.json(), file_path)
        
    except Exception as e:
        return {'error': f"OCR processing failed: {str(e)}", 'file': file_path}

def _process_page_response(self, response_data: Dict, source: str) -> Dict:
    """Process OCR response and organize by pages"""
    if response_data.get('IsErroredOnProcessing', True):
        error_msg = response_data.get('ErrorMessage', ['Unknown error'])
        if isinstance(error_msg, list):
            error_msg = '; '.join(error_msg)
        return {'error': error_msg, 'source': source}
    
    parsed_results = response_data.get('ParsedResults', [])
    if not parsed_results:
        return {'error': 'No text found', 'source': source}
    
    pages = []
    for i, result in enumerate(parsed_results):
        page_text = result.get('ParsedText', '').strip()
        text_overlay = result.get('TextOverlay', {})
        
        page_info = {
            'page_number': i + 1,
            'text': page_text,
            'confidence': text_overlay.get('MeanConfidenceLevel', 0),
            'word_count': len(page_text.split()) if page_text else 0,
            'char_count': len(page_text),
            'has_content': bool(page_text.strip())
        }
        pages.append(page_info)
    
    # Combine all text for backward compatibility
    combined_text = '\n\n--- PAGE BREAK ---\n\n'.join([
        page['text'] for page in pages if page['has_content']
    ])
    
    return {
        'source': source,
        'total_pages': len(pages),
        'pages': pages,
        'combined_text': combined_text,
        'overall_confidence': sum(p['confidence'] for p in pages) / len(pages) if pages else 0,
        'processing_time': response_data.get('ProcessingTimeInMilliseconds', 0),
        'raw_response': response_data
    }
    

    

if __name__ == "__main__":
    main()