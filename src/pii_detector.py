"""
PII Detector Module for Azure AI PII Detection Container Integration

Handles integration with Azure AI PII Detection container running on-premises.
Implements secure communication and error handling with retry logic.
"""

import asyncio
import re
import httpx
import logging
from typing import List, Dict, Any, Optional
from datetime import datetime

try:
    from azure.identity import DefaultAzureCredential
    AZURE_IDENTITY_AVAILABLE = True
except ImportError:
    AZURE_IDENTITY_AVAILABLE = False

logger = logging.getLogger(__name__)

class PIIDetector:
    """
    PII Detector client for Azure AI PII Detection container.
    Handles communication with on-premises container and entity detection.
    """
    
    # Custom regex patterns for PII that Azure AI may miss
    CUSTOM_PATTERNS = [
        {
            "name": "KoreanPhoneNumber",
            "category": "PhoneNumber",
            "patterns": [
                r"01[016789]-\d{3,4}-\d{4}",
                r"01[016789]\d{3,4}\d{4}",
                r"02-\d{3,4}-\d{4}",
                r"0\d{1,2}-\d{3,4}-\d{4}",
            ]
        }
    ]
    
    def __init__(self, config):
        self.config = config
        self.azure_config = config.get_azure_pii_config()
        
        # Configuration - Use Azure cloud API instead of container for ARM64 compatibility
        self.endpoint = self.azure_config.get('azure_endpoint', 'https://odyssey-language.cognitiveservices.azure.com/')
        self.api_key = self.azure_config.get('api_key')
        self.confidence_threshold = self.azure_config.get('confidence_threshold', 0.85)
        self.timeout = self.azure_config.get('timeout_seconds', 30)
        
        # Categories to exclude (non-sensitive, cause false positives)
        self.exclude_categories = self.azure_config.get('exclude_categories', ['PersonType', 'Organization'])
        
        # Azure AD credential for token-based auth (used when key-based auth is disabled)
        self._credential = None
        self._token = None
        self._token_expiry = None
        
        # HTTP client will be created when needed
        self._client: Optional[httpx.AsyncClient] = None
    
    def _get_azure_ad_token(self) -> str:
        """Get Azure AD token using DefaultAzureCredential"""
        if not AZURE_IDENTITY_AVAILABLE:
            raise Exception("azure-identity package not installed. Run: pip install azure-identity")
        
        now = datetime.now()
        # Reuse token if still valid (with 5 min buffer)
        if self._token and self._token_expiry and (self._token_expiry - now).total_seconds() > 300:
            return self._token
        
        if self._credential is None:
            self._credential = DefaultAzureCredential()
        
        token = self._credential.get_token("https://cognitiveservices.azure.com/.default")
        self._token = token.token
        self._token_expiry = datetime.fromtimestamp(token.expires_on)
        logger.info("Acquired Azure AD token for Cognitive Services")
        return self._token
    
    async def _get_client(self) -> httpx.AsyncClient:
        """Get or create HTTP client with proper headers (Azure AD token or API key)"""
        # Always rebuild headers to refresh token if needed
        headers = {
            'Content-Type': 'application/json',
            'User-Agent': 'PII-Detection-POC/1.0'
        }
        
        # Try Azure AD token auth first, fall back to API key
        try:
            token = self._get_azure_ad_token()
            headers['Authorization'] = f'Bearer {token}'
            logger.debug("Using Azure AD token authentication")
        except Exception as e:
            logger.debug(f"Azure AD token auth not available ({e}), trying API key")
            if self.api_key:
                headers['Ocp-Apim-Subscription-Key'] = self.api_key
            else:
                raise Exception("No authentication method available. Configure API key or sign in with Azure CLI/VS Code.")
        
        if self._client is None or self._client.is_closed:
            self._client = httpx.AsyncClient(
                headers=headers,
                timeout=self.timeout
            )
        else:
            self._client.headers.update(headers)
        
        return self._client
    
    async def health_check(self) -> bool:
        """
        Check if PII Detection service is healthy
        For Azure cloud API, we'll test with a minimal PII detection request
        
        Returns:
            True if service is healthy, False otherwise
        """
        try:
            client = await self._get_client()
            
            # For Azure cloud API, test with a minimal PII detection request
            test_url = f"{self.endpoint.rstrip('/')}/language/:analyze-text?api-version=2023-04-01"
            
            test_payload = {
                "kind": "PiiEntityRecognition",
                "parameters": {
                    "modelVersion": "latest"
                },
                "analysisInput": {
                    "documents": [
                        {
                            "id": "health_check",
                            "language": "en",
                            "text": "test"
                        }
                    ]
                }
            }
            
            response = await client.post(test_url, json=test_payload)
            if response.status_code == 200:
                logger.info("Azure PII Detection cloud API is healthy")
                return True
            else:
                logger.warning(f"PII Detection service returned status {response.status_code}")
                return False
                    
        except httpx.RequestError as e:
            logger.error(f"PII Detection service health check failed: {str(e)}")
            return False
        except Exception as e:
            logger.error(f"Unexpected error during health check: {str(e)}")
            return False
    
    def _detect_custom_patterns(self, text: str) -> List[Dict[str, Any]]:
        """Detect PII using custom regex patterns for formats Azure AI misses."""
        entities = []
        for pattern_group in self.CUSTOM_PATTERNS:
            for pattern in pattern_group["patterns"]:
                for match in re.finditer(pattern, text):
                    entities.append({
                        "text": match.group(),
                        "category": pattern_group["category"],
                        "subcategory": None,
                        "confidence_score": 0.85,
                        "offset": match.start(),
                        "length": len(match.group())
                    })
                    logger.info(f"Custom regex matched: {pattern_group['name']} -> '{match.group()}' at offset {match.start()}")
        return entities
    
    async def detect_pii(self, text: str, language: str = "en") -> List[Dict[str, Any]]:
        """
        Detect PII entities in text using Azure AI PII Detection
        
        Args:
            text: Text content to analyze
            language: Language code (default: "en")
            
        Returns:
            List of detected PII entities with metadata
            
        Raises:
            Exception: If PII detection fails
        """
        try:
            # Normalize line endings to \n — Azure AI API uses \n-based offsets
            normalized_text = text.replace('\r\n', '\n').replace('\r', '\n')
            
            logger.info(f"Detecting PII in text ({len(normalized_text)} characters)")
            
            # Prepare request payload
            payload = {
                "kind": "PiiEntityRecognition",
                "parameters": {
                    "modelVersion": "latest"
                },
                "analysisInput": {
                    "documents": [
                        {
                            "id": "1",
                            "language": language,
                            "text": normalized_text
                        }
                    ]
                }
            }
            
            # Send request to Azure AI Language service
            client = await self._get_client()
            detection_url = f"{self.endpoint.rstrip('/')}/language/:analyze-text?api-version=2023-04-01"
            
            response = await client.post(detection_url, json=payload)
            if response.status_code != 200:
                error_text = response.text
                raise Exception(f"PII Detection API returned {response.status_code}: {error_text}")
            
            result = response.json()
            
            # Extract entities from response (validate against normalized text)
            entities = self._extract_entities(result, normalized_text)
            
            # Filter by confidence threshold and excluded categories
            filtered_entities = [
                entity for entity in entities
                if entity.get('confidence_score', 0) >= self.confidence_threshold
                and entity.get('category') not in self.exclude_categories
            ]
            
            # Apply custom regex patterns to catch PII that Azure AI misses
            custom_entities = self._detect_custom_patterns(normalized_text)
            seen_offsets = set()
            for e in filtered_entities:
                seen_offsets.add(f"{e['offset']}:{e['length']}")
            
            for entity in custom_entities:
                offset_key = f"{entity['offset']}:{entity['length']}"
                if offset_key not in seen_offsets:
                    # Check no overlap with existing entities
                    overlaps = False
                    for existing in filtered_entities:
                        ex_start = existing['offset']
                        ex_end = ex_start + existing['length']
                        new_start = entity['offset']
                        new_end = new_start + entity['length']
                        if new_start < ex_end and new_end > ex_start:
                            overlaps = True
                            break
                    if not overlaps:
                        seen_offsets.add(offset_key)
                        filtered_entities.append(entity)
            
            logger.info(f"Detected {len(filtered_entities)} PII entities (including custom patterns)")
            return filtered_entities
                
        except Exception as e:
            logger.error(f"PII detection failed: {str(e)}")
            raise Exception(f"PII detection failed: {str(e)}")
    
    def _extract_entities(self, api_response: Dict[str, Any], original_text: str) -> List[Dict[str, Any]]:
        """
        Extract and normalize entities from Azure AI API response
        
        Args:
            api_response: Raw API response
            original_text: Original text for validation
            
        Returns:
            List of normalized entity dictionaries
        """
        entities = []
        
        try:
            # Navigate the response structure for Azure AI Language API
            if "results" in api_response and "documents" in api_response["results"]:
                documents = api_response["results"]["documents"]
                
                for doc in documents:
                    if "entities" in doc:
                        for entity in doc["entities"]:
                            # Extract entity information
                            entity_info = {
                                "text": entity.get("text", ""),
                                "category": entity.get("category", "Unknown"),
                                "subcategory": entity.get("subcategory"),
                                "confidence_score": entity.get("confidenceScore", 0.0),
                                "offset": entity.get("offset", 0),
                                "length": entity.get("length", 0)
                            }
                            
                            # Validate entity against original text
                            if self._validate_entity(entity_info, original_text):
                                entities.append(entity_info)
                            else:
                                logger.warning(f"Invalid entity detected: {entity_info}")
            
            # Also check for direct documents array (new API format)
            elif "documents" in api_response:
                documents = api_response["documents"]
                
                for doc in documents:
                    if "entities" in doc:
                        for entity in doc["entities"]:
                            # Extract entity information
                            entity_info = {
                                "text": entity.get("text", ""),
                                "category": entity.get("category", "Unknown"),
                                "subcategory": entity.get("subcategory"),
                                "confidence_score": entity.get("confidenceScore", 0.0),
                                "offset": entity.get("offset", 0),
                                "length": entity.get("length", 0)
                            }
                            
                            # Validate entity against original text
                            if self._validate_entity(entity_info, original_text):
                                entities.append(entity_info)
                            else:
                                logger.warning(f"Invalid entity detected: {entity_info}")
            
            return entities
            
        except Exception as e:
            logger.error(f"Failed to extract entities from response: {str(e)}")
            return []
    
    def _validate_entity(self, entity: Dict[str, Any], original_text: str) -> bool:
        """
        Validate entity against original text
        
        Args:
            entity: Entity information
            original_text: Original text
            
        Returns:
            True if entity is valid, False otherwise
        """
        try:
            offset = entity.get("offset", 0)
            length = entity.get("length", 0)
            entity_text = entity.get("text", "")
            
            # Check if offset and length are valid
            if offset < 0 or length <= 0 or offset + length > len(original_text):
                return False
            
            # Check if extracted text matches
            extracted_text = original_text[offset:offset + length]
            if extracted_text != entity_text:
                logger.warning(f"Entity text mismatch: expected '{entity_text}', got '{extracted_text}'")
                return False
            
            return True
            
        except Exception as e:
            logger.error(f"Entity validation failed: {str(e)}")
            return False
    
    async def close(self):
        """Close HTTP client"""
        if self._client and not self._client.is_closed:
            await self._client.aclose()
    
    def get_supported_categories(self) -> List[str]:
        """
        Get list of supported PII categories
        
        Returns:
            List of supported PII category names
        """
        return [
            "Person",
            "PersonType", 
            "PhoneNumber",
            "Email",
            "URL",
            "IPAddress",
            "DateTime",
            "Quantity",
            "Organization",
            "Address",
            "CreditCardNumber",
            "USSocialSecurityNumber",
            "UKNationalInsuranceNumber",
            "UKNationalHealthNumber",
            "USBankAccountNumber",
            "USDriversLicenseNumber",
            "USPassportNumber",
            "InternationalBankingAccountNumber"
        ]