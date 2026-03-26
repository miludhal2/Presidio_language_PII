"""
Configuration Manager for PII Detection POC

Handles configuration loading from YAML files and environment variables.
Follows Azure best practices for configuration management.
"""

import os
import yaml
from pathlib import Path
from typing import Any, Optional, Dict

class ConfigManager:
    """
    Configuration manager that loads settings from YAML files and environment variables.
    Environment variables take precedence over file configuration.
    """
    
    def __init__(self, config_file: str = "config/config.yaml"):
        self.config_file = Path(config_file)
        self._config: Dict[str, Any] = {}
        self._load_config()
    
    def _load_config(self):
        """Load configuration from YAML file and environment variables"""
        try:
            # Load from YAML file if exists
            if self.config_file.exists():
                with open(self.config_file, 'r', encoding='utf-8') as f:
                    self._config = yaml.safe_load(f) or {}
            
            # Override with environment variables
            self._load_environment_overrides()
            
        except Exception as e:
            print(f"Warning: Failed to load configuration: {e}")
            self._config = self._get_default_config()
    
    def _load_environment_overrides(self):
        """Load environment variable overrides"""
        env_mappings = {
            'AZURE_PII_ENDPOINT': 'azure_pii_detection.endpoint',
            'AZURE_PII_KEY': 'azure_pii_detection.api_key',
            'PRESIDIO_ANALYZER_URL': 'presidio.analyzer_url',
            'PRESIDIO_ANONYMIZER_URL': 'presidio.anonymizer_url',
            'API_HOST': 'api.host',
            'API_PORT': 'api.port',
            'LOG_LEVEL': 'logging.level'
        }
        
        for env_var, config_path in env_mappings.items():
            env_value = os.getenv(env_var)
            if env_value:
                self._set_nested_value(config_path, env_value)
    
    def _set_nested_value(self, path: str, value: Any):
        """Set nested configuration value using dot notation"""
        keys = path.split('.')
        config = self._config
        
        # Navigate to the parent dictionary
        for key in keys[:-1]:
            if key not in config:
                config[key] = {}
            config = config[key]
        
        # Set the final value
        config[keys[-1]] = value
    
    def _get_default_config(self) -> Dict[str, Any]:
        """Return default configuration"""
        return {
            'azure_pii_detection': {
                'endpoint': 'http://localhost:5000',
                'api_key': 'your-azure-api-key-here',
                'confidence_threshold': 0.7,
                'timeout_seconds': 30
            },
            'presidio': {
                'analyzer_url': 'http://localhost:3000',
                'anonymizer_url': 'http://localhost:3001',
                'timeout_seconds': 30
            },
            'api': {
                'host': '0.0.0.0',
                'port': 8000
            },
            'logging': {
                'level': 'INFO',
                'format': '%(asctime)s - %(name)s - %(levelname)s - %(message)s',
                'file': 'logs/app.log'
            },
            'storage': {
                'upload_dir': 'uploads',
                'results_dir': 'results',
                'max_file_size_mb': 100
            }
        }
    
    def get(self, key: str, default: Any = None) -> Any:
        """
        Get configuration value using dot notation
        
        Args:
            key: Configuration key in dot notation (e.g., 'azure_pii_detection.endpoint')
            default: Default value if key not found
            
        Returns:
            Configuration value or default
        """
        try:
            keys = key.split('.')
            value = self._config
            
            for k in keys:
                value = value[k]
            
            return value
            
        except (KeyError, TypeError):
            return default
    
    def set(self, key: str, value: Any):
        """
        Set configuration value using dot notation
        
        Args:
            key: Configuration key in dot notation
            value: Value to set
        """
        self._set_nested_value(key, value)
    
    def get_azure_pii_config(self) -> Dict[str, Any]:
        """Get Azure PII Detection configuration"""
        return self.get('azure_pii_detection', {})
    
    def get_presidio_config(self) -> Dict[str, Any]:
        """Get Presidio configuration"""
        return self.get('presidio', {})
    
    def get_api_config(self) -> Dict[str, Any]:
        """Get API configuration"""
        return self.get('api', {})
    
    def get_logging_config(self) -> Dict[str, Any]:
        """Get logging configuration"""
        return self.get('logging', {})
    
    def validate_config(self) -> list:
        """
        Validate configuration and return list of issues
        
        Returns:
            List of validation issues (empty if valid)
        """
        issues = []
        
        # Check Azure PII Detection configuration
        azure_config = self.get_azure_pii_config()
        if not azure_config.get('endpoint'):
            issues.append("Azure PII Detection endpoint not configured")
        if not azure_config.get('api_key') or azure_config.get('api_key') == 'your-azure-api-key-here':
            issues.append("Azure PII Detection API key not configured")
        
        # Check Presidio configuration
        presidio_config = self.get_presidio_config()
        if not presidio_config.get('analyzer_url'):
            issues.append("Presidio Analyzer URL not configured")
        if not presidio_config.get('anonymizer_url'):
            issues.append("Presidio Anonymizer URL not configured")
        
        return issues
    
    def to_dict(self) -> Dict[str, Any]:
        """Return configuration as dictionary"""
        return self._config.copy()
    
    def reload(self):
        """Reload configuration from file"""
        self._load_config()

# Global configuration instance
config_manager = ConfigManager()