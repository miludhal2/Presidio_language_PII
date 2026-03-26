"""
PII Anonymizer Module using Microsoft Presidio

Handles integration with Microsoft Presidio Analyzer and Anonymizer services.
Implements secure anonymization with configurable policies and error handling.
"""

import asyncio
import httpx
import logging
from typing import List, Dict, Any, Optional

logger = logging.getLogger(__name__)

class PIIAnonymizer:
    """
    PII Anonymizer client for Microsoft Presidio services.
    Handles communication with Presidio Analyzer and Anonymizer containers.
    """
    
    def __init__(self, config):
        self.config = config
        self.presidio_config = config.get_presidio_config()
        
        # Configuration
        self.analyzer_url = self.presidio_config.get('analyzer_url', 'http://localhost:3000')
        self.anonymizer_url = self.presidio_config.get('anonymizer_url', 'http://localhost:3001')
        self.timeout = self.presidio_config.get('timeout_seconds', 30)
        
        # Default anonymization operators
        self.default_operators = {
            "DEFAULT": {"type": "replace", "new_value": "[REDACTED]"},
            "PHONE_NUMBER": {"type": "replace", "new_value": "[PHONE_NUMBER]"},
            "EMAIL_ADDRESS": {"type": "replace", "new_value": "[EMAIL_ADDRESS]"},
            "PERSON": {"type": "replace", "new_value": "[PERSON]"},
            "ORGANIZATION": {"type": "replace", "new_value": "[ORGANIZATION]"},
            "LOCATION": {"type": "replace", "new_value": "[LOCATION]"},
            "DATE_TIME": {"type": "replace", "new_value": "[DATE_TIME]"},
            "CREDIT_CARD": {"type": "replace", "new_value": "[CREDIT_CARD]"},
            "US_SSN": {"type": "replace", "new_value": "[SSN]"},
            "IP_ADDRESS": {"type": "replace", "new_value": "[IP_ADDRESS]"},
            "URL": {"type": "replace", "new_value": "[URL]"}
        }
        
        # HTTP client will be created when needed
        self._client: Optional[httpx.AsyncClient] = None
    
    async def _get_client(self) -> httpx.AsyncClient:
        """Get or create HTTP client"""
        if self._client is None or self._client.is_closed:
            headers = {
                'Content-Type': 'application/json',
                'User-Agent': 'PII-Anonymizer-POC/1.0'
            }
            
            self._client = httpx.AsyncClient(
                headers=headers,
                timeout=self.timeout
            )
        
        return self._client
    
    async def health_check(self) -> bool:
        """
        Check if Presidio services are healthy
        
        Returns:
            True if both services are healthy, False otherwise
        """
        try:
            client = await self._get_client()
            
            # Check Analyzer service
            analyzer_healthy = await self._check_service_health(
                client, 
                f"{self.analyzer_url}/health"
            )
            
            # Check Anonymizer service
            anonymizer_healthy = await self._check_service_health(
                client, 
                f"{self.anonymizer_url}/health"
            )
            
            is_healthy = analyzer_healthy and anonymizer_healthy
            
            if is_healthy:
                logger.info("Presidio services are healthy")
            else:
                logger.warning("One or more Presidio services are unhealthy")
            
            return is_healthy
            
        except Exception as e:
            logger.error(f"Presidio health check failed: {str(e)}")
            return False
    
    async def _check_service_health(self, client: httpx.AsyncClient, url: str) -> bool:
        """Check health of individual service"""
        try:
            response = await client.get(url)
            return response.status_code == 200
        except Exception as e:
            logger.error(f"Health check failed for {url}: {str(e)}")
            return False
    
    async def anonymize_text(self, text: str, detected_entities: List[Dict[str, Any]]) -> str:
        """
        Anonymize text using detected PII entities
        
        Args:
            text: Original text content
            detected_entities: List of detected PII entities from Azure AI
            
        Returns:
            Anonymized text with PII replaced
            
        Raises:
            Exception: If anonymization fails
        """
        try:
            logger.info(f"Anonymizing text with {len(detected_entities)} detected entities")
            
            # Convert Azure AI entities to Presidio format
            presidio_entities = self._convert_entities_to_presidio(detected_entities)
            
            # If no entities to anonymize, return original text
            if not presidio_entities:
                logger.info("No entities to anonymize")
                return text
            
            # Use Presidio Anonymizer
            anonymized_text = await self._anonymize_with_presidio(text, presidio_entities)
            
            logger.info(f"Text anonymized successfully ({len(anonymized_text)} characters)")
            return anonymized_text
            
        except Exception as e:
            logger.error(f"Text anonymization failed: {str(e)}")
            raise Exception(f"Anonymization failed: {str(e)}")
    
    def _convert_entities_to_presidio(self, azure_entities: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Convert Azure AI PII entities to Presidio format
        
        Args:
            azure_entities: Entities from Azure AI PII Detection
            
        Returns:
            List of entities in Presidio format
        """
        presidio_entities = []
        
        # Mapping from Azure AI categories to Presidio entity types
        category_mapping = {
            "Person": "PERSON",
            "PersonType": "PERSON", 
            "PhoneNumber": "PHONE_NUMBER",
            "Email": "EMAIL_ADDRESS",
            "URL": "URL",
            "IPAddress": "IP_ADDRESS",
            "DateTime": "DATE_TIME",
            "Organization": "ORGANIZATION",
            "Address": "LOCATION",
            "CreditCardNumber": "CREDIT_CARD",
            "USSocialSecurityNumber": "US_SSN",
            "UKNationalInsuranceNumber": "UK_NHS",
            "UKNationalHealthNumber": "UK_NHS",
            "USBankAccountNumber": "US_BANK_NUMBER",
            "USDriversLicenseNumber": "US_DRIVER_LICENSE",
            "USPassportNumber": "US_PASSPORT"
        }
        
        for entity in azure_entities:
            # Map category
            azure_category = entity.get("category", "Unknown")
            presidio_type = category_mapping.get(azure_category, "PERSON")
            
            # Create Presidio entity
            presidio_entity = {
                "entity_type": presidio_type,
                "start": entity.get("offset", 0),
                "end": entity.get("offset", 0) + entity.get("length", 0),
                "score": entity.get("confidence_score", 0.0)
            }
            
            presidio_entities.append(presidio_entity)
        
        return presidio_entities
    
    async def _anonymize_with_presidio(self, text: str, entities: List[Dict[str, Any]]) -> str:
        """
        Anonymize text using Presidio Anonymizer service
        
        Args:
            text: Original text
            entities: Entities in Presidio format
            
        Returns:
            Anonymized text
        """
        try:
            # Prepare anonymization request
            payload = {
                "text": text,
                "analyzer_results": entities,
                "operators": self.default_operators
            }
            
            client = await self._get_client()
            anonymize_url = f"{self.anonymizer_url}/anonymize"
            
            response = await client.post(anonymize_url, json=payload)
            if response.status_code != 200:
                error_text = response.text
                raise Exception(f"Presidio Anonymizer returned {response.status_code}: {error_text}")
            
            result = response.json()
            
            # Extract anonymized text
            if "text" in result:
                return result["text"]
            else:
                raise Exception("Invalid response format from Presidio Anonymizer")
                    
        except httpx.RequestError as e:
            logger.error(f"HTTP error during anonymization: {str(e)}")
            raise Exception(f"Communication error with Presidio: {str(e)}")
        except Exception as e:
            logger.error(f"Presidio anonymization failed: {str(e)}")
            raise
    
    def configure_anonymization_policy(self, entity_type: str, operator_config: Dict[str, Any]):
        """
        Configure anonymization policy for specific entity type
        
        Args:
            entity_type: PII entity type (e.g., "PERSON", "PHONE_NUMBER")
            operator_config: Anonymization operator configuration
        """
        self.default_operators[entity_type] = operator_config
        logger.info(f"Updated anonymization policy for {entity_type}")
    
    def get_anonymization_policies(self) -> Dict[str, Dict[str, Any]]:
        """
        Get current anonymization policies
        
        Returns:
            Dictionary of entity types and their anonymization operators
        """
        return self.default_operators.copy()
    
    async def analyze_with_presidio(self, text: str, language: str = "en") -> List[Dict[str, Any]]:
        """
        Analyze text using Presidio Analyzer (alternative to Azure AI)
        
        Args:
            text: Text to analyze
            language: Language code
            
        Returns:
            List of detected entities
        """
        try:
            payload = {
                "text": text,
                "language": language
            }
            
            client = await self._get_client()
            analyze_url = f"{self.analyzer_url}/analyze"
            
            response = await client.post(analyze_url, json=payload)
            if response.status_code != 200:
                error_text = response.text
                raise Exception(f"Presidio Analyzer returned {response.status_code}: {error_text}")
            
            entities = response.json()
            logger.info(f"Presidio Analyzer detected {len(entities)} entities")
            return entities
                
        except Exception as e:
            logger.error(f"Presidio analysis failed: {str(e)}")
            raise Exception(f"Presidio analysis failed: {str(e)}")
    
    async def close(self):
        """Close HTTP client"""
        if self._client and not self._client.is_closed:
            await self._client.aclose()
    
    def get_supported_operators(self) -> List[str]:
        """
        Get list of supported anonymization operators
        
        Returns:
            List of operator types
        """
        return ["replace", "redact", "hash", "mask", "encrypt"]