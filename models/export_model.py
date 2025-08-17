"""
Export Model for converting text to various formats
Handles PDF, DOCX, and Excel export functionality
"""

from reportlab.lib.pagesizes import letter, A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer
from reportlab.lib.enums import TA_LEFT, TA_CENTER, TA_JUSTIFY
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont

from docx import Document
from docx.shared import Inches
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

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class ExportModel:
    def __init__(self):
        """Initialize export model"""
        self.temp_files = []
        logger.info("Export model initialized")
    
    def create_pdf(self, 
                   content: str, 
                   title: str = "Digitized Notes",
                   metadata: Dict = None) -> bytes:
        """
        Create PDF from text content
        
        Args:
            content: Text content to convert
            title: Document title
            metadata: Additional metadata for the document
            
        Returns:
            bytes: PDF file content
        """
        try:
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
            
            # Custom styles
            title_style = ParagraphStyle(
                'CustomTitle',
                parent=styles['Heading1'],
                fontSize=18,
                textColor='#2c3e50',
                alignment=TA_CENTER,
                spaceAfter=30
            )
            
            content_style = ParagraphStyle(
                'CustomContent',
                parent=styles['Normal'],
                fontSize=12,
                textColor='#34495e',
                alignment=TA_LEFT,
                spaceAfter=12,
                leading=14
            )
            
            # Build document content
            story = []
            
            # Add title
            story.append(Paragraph(title, title_style))
            story.append(Spacer(1, 12))
            
            # Add metadata if provided
            if metadata:
                meta_style = ParagraphStyle(
                    'MetaStyle',
                    parent=styles['Normal'],
                    fontSize=10,
                    textColor='#7f8c8d',
                    alignment=TA_LEFT,
                    spaceAfter=6
                )
                
                for key, value in metadata.items():
                    story.append(Paragraph(f"<b>{key}:</b> {value}", meta_style))
                
                story.append(Spacer(1, 20))
            
            # Add content
            # Split content into paragraphs
            paragraphs = content.split('\n')
            
            for paragraph in paragraphs:
                if paragraph.strip():  # Skip empty paragraphs
                    # Escape special characters for ReportLab
                    escaped_paragraph = paragraph.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')
                    story.append(Paragraph(escaped_paragraph, content_style))
                else:
                    story.append(Spacer(1, 6))
            
            # Build PDF
            doc.build(story)
            
            # Get PDF bytes
            buffer.seek(0)
            pdf_bytes = buffer.read()
            buffer.close()
            
            logger.info("PDF created successfully")
            return pdf_bytes
            
        except Exception as e:
            logger.error(f"Error creating PDF: {e}")
            raise
    
    def create_docx(self, 
                    content: str, 
                    title: str = "Digitized Notes",
                    metadata: Dict = None) -> bytes:
        """
        Create DOCX from text content
        
        Args:
            content: Text content to convert
            title: Document title
            metadata: Additional metadata for the document
            
        Returns:
            bytes: DOCX file content
        """
        try:
            # Create document
            doc = Document()
            
            # Add title
            title_paragraph = doc.add_paragraph()
            title_run = title_paragraph.add_run(title)
            title_run.bold = True
            title_run.font.size = openpyxl.shared.units.Pt(18)
            title_paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
            
            # Add spacing
            doc.add_paragraph()
            
            # Add metadata if provided
            if metadata:
                for key, value in metadata.items():
                    meta_paragraph = doc.add_paragraph()
                    meta_run = meta_paragraph.add_run(f"{key}: {value}")
                    meta_run.font.size = openpyxl.shared.units.Pt(10)
                    meta_run.italic = True
                
                doc.add_paragraph()  # Add spacing
            
            # Add content
            paragraphs = content.split('\n')
            
            for paragraph_text in paragraphs:
                if paragraph_text.strip():
                    paragraph = doc.add_paragraph(paragraph_text)
                    paragraph.alignment = WD_ALIGN_PARAGRAPH.LEFT
                else:
                    doc.add_paragraph()  # Empty paragraph for spacing
            
            # Save to BytesIO
            buffer = io.BytesIO()
            doc.save(buffer)
            buffer.seek(0)
            docx_bytes = buffer.read()
            buffer.close()
            
            logger.info("DOCX created successfully")
            return docx_bytes
            
        except Exception as e:
            logger.error(f"Error creating DOCX: {e}")
            raise
    
    def create_excel(self, 
                     content: Union[str, List[Dict]], 
                     title: str = "Digitized Notes",
                     metadata: Dict = None,
                     format_type: str = "text") -> bytes:
        """
        Create Excel file from content
        
        Args:
            content: Text content or structured data
            title: Document title
            metadata: Additional metadata
            format_type: "text" for simple text, "structured" for tabular data
            
        Returns:
            bytes: Excel file content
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
                            cell.value = str(row_data.get(header, ''))
                            cell.font = content_font
                        current_row += 1
            else:
                # Handle text content
                content_str = content if isinstance(content, str) else str(content)
                paragraphs = content_str.split('\n')
                
                # Add content header
                ws[f'A{current_row}'] = "Content"
                ws[f'A{current_row}'].font = Font(bold=True)
                current_row += 1
                
                # Add paragraphs
                for paragraph in paragraphs:
                    if paragraph.strip():
                        ws[f'A{current_row}'] = paragraph.strip()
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
            
            logger.info("Excel file created successfully")
            return excel_bytes
            
        except Exception as e:
            logger.error(f"Error creating Excel file: {e}")
            raise
    
    def create_structured_excel(self, 
                               extracted_texts: List[str],
                               translations: List[str] = None,
                               source_language: str = None,
                               target_language: str = None,
                               image_names: List[str] = None) -> bytes:
        """
        Create structured Excel with OCR results and translations
        
        Args:
            extracted_texts: List of extracted texts
            translations: List of translated texts (optional)
            source_language: Source language name
            target_language: Target language name
            image_names: List of image names/sources
            
        Returns:
            bytes: Excel file content
        """
        try:
            # Prepare data
            data = []
            
            for i, text in enumerate(extracted_texts):
                row = {
                    'Image': image_names[i] if image_names and i < len(image_names) else f"Image_{i+1}",
                    'Extracted_Text': text,
                    'Character_Count': len(text),
                    'Word_Count': len(text.split()) if text else 0,
                    'Processing_Date': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
                }
                
                if translations and i < len(translations):
                    row['Translated_Text'] = translations[i]
                    row['Translation_Character_Count'] = len(translations[i])
                
                data.append(row)
            
            # Create metadata
            metadata = {
                'Total_Images': len(extracted_texts),
                'Processing_Date': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
                'Source_Language': source_language or 'Auto-detected',
                'Target_Language': target_language or 'N/A'
            }
            
            return self.create_excel(
                content=data, 
                title="OCR and Translation Results",
                metadata=metadata,
                format_type="structured"
            )
            
        except Exception as e:
            logger.error(f"Error creating structured Excel: {e}")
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
# Fixed methods for export_model.py
# Add these methods to your ExportModel class or replace existing ones

# Add these methods to your ExportModel class in export_model.py

def create_pdf_with_pages(self, 
                         pages_data: List[Dict], 
                         title: str = "Digitized Notes",
                         metadata: Dict = None) -> bytes:
    """
    Create PDF with separate pages maintained
    """
    try:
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
        
        # Title style
        title_style = ParagraphStyle(
            'CustomTitle', 
            parent=styles['Heading1'], 
            fontSize=18, 
            alignment=TA_CENTER, 
            spaceAfter=30
        )
        
        # Add title
        story.append(Paragraph(self._escape_text(title), title_style))
        story.append(Spacer(1, 12))
        
        # Add metadata if provided
        if metadata:
            meta_style = ParagraphStyle(
                'MetaStyle', 
                parent=styles['Normal'], 
                fontSize=10, 
                spaceAfter=6
            )
            
            for key, value in metadata.items():
                meta_text = f"<b>{self._escape_text(str(key))}:</b> {self._escape_text(str(value))}"
                story.append(Paragraph(meta_text, meta_style))
            
            story.append(Spacer(1, 20))
        
        # Content styles
        content_style = ParagraphStyle(
            'CustomContent', 
            parent=styles['Normal'], 
            fontSize=12, 
            alignment=TA_LEFT, 
            spaceAfter=12, 
            leading=14
        )
        
        page_header_style = ParagraphStyle(
            'PageHeader', 
            parent=styles['Heading2'],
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
            
            story.append(Paragraph(self._escape_text(header_text), page_header_style))
            
            # Page content
            page_text = page_data.get('text', '')
            if page_text:
                # Split into paragraphs and process each
                paragraphs = page_text.split('\n')
                
                for paragraph in paragraphs:
                    if paragraph.strip():
                        clean_paragraph = self._clean_ocr_text(paragraph)
                        escaped_paragraph = self._escape_text(clean_paragraph)
                        story.append(Paragraph(escaped_paragraph, content_style))
                    else:
                        story.append(Spacer(1, 6))
            else:
                story.append(Paragraph(self._escape_text("No text found on this page"), content_style))
            
            # Add separator between pages (except for last page)
            if i < len([p for p in pages_data if p.get('has_content', True)]) - 1:
                story.append(Spacer(1, 20))
        
        # Build PDF
        doc.build(story)
        buffer.seek(0)
        pdf_bytes = buffer.read()
        buffer.close()
        
        logger.info(f"PDF created successfully with {len(pages_data)} pages")
        return pdf_bytes
        
    except Exception as e:
        logger.error(f"Error creating page-aware PDF: {e}")
        return self._create_fallback_pdf(pages_data, title, metadata)

def _escape_text(self, text: str) -> str:
    """Escape text for safe use in ReportLab PDF generation"""
    try:
        if not text:
            return ""
        
        text = str(text)
        
        # Handle encoding issues
        try:
            text = text.encode('utf-8', errors='replace').decode('utf-8')
        except:
            text = text.encode('ascii', errors='replace').decode('ascii')
        
        # Escape HTML/XML characters for ReportLab
        text = text.replace('&', '&amp;')
        text = text.replace('<', '&lt;')
        text = text.replace('>', '&gt;')
        text = text.replace('"', '&quot;')
        text = text.replace("'", '&#39;')
        
        # Remove problematic characters
        text = text.replace('\x00', '')
        text = text.replace('\r\n', '\n')
        text = text.replace('\r', '\n')
        
        import re
        text = re.sub(r'[\x00-\x08\x0B\x0C\x0E-\x1F\x7F]', '', text)
        
        return text
        
    except Exception as e:
        logger.error(f"Error escaping text: {e}")
        return str(text).encode('ascii', errors='replace').decode('ascii')

def _clean_ocr_text(self, text: str) -> str:
    """Clean OCR text to remove common artifacts"""
    try:
        if not text:
            return ""
        
        text = str(text)
        
        import re
        text = re.sub(r'\s+', ' ', text)
        text = re.sub(r'--- PAGE \d+ ---', '', text)
        text = re.sub(r'([,.!?;:])\s*', r'\1 ', text)
        
        return text.strip()
        
    except Exception as e:
        logger.error(f"Error cleaning OCR text: {e}")
        return str(text)

def _create_fallback_pdf(self, pages_data: List[Dict], title: str, metadata: Dict = None) -> bytes:
    """Create a simple fallback PDF when main method fails"""
    try:
        from reportlab.pdfgen import canvas
        from reportlab.lib.pagesizes import A4
        
        buffer = io.BytesIO()
        c = canvas.Canvas(buffer, pagesize=A4)
        width, height = A4
        
        c.setTitle(title)
        y_position = height - 72
        
        # Add title
        c.setFont("Helvetica-Bold", 16)
        c.drawString(72, y_position, title[:60])
        y_position -= 40
        
        # Add pages
        c.setFont("Helvetica", 12)
        for page_data in pages_data:
            page_text = page_data.get('text', '')
            page_num = page_data.get('page_number', '?')
            
            if y_position < 100:
                c.showPage()
                y_position = height - 72
                c.setFont("Helvetica", 12)
            
            c.drawString(72, y_position, f"Page {page_num}:")
            y_position -= 20
            
            # Add text with simple wrapping
            if page_text:
                words = page_text.split()
                line = ""
                for word in words:
                    test_line = line + " " + word if line else word
                    if len(test_line) > 80:
                        if line:
                            c.drawString(72, y_position, line)
                            y_position -= 15
                            if y_position < 100:
                                c.showPage()
                                y_position = height - 72
                                c.setFont("Helvetica", 12)
                        line = word
                    else:
                        line = test_line
                
                if line:
                    c.drawString(72, y_position, line)
                    y_position -= 15
            
            y_position -= 20
        
        c.save()
        buffer.seek(0)
        return buffer.read()
        
    except Exception as e:
        logger.error(f"Fallback PDF creation failed: {e}")
        return b""