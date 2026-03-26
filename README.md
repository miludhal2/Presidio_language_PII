# PII Detection POC - Azure AI + Presidio

## Overview
This is a **Proof of Concept (POC)** demonstrating a hybrid approach for PII detection and anonymization using:
- Azure AI Language Service (cloud-based PII detection)
- Microsoft Presidio (local anonymization containers)
- FastAPI for REST endpoints

## 🚀 Quick Start

1. **Deploy the application:**
   ```powershell
   .\deploy.ps1
   ```

2. **Start the application:**
   ```powershell
   .\start.ps1
   ```

3. **Access the API documentation:**
   Open http://localhost:8000/docs in your browser

## POC Objectives
🎯 **Primary Goal**: Validate the technical feasibility of hybrid PII detection and anonymization workflow

### What This POC Demonstrates
- ✅ Azure AI Language Service integration for PII detection
- ✅ Local Microsoft Presidio containers for anonymization
- ✅ Document processing pipeline (PDF, TXT, DOCX files)
- ✅ REST API for document submission and result retrieval
- ✅ Hybrid architecture (cloud detection + local anonymization)

## Architecture (POC)
```
[Document Upload] → [Text Extraction] → [Azure AI PII Detection] → [Presidio Anonymization] → [Anonymized Output]
```

## Technology Stack
- **Backend**: Python 3.12 + FastAPI
- **Containers**: Hyper-V (Windows)
- **PII Detection**: Azure AI PII Detection Container
- **Anonymization**: Microsoft Presidio
- **Storage**: Local file system
- **Configuration**: YAML files

## Prerequisites
- Windows 10/11 Pro or Windows Server with Hyper-V enabled
- Python 3.12+
- Docker Desktop or Windows Container Host
- PowerShell 5.1+

## Quick Start

### 1. Environment Setup
```powershell
# Enable Hyper-V (if not already enabled)
Enable-WindowsOptionalFeature -Online -FeatureName Microsoft-Hyper-V -All

# Clone the repository
git clone <repository-url>
cd Presidio

# Install Python dependencies
pip install -r requirements.txt
```

### 2. Deploy Containers
```powershell
# Run the container deployment script
.\scripts\deploy-containers.ps1
```

### 3. Configure Application
```yaml
# Edit config/config.yaml
azure_pii_detection:
  endpoint: "http://localhost:5000"
  confidence_threshold: 0.7

presidio:
  analyzer_url: "http://localhost:3000"
  anonymizer_url: "http://localhost:3001"
```

### 4. Start the Application
```bash
# Start the FastAPI server
uvicorn main:app --host 0.0.0.0 --port 8000
```

### 5. Test the POC
```bash
# Upload a test document
curl -X POST "http://localhost:8000/upload" -F "file=@sample_docs/test_document.pdf"

# Check processing status
curl "http://localhost:8000/status/{job_id}"

# Retrieve anonymized result
curl "http://localhost:8000/result/{job_id}"
```

## API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/upload` | Upload document for PII processing |
| GET | `/status/{job_id}` | Check processing status |
| GET | `/result/{job_id}` | Retrieve anonymized result |
| GET | `/health` | Health check endpoint |

## Sample Test Cases

### Test Case 1: Text File with PII
```
Input: "Contact John Doe at john.doe@email.com or call 555-123-4567"
Expected Output: "Contact [PERSON] at [EMAIL_ADDRESS] or call [PHONE_NUMBER]"
```

### Test Case 2: PDF Document
- Upload: `sample_docs/resume_with_pii.pdf`
- Expected: SSN, email, phone numbers anonymized

## Project Structure
```
Presidio/
├── README.md                 # This file
├── development_prompt.md     # GitHub Copilot prompt
├── main.py                   # FastAPI application
├── config/
│   └── config.yaml          # Configuration file
├── scripts/
│   └── deploy-containers.ps1 # Container deployment script
├── sample_docs/             # Test documents
├── src/
│   ├── pii_detector.py      # Azure AI PII integration
│   ├── anonymizer.py        # Presidio integration
│   └── document_processor.py # Document handling
└── tests/                   # Basic tests
```

## Known Limitations (POC)
- 🔸 Single document processing only
- 🔸 No authentication/authorization
- 🔸 Basic error handling
- 🔸 File-based storage only
- 🔸 English language support only
- 🔸 No performance optimization
- 🔸 Limited document formats (PDF, TXT)

## Success Criteria Checklist
- [ ] Azure AI PII Detection container deployed and accessible
- [ ] Presidio containers running successfully
- [ ] FastAPI application starts without errors
- [ ] Can upload and process test documents
- [ ] PII entities are correctly detected
- [ ] Detected PII is properly anonymized
- [ ] Anonymized results are retrievable via API
- [ ] All processing happens on-premises

## Troubleshooting

### Common Issues
1. **Container deployment fails**
   - Ensure Hyper-V is enabled
   - Check Docker/Container Host status
   - Verify network connectivity

2. **PII detection not working**
   - Check Azure AI container endpoint
   - Verify container health status
   - Review application logs

3. **Presidio service unavailable**
   - Ensure Presidio containers are running
   - Check service endpoints in config
   - Verify container networking

## Next Steps (Post-POC)
After successful POC validation, consider:
- Authentication and authorization
- Database integration for audit trails
- Performance optimization
- Multi-language support
- Advanced anonymization policies
- Horizontal scaling capabilities
- Production-grade error handling
- Comprehensive monitoring and logging

## Documentation Links
- [Azure AI PII Detection Documentation](https://docs.microsoft.com/azure/ai-services/language-service/pii-detection/)
- [Microsoft Presidio Documentation](https://microsoft.github.io/presidio/)
- [Hyper-V Container Documentation](https://docs.microsoft.com/virtualization/windowscontainers/)

## Support
For POC-related questions or issues:
1. Check the troubleshooting section above
2. Review application logs in `logs/` directory
3. Validate container status using provided scripts

---

**Note**: This is a POC for demonstration purposes. Do not use in production without implementing proper security, authentication, and compliance measures.