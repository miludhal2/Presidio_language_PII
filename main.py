"""
PII Detection POC - Main FastAPI Application

This application demonstrates hybrid PII detection using:
- Azure AI PII Detection Container (on-premises)
- Microsoft Presidio (anonymization)
- FastAPI for REST endpoints
"""

import os
import uuid
import asyncio
from datetime import datetime
from pathlib import Path
from typing import Optional, Dict, Any
from contextlib import asynccontextmanager

import uvicorn
from fastapi import FastAPI, File, UploadFile, HTTPException, BackgroundTasks
from fastapi.responses import JSONResponse, HTMLResponse, FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from src.config_manager import ConfigManager
from src.document_processor import DocumentProcessor
from src.pii_detector import PIIDetector
from src.anonymizer import PIIAnonymizer
from src.logger import setup_logger

# Initialize configuration and logging
config = ConfigManager()
logger = setup_logger()

# Initialize services
document_processor = DocumentProcessor(config)
pii_detector = PIIDetector(config)
anonymizer = PIIAnonymizer(config)

# In-memory job storage for POC (use database in production)
job_storage: Dict[str, Dict[str, Any]] = {}

# Output directory for anonymized results
OUTPUT_DIR = Path("output")
OUTPUT_DIR.mkdir(exist_ok=True)

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan manager"""
    # Startup
    logger.info("Starting PII Detection POC application")
    
    # Verify container connectivity
    try:
        await pii_detector.health_check()
        await anonymizer.health_check()
        logger.info("All services initialized successfully")
    except Exception as e:
        logger.error(f"Service initialization failed: {str(e)}")
        # Don't raise here to allow app to start even if containers aren't ready
    
    yield
    
    # Shutdown
    logger.info("Shutting down PII Detection POC application")
    try:
        await pii_detector.close()
        await anonymizer.close()
        logger.info("All services closed successfully")
    except Exception as e:
        logger.error(f"Error during shutdown: {str(e)}")

# FastAPI app initialization
app = FastAPI(
    title="PII Detection POC",
    description="Hybrid PII Detection and Anonymization using Azure AI + Presidio",
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan
)

class JobStatus(BaseModel):
    job_id: str
    status: str  # pending, processing, completed, failed
    message: str
    created_at: datetime
    completed_at: Optional[datetime] = None

class JobResult(BaseModel):
    job_id: str
    original_text: str
    anonymized_text: str
    detected_entities: list
    processing_time_seconds: float

@app.get("/")
async def root():
    """Serve the web UI"""
    html_path = Path("static/index.html")
    if html_path.exists():
        return HTMLResponse(content=html_path.read_text(encoding='utf-8'))
    return {
        "application": "PII Detection POC",
        "version": "1.0.0",
        "description": "Hybrid PII detection using Azure AI + Presidio"
    }

@app.get("/health")
async def health_check():
    """Health check endpoint"""
    try:
        # Check all service components
        pii_healthy = await pii_detector.health_check()
        presidio_healthy = await anonymizer.health_check()
        
        return {
            "status": "healthy",
            "timestamp": datetime.now().isoformat(),
            "services": {
                "pii_detection": "healthy" if pii_healthy else "unhealthy",
                "presidio": "healthy" if presidio_healthy else "unhealthy"
            }
        }
    except Exception as e:
        logger.error(f"Health check failed: {str(e)}")
        raise HTTPException(status_code=503, detail="Service unhealthy")

@app.post("/upload")
async def upload_document(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...)
):
    """
    Upload document for PII detection and anonymization
    
    Supported formats: PDF, TXT, DOCX
    """
    try:
        # Validate file type
        allowed_types = ['.pdf', '.txt', '.docx']
        file_extension = Path(file.filename).suffix.lower()
        
        if file_extension not in allowed_types:
            raise HTTPException(
                status_code=400, 
                detail=f"Unsupported file type. Allowed: {allowed_types}"
            )
        
        # Generate job ID
        job_id = str(uuid.uuid4())
        
        # Create job record
        job_storage[job_id] = {
            "job_id": job_id,
            "status": "pending",
            "message": "Document uploaded, processing queued",
            "created_at": datetime.now(),
            "filename": file.filename,
            "file_size": len(await file.read())
        }
        
        # Reset file pointer
        await file.seek(0)
        
        # Schedule background processing
        background_tasks.add_task(process_document, job_id, file)
        
        logger.info(f"Document uploaded: {file.filename} (Job ID: {job_id})")
        
        return {
            "job_id": job_id,
            "status": "accepted",
            "message": "Document uploaded successfully, processing started",
            "filename": file.filename
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Upload failed: {str(e)}")
        raise HTTPException(status_code=500, detail="Upload failed")

@app.get("/status/{job_id}")
async def get_job_status(job_id: str):
    """Get processing status for a job"""
    if job_id not in job_storage:
        raise HTTPException(status_code=404, detail="Job not found")
    
    job = job_storage[job_id]
    return JobStatus(**job)

@app.get("/result/{job_id}")
async def get_job_result(job_id: str):
    """Get processing result for a completed job"""
    if job_id not in job_storage:
        raise HTTPException(status_code=404, detail="Job not found")
    
    job = job_storage[job_id]
    
    if job["status"] != "completed":
        raise HTTPException(
            status_code=400, 
            detail=f"Job not completed. Current status: {job['status']}"
        )
    
    return JobResult(**job)

@app.get("/download/{job_id}")
async def download_anonymized(job_id: str):
    """Download the anonymized file for a completed job"""
    if job_id not in job_storage:
        raise HTTPException(status_code=404, detail="Job not found")
    
    job = job_storage[job_id]
    
    if job["status"] != "completed":
        raise HTTPException(status_code=400, detail="Job not completed yet")
    
    output_file = job.get("output_file")
    if not output_file or not Path(output_file).exists():
        raise HTTPException(status_code=404, detail="Output file not found")
    
    return FileResponse(
        path=output_file,
        filename=Path(output_file).name,
        media_type="text/plain"
    )

async def process_document(job_id: str, file: UploadFile):
    """
    Background task to process document for PII detection and anonymization
    """
    start_time = datetime.now()
    
    try:
        # Update job status
        job_storage[job_id]["status"] = "processing"
        job_storage[job_id]["message"] = "Extracting text from document"
        
        # Extract text from document
        logger.info(f"Processing document for job {job_id}")
        
        # Reset file pointer to ensure we read from the beginning
        await file.seek(0)
        text_content = await document_processor.extract_text(file)
        
        if not text_content.strip():
            raise ValueError("No text content found in document")
        
        # Normalize line endings for consistent offset handling with Azure AI
        text_content = text_content.replace('\r\n', '\n').replace('\r', '\n')
        
        logger.info(f"Extracted {len(text_content)} characters from {file.filename}")
        
        # Update status
        job_storage[job_id]["message"] = "Detecting PII entities"
        
        # Detect PII entities
        detected_entities = await pii_detector.detect_pii(text_content)
        logger.info(f"Detected {len(detected_entities)} PII entities for job {job_id}")
        
        # Update status
        job_storage[job_id]["message"] = "Anonymizing detected PII"
        
        # Anonymize text (using same normalized text so offsets match)
        anonymized_text = await anonymizer.anonymize_text(text_content, detected_entities)
        
        # Calculate processing time
        processing_time = (datetime.now() - start_time).total_seconds()
        
        # Save anonymized result to output/ folder
        original_name = Path(file.filename).stem
        original_ext = Path(file.filename).suffix
        output_filename = f"{original_name}_anonymized{original_ext if original_ext == '.txt' else '.txt'}"
        output_path = OUTPUT_DIR / output_filename
        with open(output_path, 'w', encoding='utf-8') as f:
            f.write(anonymized_text)
        logger.info(f"Anonymized result saved to {output_path}")
        
        # Update job with results
        job_storage[job_id].update({
            "status": "completed",
            "message": "Processing completed successfully",
            "completed_at": datetime.now(),
            "original_text": text_content[:1000] + "..." if len(text_content) > 1000 else text_content,  # Truncate for storage
            "anonymized_text": anonymized_text,
            "detected_entities": detected_entities,
            "processing_time_seconds": processing_time,
            "text_length": len(text_content),
            "entities_count": len(detected_entities),
            "output_file": str(output_path)
        })
        
        logger.info(f"Job {job_id} completed successfully in {processing_time:.2f}s")
        
    except HTTPException as e:
        # Handle FastAPI HTTP exceptions
        error_detail = e.detail if hasattr(e, 'detail') else str(e)
        job_storage[job_id].update({
            "status": "failed",
            "message": f"Processing failed: {error_detail}",
            "completed_at": datetime.now(),
            "error": error_detail,
            "error_type": "validation_error"
        })
        logger.error(f"Job {job_id} failed with HTTP error: {error_detail}")
        
    except Exception as e:
        # Handle other exceptions with more detailed error info
        error_msg = str(e)
        error_type = type(e).__name__
        
        # Provide helpful error messages for common issues
        if "No text content found in PDF" in error_msg:
            helpful_msg = "PDF processing failed - the file may contain images instead of text. Try using a text-based PDF or convert it to a .txt file."
        elif "Failed to extract text" in error_msg:
            helpful_msg = f"Document processing failed. {error_msg}"
        else:
            helpful_msg = error_msg
        
        job_storage[job_id].update({
            "status": "failed",
            "message": f"Processing failed: {helpful_msg}",
            "completed_at": datetime.now(),
            "error": error_msg,
            "error_type": error_type,
            "suggestions": "Try uploading a different file format (TXT, DOCX) or ensure PDF contains extractable text."
        })
        
        logger.error(f"Job {job_id} failed with {error_type}: {error_msg}")

if __name__ == "__main__":
    # Load configuration
    host = config.get("api.host", "0.0.0.0")
    port = config.get("api.port", 8000)
    
    # Start server
    uvicorn.run(
        "main:app",
        host=host,
        port=port,
        reload=True,
        log_level="info"
    )