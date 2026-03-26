"""
Document Processing Module for PII Detection POC

Handles text extraction from various document formats (PDF, TXT, DOCX).
Implements secure file handling and processing best practices.
"""

import asyncio
import tempfile
from pathlib import Path
from typing import Optional
from fastapi import UploadFile, HTTPException
import logging

# Import document processing libraries
try:
    import PyPDF2
    PDF_AVAILABLE = True
except ImportError:
    PDF_AVAILABLE = False

try:
    from docx import Document
    DOCX_AVAILABLE = True
except ImportError:
    DOCX_AVAILABLE = False

logger = logging.getLogger(__name__)

class DocumentProcessor:
    """
    Document processor for extracting text from various file formats.
    Supports PDF, TXT, and DOCX files with secure processing.
    """
    
    def __init__(self, config):
        self.config = config
        self.max_file_size = config.get('storage.max_file_size_mb', 100) * 1024 * 1024  # Convert to bytes
        
        # Supported file extensions
        self.supported_extensions = {'.txt'}
        
        if PDF_AVAILABLE:
            self.supported_extensions.add('.pdf')
        else:
            logger.warning("PyPDF2 not available - PDF processing disabled")
        
        if DOCX_AVAILABLE:
            self.supported_extensions.add('.docx')
        else:
            logger.warning("python-docx not available - DOCX processing disabled")
    
    async def extract_text(self, file: UploadFile) -> str:
        """
        Extract text content from uploaded file
        
        Args:
            file: Uploaded file object
            
        Returns:
            Extracted text content
            
        Raises:
            HTTPException: If file processing fails
        """
        try:
            # Validate file
            self._validate_file(file)
            
            # Get file extension
            file_extension = Path(file.filename).suffix.lower()
            
            # Read file content
            content = await file.read()
            
            # Process based on file type
            if file_extension == '.txt':
                return await self._extract_from_txt(content)
            elif file_extension == '.pdf' and PDF_AVAILABLE:
                return await self._extract_from_pdf(content)
            elif file_extension == '.docx' and DOCX_AVAILABLE:
                return await self._extract_from_docx(content)
            else:
                raise HTTPException(
                    status_code=400,
                    detail=f"Unsupported file type: {file_extension}"
                )
                
        except HTTPException:
            raise
        except Exception as e:
            logger.error(f"Text extraction failed for {file.filename}: {str(e)}")
            raise HTTPException(
                status_code=500,
                detail=f"Text extraction failed: {str(e)}"
            )
    
    def _validate_file(self, file: UploadFile):
        """Validate uploaded file"""
        # Check file extension
        file_extension = Path(file.filename).suffix.lower()
        if file_extension not in self.supported_extensions:
            raise HTTPException(
                status_code=400,
                detail=f"Unsupported file type. Supported: {list(self.supported_extensions)}"
            )
        
        # Note: File size validation would require reading the file first
        # In production, consider streaming validation or web server limits
    
    async def _extract_from_txt(self, content: bytes) -> str:
        """Extract text from TXT file"""
        try:
            # Try different encodings
            encodings = ['utf-8', 'utf-16', 'latin-1', 'cp1252']
            
            for encoding in encodings:
                try:
                    text = content.decode(encoding)
                    logger.info(f"Successfully decoded text file with {encoding} encoding")
                    return text.strip()
                except UnicodeDecodeError:
                    continue
            
            raise ValueError("Could not decode text file with any supported encoding")
            
        except Exception as e:
            raise ValueError(f"Failed to extract text from TXT file: {str(e)}")
    
    async def _extract_from_pdf(self, content: bytes) -> str:
        """Extract text from PDF file using PyPDF2 with enhanced error handling"""
        if not PDF_AVAILABLE:
            raise ValueError("PDF processing not available - PyPDF2 not installed")
        
        try:
            # Use temporary file for PDF processing
            with tempfile.NamedTemporaryFile(suffix='.pdf', delete=False) as temp_file:
                temp_file.write(content)
                temp_file_path = temp_file.name
            
            try:
                # Extract text from PDF
                text_content = ""
                total_pages = 0
                successful_pages = 0
                
                with open(temp_file_path, 'rb') as pdf_file:
                    pdf_reader = PyPDF2.PdfReader(pdf_file)
                    total_pages = len(pdf_reader.pages)
                    
                    logger.info(f"Processing PDF with {total_pages} pages")
                    
                    # Extract text from all pages
                    for page_num, page in enumerate(pdf_reader.pages):
                        try:
                            page_text = page.extract_text()
                            if page_text and page_text.strip():
                                text_content += page_text + "\n"
                                successful_pages += 1
                                logger.debug(f"Extracted text from page {page_num + 1}: {len(page_text)} characters")
                            else:
                                logger.warning(f"No text found on page {page_num + 1}")
                        except Exception as e:
                            logger.warning(f"Failed to extract text from PDF page {page_num + 1}: {str(e)}")
                            continue
                
                logger.info(f"PDF processing summary: {successful_pages}/{total_pages} pages processed successfully")
                
                if not text_content.strip():
                    # Provide more detailed error message
                    error_msg = f"No text content found in PDF. Processed {total_pages} pages, but no extractable text was found. "
                    error_msg += "This PDF may contain:\n"
                    error_msg += "- Scanned images instead of text\n"
                    error_msg += "- Text embedded as graphics\n"
                    error_msg += "- Protected/encrypted content\n"
                    error_msg += "- Complex formatting not supported by PyPDF2\n"
                    error_msg += "Consider using a different PDF or converting it to text format first."
                    raise ValueError(error_msg)
                
                logger.info(f"Successfully extracted text from PDF: {len(text_content)} characters from {successful_pages} pages")
                return text_content.strip()
                
            finally:
                # Clean up temporary file
                try:
                    Path(temp_file_path).unlink()
                except Exception as e:
                    logger.warning(f"Failed to delete temporary file: {str(e)}")
                    
        except Exception as e:
            raise ValueError(f"Failed to extract text from PDF: {str(e)}")
    
    async def _extract_from_docx(self, content: bytes) -> str:
        """Extract text from DOCX file using python-docx"""
        if not DOCX_AVAILABLE:
            raise ValueError("DOCX processing not available - python-docx not installed")
        
        try:
            # Use temporary file for DOCX processing
            with tempfile.NamedTemporaryFile(suffix='.docx', delete=False) as temp_file:
                temp_file.write(content)
                temp_file_path = temp_file.name
            
            try:
                # Extract text from DOCX
                doc = Document(temp_file_path)
                
                # Extract text from all paragraphs
                text_content = ""
                for paragraph in doc.paragraphs:
                    if paragraph.text.strip():
                        text_content += paragraph.text + "\n"
                
                # Extract text from tables
                for table in doc.tables:
                    for row in table.rows:
                        for cell in row.cells:
                            if cell.text.strip():
                                text_content += cell.text + "\n"
                
                if not text_content.strip():
                    raise ValueError("No text content found in DOCX")
                
                logger.info(f"Extracted text from DOCX: {len(text_content)} characters")
                return text_content.strip()
                
            finally:
                # Clean up temporary file
                try:
                    Path(temp_file_path).unlink()
                except Exception as e:
                    logger.warning(f"Failed to delete temporary file: {str(e)}")
                    
        except Exception as e:
            raise ValueError(f"Failed to extract text from DOCX: {str(e)}")
    
    def get_supported_formats(self) -> list:
        """Return list of supported file formats"""
        return list(self.supported_extensions)