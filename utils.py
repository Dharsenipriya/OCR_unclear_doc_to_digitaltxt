"""
Fixed Export Model with proper Unicode and Tamil font support
Handles PDF, DOCX, and Excel export functionality with proper text encoding
"""

from reportlab.lib.pagesizes import letter, A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer
from reportlab.lib.enums import TA_LEFT, TA_CENTER, TA_JUSTIFY
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas

from docx import Document
from docx.shared import Inches, Pt
from docx.enum.text import WD_ALIGN_PARAGRAPH

import pandas as pd
import openpyxl
from openpyxl.styles import Font, Alignment, PatternFill

import io
import logging
from datetime import datetime
from typing import Dict, List, Optional, Union
import tempfile
import os
import unicodedata

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class ExportModel:
    def __init__(self):
        """Initialize export model with Unicode support"""
        self.temp_files = []
        self.unicode_font_registered = False
        logger.info("Export model initialized with Unicode support")
        
    def _register_unicode_font(self):
        """Register a Unicode font for proper text rendering"""
        try:
            if self.unicode_font_registered:
                return
                
            # Try to use system fonts that support Unicode
            import platform
            system = platform.system()
            
            font_paths = []
            if system == "Windows":
                font_paths = [
                    "C:/Windows/Fonts/arial.ttf",
                    "C:/Windows/Fonts/calibri.ttf",
                    "C:/Windows/Fonts/times.ttf"
                ]
            elif system == "Darwin":  # macOS
                font_paths = [
                    "/System/Library/Fonts/Arial.ttf",
                    "/System/Library/Fonts/Times New Roman.ttf"
                ]
            else:  # Linux
                font_paths = [
                    "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
                    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
                    "/System/Library/Fonts/Arial.ttf"
                ]
            
            # Try to register a Unicode-capable font
            for font_path in font_paths:
                try:
                    if os.path.exists(font_path):
                        pdfmetrics.registerFont(TTFont('UnicodeFont', font_path))
                        self.unicode_font_registered = True
                        logger.info(f"Registered Unicode font: {font_path}")
                        return
                except Exception as e:
                    logger.debug(f"Could not register font {font_path}: {e}")
                    continue
            
            logger.warning("No Unicode font could be registered, using default fonts")
            
        except Exception as e:
            logger.warning(f"Error registering Unicode font: {e}")

    def _ensure_string(self, content) -> str:
        """
        Ensure content is converted to a proper string, handling various data types
        including translation response objects
        """
        try:
            if content is None:
                return ""
            
            # Handle translation result objects/dicts
            if isinstance(content, dict):
                # Try to extract translated text from various possible keys
                if 'translated_text' in content:
                    text_content = content['translated_text']
                elif 'text' in content:
                    text_content = content['text']
                elif 'translation' in content:
                    # Handle nested translation objects
                    if isinstance(content['translation'], dict):
                        text_content = content['translation'].get('translated_text', '')
                    else:
                        text_content = str(content['translation'])
                else:
                    # Fallback: convert entire dict to string
                    text_content = str(content)
            
            # Handle list of items
            elif isinstance(content, list):
                converted_items = []
                for item in content:
                    item_str = self._ensure_string(item)
                    if item_str.strip():
                        converted_items.append(item_str)
                return '\n\n'.join(converted_items)
            
            # Handle bytes data
            elif isinstance(content, bytes):
                try:
                    text_content = content.decode('utf-8')
                except UnicodeDecodeError:
                    try:
                        text_content = content.decode('latin-1', errors='replace')
                    except:
                        text_content = content.decode('utf-8', errors='replace')
            
            # Already a string
            elif isinstance(content, str):
                text_content = content
            
            # Convert other types to string
            else:
                text_content = str(content)
            
            # Clean and validate the text
            if text_content:
                # Remove null bytes and other problematic characters
                text_content = text_content.replace('\x00', '')
                
                # Normalize Unicode
                import unicodedata
                text_content = unicodedata.normalize('NFKD', text_content)
                
                # Remove any remaining unprintable characters except newlines, tabs, and carriage returns
                cleaned_text = ''.join(
                    char if char.isprintable() or char in ['\n', '\t', '\r'] else ' '
                    for char in text_content
                )
                
                # Check for corrupted data (like long sequences of the same character)
                if len(cleaned_text) > 50:
                    unique_chars = len(set(cleaned_text.replace(' ', '').replace('\n', '').replace('\t', '')))
                    if unique_chars <= 2:
                        logger.warning("Detected potentially corrupted text data")
                        return "Translation data appears corrupted - please retry"
                
                # Clean up extra whitespace but preserve structure
                import re
                cleaned_text = re.sub(r'[ \t]+', ' ', cleaned_text)  # Replace multiple spaces/tabs with single space
                cleaned_text = re.sub(r'\n\s*\n', '\n\n', cleaned_text)  # Clean up multiple newlines
                
                return cleaned_text.strip()
            
            return ""
            
        except Exception as e:
            logger.error(f"Error ensuring string format: {e}")
            # Fallback: try to extract something useful
            try:
                if hasattr(content, '__dict__'):
                    # Try to find text-like attributes
                    for attr in ['translated_text', 'text', 'content', 'value']:
                        if hasattr(content, attr):
                            value = getattr(content, attr)
                            if value and isinstance(value, (str, bytes)):
                                return str(value) if isinstance(value, str) else value.decode('utf-8', errors='replace')
                
                return str(content) if content else ""
            except:
                return "Error processing content"

    def _make_text_pdf_safe(self, text: str) -> str:
  
        try:
            if not text:
                return ""
            
            # Convert to string if not already
            text = str(text)
            
            # Remove or replace problematic characters
            import re
            
            # Remove control characters except newlines and tabs
            text = re.sub(r'[\x00-\x08\x0B\x0C\x0E-\x1F\x7F]', '', text)
            
            # Replace problematic characters with safe alternatives
            replacements = {
                '\u2018': "'",  # Left single quotation mark
                '\u2019': "'",  # Right single quotation mark
                '\u201C': '"',  # Left double quotation mark
                '\u201D': '"',  # Right double quotation mark
                '\u2013': '-',  # En dash
                '\u2014': '--', # Em dash
                '\u2026': '...', # Ellipsis
            }
            
            for old, new in replacements.items():
                text = text.replace(old, new)
            
            # Ensure text is not too long for a single paragraph
            if len(text) > 2000:
                text = text[:1997] + "..."
            
            return text
            
        except Exception as e:
            logger.error(f"Error making text PDF safe: {e}")
            return "Text processing error"

    def _clean_unicode_text(self, text: str) -> str:
        """Clean and normalize Unicode text"""
        try:
            if not text:
                return ""
            
            # Normalize Unicode text
            text = unicodedata.normalize('NFKD', text)
            
            # Remove control characters but keep newlines and tabs
            cleaned = ""
            for char in text:
                if unicodedata.category(char)[0] not in ['C'] or char in ['\n', '\t', '\r']:
                    cleaned += char
                else:
                    cleaned += ' '
            
            # Clean up extra whitespace
            import re
            cleaned = re.sub(r'\s+', ' ', cleaned)
            cleaned = cleaned.strip()
            
            return cleaned
            
        except Exception as e:
            logger.error(f"Error cleaning Unicode text: {e}")
            return str(text) if text else ""

    def _escape_text_for_pdf(self, text: str) -> str:
        """Escape text for safe use in ReportLab PDF with Unicode support"""
        try:
            if not text:
                return ""
            
            # Clean the text first
            text = self._clean_unicode_text(text)
            
            # For ReportLab, we need to handle XML escaping but preserve Unicode
            text = text.replace('&', '&amp;')
            text = text.replace('<', '&lt;')
            text = text.replace('>', '&gt;')
            
            return text
            
        except Exception as e:
            logger.error(f"Error escaping text for PDF: {e}")
            return str(text) if text else ""

    
# Add these improved methods to your ExportModel class in utils.py
# Replace the existing PDF creation methods with these:

    def create_pdf(self, 
                content: Union[str, bytes, List, Dict], 
                title: str = "Digitized Notes",
                metadata: Dict = None) -> bytes:
        """
        Create PDF with proper Unicode support and text handling
        """
        try:
            # Register Unicode font
            self._register_unicode_font()
            
            # Ensure content is a proper string with better text extraction
            content_str = self._ensure_string_for_pdf(content)
            
            logger.info(f"Creating PDF with content preview: {content_str[:100]}...")
            
            # Create a BytesIO buffer
            buffer = io.BytesIO()
            
            # Create PDF document
            doc = SimpleDocTemplate(
                buffer,
                pagesize=A4,
                rightMargin=72,
                leftMargin=72,
                topMargin=72,
                bottomMargin=18
            )
            
            # Get styles
            styles = getSampleStyleSheet()
            
            # Use Unicode font if available
            font_name = 'UnicodeFont' if self.unicode_font_registered else 'Helvetica'
            
            # Custom styles with Unicode font
            title_style = ParagraphStyle(
                'CustomTitle',
                parent=styles['Heading1'],
                fontName=font_name,
                fontSize=18,
                textColor='#2c3e50',
                alignment=TA_CENTER,
                spaceAfter=30
            )
            
            content_style = ParagraphStyle(
                'CustomContent',
                parent=styles['Normal'],
                fontName=font_name,
                fontSize=12,
                textColor='#34495e',
                alignment=TA_LEFT,
                spaceAfter=12,
                leading=14
            )
            
            # Build document content
            story = []
            
            # Add title
            story.append(Paragraph(self._escape_text_for_pdf(title), title_style))
            story.append(Spacer(1, 12))
            
            # Add metadata if provided
            if metadata:
                meta_style = ParagraphStyle(
                    'MetaStyle',
                    parent=styles['Normal'],
                    fontName=font_name,
                    fontSize=10,
                    textColor='#7f8c8d',
                    alignment=TA_LEFT,
                    spaceAfter=6
                )
                
                for key, value in metadata.items():
                    meta_text = f"<b>{self._escape_text_for_pdf(str(key))}:</b> {self._escape_text_for_pdf(str(value))}"
                    story.append(Paragraph(meta_text, meta_style))
                
                story.append(Spacer(1, 20))
            
            # Add content
            if content_str and content_str.strip():
                paragraphs = content_str.split('\n')
                
                for paragraph in paragraphs:
                    if paragraph.strip():
                        escaped_paragraph = self._escape_text_for_pdf(paragraph)
                        try:
                            story.append(Paragraph(escaped_paragraph, content_style))
                        except Exception as para_error:
                            # Fallback: create a simple text paragraph
                            logger.warning(f"Error creating paragraph, using fallback: {para_error}")
                            safe_text = self._make_text_pdf_safe(paragraph)
                            story.append(Paragraph(safe_text, content_style))
                    else:
                        story.append(Spacer(1, 6))
            else:
                story.append(Paragraph("No content available", content_style))
            
            # Build PDF
            doc.build(story)
            
            # Get PDF bytes
            buffer.seek(0)
            pdf_bytes = buffer.read()
            buffer.close()
            
            logger.info("PDF created successfully with Unicode support")
            return pdf_bytes
            
        except Exception as e:
            logger.error(f"Error creating PDF: {e}")
            # Try fallback method
            return self._create_fallback_pdf_unicode(content, title, metadata)
        
    def _create_fallback_pdf_unicode(self, content, title: str, metadata: Dict = None) -> bytes:
        """Create a fallback PDF with basic Unicode support"""
        try:
            content_str = self._ensure_string(content)
            
            buffer = io.BytesIO()
            c = canvas.Canvas(buffer, pagesize=A4)
            width, height = A4
            
            c.setTitle(title)
            y_position = height - 72
            
            # Try to use a Unicode-capable font
            try:
                if self.unicode_font_registered:
                    c.setFont("UnicodeFont", 16)
                else:
                    c.setFont("Helvetica", 16)
            except:
                c.setFont("Helvetica", 16)
            
            # Add title
            try:
                c.drawString(72, y_position, title[:60])
            except:
                c.drawString(72, y_position, "Translation Results")
            y_position -= 40
            
            # Add content
            try:
                if self.unicode_font_registered:
                    c.setFont("UnicodeFont", 12)
                else:
                    c.setFont("Helvetica", 12)
            except:
                c.setFont("Helvetica", 12)
            
            if content_str:
                # Simple text wrapping for Unicode content
                max_chars_per_line = 80
                lines = []
                
                for paragraph in content_str.split('\n'):
                    if not paragraph.strip():
                        lines.append("")
                        continue
                    
                    # Break long lines
                    while len(paragraph) > max_chars_per_line:
                        # Find a good break point
                        break_point = max_chars_per_line
                        while break_point > 0 and paragraph[break_point] not in ' \t':
                            break_point -= 1
                        
                        if break_point == 0:
                            break_point = max_chars_per_line
                        
                        lines.append(paragraph[:break_point])
                        paragraph = paragraph[break_point:].strip()
                    
                    if paragraph:
                        lines.append(paragraph)
                
                for line in lines:
                    if y_position < 100:
                        c.showPage()
                        y_position = height - 72
                        try:
                            if self.unicode_font_registered:
                                c.setFont("UnicodeFont", 12)
                            else:
                                c.setFont("Helvetica", 12)
                        except:
                            c.setFont("Helvetica", 12)
                    
                    try:
                        c.drawString(72, y_position, line)
                    except Exception as draw_error:
                        # If Unicode drawing fails, try with a simplified version
                        safe_line = ''.join(char if ord(char) < 127 else '?' for char in line)
                        c.drawString(72, y_position, safe_line)
                    
                    y_position -= 15
            
            c.save()
            buffer.seek(0)
            return buffer.read()
            
        except Exception as e:
            logger.error(f"Fallback PDF creation failed: {e}")
            # Last resort - create minimal PDF
            buffer = io.BytesIO()
            c = canvas.Canvas(buffer, pagesize=A4)
            c.setFont("Helvetica", 12)
            c.drawString(72, 750, "Translation Results")
            c.drawString(72, 720, "Error: Could not render content properly")
            c.save()
            buffer.seek(0)
            return buffer.read()

    def create_pdf_with_pages(self, 
                         pages_data: List[Dict], 
                         title: str = "Digitized Notes",
                         metadata: Dict = None) -> bytes:
    
        try:
            # Register Unicode font
            self._register_unicode_font()
            
            buffer = io.BytesIO()
            doc = SimpleDocTemplate(
                buffer, 
                pagesize=A4, 
                rightMargin=72, 
                leftMargin=72, 
                topMargin=72, 
                bottomMargin=72
            )
            
            styles = getSampleStyleSheet()
            story = []
            
            # Use Unicode font if available
            font_name = 'UnicodeFont' if self.unicode_font_registered else 'Helvetica'
            
            # Title style
            title_style = ParagraphStyle(
                'CustomTitle', 
                parent=styles['Heading1'], 
                fontName=font_name,
                fontSize=18, 
                alignment=TA_CENTER, 
                spaceAfter=30
            )
            
            # Add title
            story.append(Paragraph(self._escape_text_for_pdf(title), title_style))
            story.append(Spacer(1, 12))
            
            # Add metadata if provided
            if metadata:
                meta_style = ParagraphStyle(
                    'MetaStyle', 
                    parent=styles['Normal'], 
                    fontName=font_name,
                    fontSize=10, 
                    spaceAfter=6
                )
                
                for key, value in metadata.items():
                    meta_text = f"<b>{self._escape_text_for_pdf(str(key))}:</b> {self._escape_text_for_pdf(str(value))}"
                    story.append(Paragraph(meta_text, meta_style))
                
                story.append(Spacer(1, 20))
            
            # Content styles
            content_style = ParagraphStyle(
                'CustomContent', 
                parent=styles['Normal'], 
                fontName=font_name,
                fontSize=12, 
                alignment=TA_LEFT, 
                spaceAfter=12, 
                leading=14
            )
            
            page_header_style = ParagraphStyle(
                'PageHeader', 
                parent=styles['Heading2'],
                fontName=font_name,
                fontSize=14, 
                spaceAfter=10
            )
            
            # Process each page
            for i, page_data in enumerate(pages_data):
                if not page_data.get('has_content', True):
                    continue
                    
                # Page header
                page_num = page_data.get('page_number', i + 1)
                header_text = f"Page {page_num}"
                
                story.append(Paragraph(self._escape_text_for_pdf(header_text), page_header_style))
                
                # Page content - ensure it's properly converted to string
                page_text = self._ensure_string_for_pdf(page_data.get('text', ''))
                logger.info(f"Processing page {page_num} with content: {page_text[:100]}...")
                
                if page_text and page_text.strip():
                    # Split into paragraphs and process each
                    paragraphs = page_text.split('\n')
                    
                    for paragraph in paragraphs:
                        if paragraph.strip():
                            escaped_paragraph = self._escape_text_for_pdf(paragraph)
                            try:
                                story.append(Paragraph(escaped_paragraph, content_style))
                            except Exception as para_error:
                                logger.warning(f"Error creating paragraph, using fallback: {para_error}")
                                safe_text = self._make_text_pdf_safe(paragraph)
                                story.append(Paragraph(safe_text, content_style))
                        else:
                            story.append(Spacer(1, 6))
                else:
                    story.append(Paragraph(self._escape_text_for_pdf("No text found on this page"), content_style))
                
                # Add separator between pages (except for last page)
                if i < len([p for p in pages_data if p.get('has_content', True)]) - 1:
                    story.append(Spacer(1, 20))
            
            # Build PDF
            doc.build(story)
            buffer.seek(0)
            pdf_bytes = buffer.read()
            buffer.close()
            
            logger.info(f"PDF created successfully with {len(pages_data)} pages and Unicode support")
            return pdf_bytes
            
        except Exception as e:
            logger.error(f"Error creating page-aware PDF: {e}")
            return self._create_fallback_pdf_unicode(pages_data, title, metadata)
        
    def create_docx(self, 
                    content: Union[str, bytes, List, Dict], 
                    title: str = "Digitized Notes",
                    metadata: Dict = None) -> bytes:
        """
        Create DOCX with proper Unicode support
        """
        try:
            # Ensure content is a string
            content_str = self._ensure_string(content)
            
            logger.info(f"Creating DOCX with content preview: {content_str[:100]}...")
            
            # Create document
            doc = Document()
            
            # Add title
            title_paragraph = doc.add_paragraph()
            title_run = title_paragraph.add_run(title)
            title_run.bold = True
            title_run.font.size = Pt(18)
            title_paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
            
            # Add spacing
            doc.add_paragraph()
            
            # Add metadata if provided
            if metadata:
                for key, value in metadata.items():
                    meta_paragraph = doc.add_paragraph()
                    meta_run = meta_paragraph.add_run(f"{key}: {value}")
                    meta_run.font.size = Pt(10)
                    meta_run.italic = True
                
                doc.add_paragraph()  # Add spacing
            
            # Add content
            if content_str:
                paragraphs = content_str.split('\n')
                
                for paragraph_text in paragraphs:
                    if paragraph_text.strip():
                        clean_text = self._clean_unicode_text(paragraph_text)
                        paragraph = doc.add_paragraph(clean_text)
                        paragraph.alignment = WD_ALIGN_PARAGRAPH.LEFT
                    else:
                        doc.add_paragraph()  # Empty paragraph for spacing
            else:
                doc.add_paragraph("No content available")
            
            # Save to BytesIO
            buffer = io.BytesIO()
            doc.save(buffer)
            buffer.seek(0)
            docx_bytes = buffer.read()
            buffer.close()
            
            logger.info("DOCX created successfully with Unicode support")
            return docx_bytes
            
        except Exception as e:
            logger.error(f"Error creating DOCX: {e}")
            raise

    def create_docx_with_pages(self, 
                              pages_data: List[Dict], 
                              title: str = "Digitized Notes",
                              metadata: Dict = None) -> bytes:
        """
        Create DOCX with separate pages and Unicode support
        """
        try:
            # Create document
            doc = Document()
            
            # Add title
            title_paragraph = doc.add_paragraph()
            title_run = title_paragraph.add_run(title)
            title_run.bold = True
            title_run.font.size = Pt(18)
            title_paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
            
            # Add spacing
            doc.add_paragraph()
            
            # Add metadata if provided
            if metadata:
                for key, value in metadata.items():
                    meta_paragraph = doc.add_paragraph()
                    meta_run = meta_paragraph.add_run(f"{key}: {value}")
                    meta_run.font.size = Pt(10)
                    meta_run.italic = True
                
                doc.add_paragraph()  # Add spacing
            
            # Process each page
            for i, page_data in enumerate(pages_data):
                if not page_data.get('has_content', True):
                    continue
                
                # Page header
                page_num = page_data.get('page_number', i + 1)
                header_paragraph = doc.add_paragraph()
                header_run = header_paragraph.add_run(f"Page {page_num}")
                header_run.bold = True
                header_run.font.size = Pt(14)
                
                # Page content - ensure it's properly converted to string
                page_text = self._ensure_string(page_data.get('text', ''))
                logger.info(f"Processing DOCX page {page_num} with content: {page_text[:100]}...")
                
                if page_text:
                    paragraphs = page_text.split('\n')
                    
                    for paragraph_text in paragraphs:
                        if paragraph_text.strip():
                            clean_text = self._clean_unicode_text(paragraph_text)
                            paragraph = doc.add_paragraph(clean_text)
                            paragraph.alignment = WD_ALIGN_PARAGRAPH.LEFT
                        else:
                            doc.add_paragraph()  # Empty paragraph for spacing
                else:
                    doc.add_paragraph("No text found on this page")
                
                # Add page break (except for last page)
                if i < len([p for p in pages_data if p.get('has_content', True)]) - 1:
                    doc.add_page_break()
            
            # Save to BytesIO
            buffer = io.BytesIO()
            doc.save(buffer)
            buffer.seek(0)
            docx_bytes = buffer.read()
            buffer.close()
            
            logger.info(f"DOCX created successfully with {len(pages_data)} pages and Unicode support")
            return docx_bytes
            
        except Exception as e:
            logger.error(f"Error creating page-aware DOCX: {e}")
            raise

    def create_excel(self, 
                     content: Union[str, bytes, List[Dict], List], 
                     title: str = "Digitized Notes",
                     metadata: Dict = None,
                     format_type: str = "text") -> bytes:
        """
        Create Excel file with Unicode support
        """
        try:
            # Create workbook
            wb = openpyxl.Workbook()
            ws = wb.active
            ws.title = "Digitized Notes"
            
            # Styling
            header_font = Font(bold=True, size=14, color='2c3e50')
            meta_font = Font(italic=True, size=10, color='7f8c8d')
            content_font = Font(size=12, color='34495e')
            
            current_row = 1
            
            # Add title
            ws.merge_cells(f'A{current_row}:D{current_row}')
            title_cell = ws[f'A{current_row}']
            title_cell.value = title
            title_cell.font = header_font
            title_cell.alignment = Alignment(horizontal='center')
            current_row += 2
            
            # Add metadata
            if metadata:
                for key, value in metadata.items():
                    ws[f'A{current_row}'] = f"{key}:"
                    ws[f'B{current_row}'] = str(value)
                    ws[f'A{current_row}'].font = meta_font
                    ws[f'B{current_row}'].font = meta_font
                    current_row += 1
                current_row += 1
            
            if format_type == "structured" and isinstance(content, list):
                # Handle structured data
                if content and isinstance(content[0], dict):
                    # Add headers
                    headers = list(content[0].keys())
                    for col, header in enumerate(headers, 1):
                        cell = ws.cell(row=current_row, column=col)
                        cell.value = header
                        cell.font = Font(bold=True)
                    current_row += 1
                    
                    # Add data
                    for row_data in content:
                        for col, header in enumerate(headers, 1):
                            cell = ws.cell(row=current_row, column=col)
                            value = row_data.get(header, '')
                            # Ensure the value is properly converted to string with Unicode support
                            clean_value = self._ensure_string(value)
                            cell.value = clean_value
                            cell.font = content_font
                        current_row += 1
                elif content:
                    # Handle list of strings/bytes
                    ws[f'A{current_row}'] = "Content"
                    ws[f'A{current_row}'].font = Font(bold=True)
                    current_row += 1
                    
                    for item in content:
                        item_str = self._ensure_string(item)
                        if item_str.strip():
                            ws[f'A{current_row}'] = item_str
                            ws[f'A{current_row}'].font = content_font
                            ws[f'A{current_row}'].alignment = Alignment(wrap_text=True, vertical='top')
                            current_row += 1
            else:
                # Handle text content
                content_str = self._ensure_string(content)
                paragraphs = content_str.split('\n') if content_str else []
                
                # Add content header
                ws[f'A{current_row}'] = "Content"
                ws[f'A{current_row}'].font = Font(bold=True)
                current_row += 1
                
                # Add paragraphs
                for paragraph in paragraphs:
                    if paragraph.strip():
                        clean_text = self._clean_unicode_text(paragraph.strip())
                        ws[f'A{current_row}'] = clean_text
                        ws[f'A{current_row}'].font = content_font
                        ws[f'A{current_row}'].alignment = Alignment(wrap_text=True, vertical='top')
                        current_row += 1
            
            # Auto-adjust column widths
            for column in ws.columns:
                max_length = 0
                column_letter = column[0].column_letter
                
                for cell in column:
                    try:
                        if len(str(cell.value)) > max_length:
                            max_length = len(str(cell.value))
                    except:
                        pass
                
                adjusted_width = min(max_length + 2, 50)  # Cap at 50 characters
                ws.column_dimensions[column_letter].width = adjusted_width
            
            # Save to BytesIO
            buffer = io.BytesIO()
            wb.save(buffer)
            buffer.seek(0)
            excel_bytes = buffer.read()
            buffer.close()
            
            logger.info("Excel file created successfully with Unicode support")
            return excel_bytes
            
        except Exception as e:
            logger.error(f"Error creating Excel file: {e}")
            raise

    def cleanup_temp_files(self):
        """Clean up temporary files"""
        for temp_file in self.temp_files:
            try:
                if os.path.exists(temp_file):
                    os.remove(temp_file)
            except Exception as e:
                logger.warning(f"Could not remove temp file {temp_file}: {e}")
        self.temp_files.clear()

# Singleton instance
_export_model_instance = None

def get_export_model():
    """Get singleton instance of export model"""
    global _export_model_instance
    if _export_model_instance is None:
        _export_model_instance = ExportModel()
    return _export_model_instance