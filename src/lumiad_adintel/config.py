"""
Configuration management for Lumiad Ad Intel.

This module provides centralized configuration loading from environment variables
for SearchAPI and Azure OpenAI services.
"""
import os
from functools import lru_cache
from typing import Optional

from dotenv import load_dotenv
from pydantic import BaseModel, Field


# Load .env file if present
load_dotenv()


class SearchAPIConfig(BaseModel):
    """Configuration for SearchAPI.io."""
    api_key: str = Field(default="", description="SearchAPI.io API key")
    
    @classmethod
    def from_env(cls) -> "SearchAPIConfig":
        """Load configuration from environment variables."""
        return cls(
            api_key=os.environ.get("SEARCHAPI_API_KEY", ""),
        )


class AzureOpenAIConfig(BaseModel):
    """Configuration for Azure OpenAI."""
    endpoint: str = Field(default="", description="Azure OpenAI endpoint URL")
    api_key: str = Field(default="", description="Azure OpenAI API key")
    api_version: str = Field(
        default="2024-02-15-preview", 
        description="Azure OpenAI API version"
    )
    deployment_tagger: str = Field(
        default="gpt-4o-mini",
        description="Deployment name for ad tagging (high-volume, cheaper model)"
    )
    deployment_summarizer: str = Field(
        default="gpt-5.1",
        description="Deployment name for brand insights & personalization (higher quality model)"
    )
    
    @classmethod
    def from_env(cls) -> "AzureOpenAIConfig":
        """Load configuration from environment variables."""
        return cls(
            endpoint=os.environ.get("AZURE_OPENAI_ENDPOINT", ""),
            api_key=os.environ.get("AZURE_OPENAI_API_KEY", ""),
            api_version=os.environ.get("AZURE_OPENAI_API_VERSION", "2024-02-15-preview"),
            deployment_tagger=os.environ.get("AZURE_OPENAI_DEPLOYMENT_TAGGER", "gpt-4o-mini"),
            deployment_summarizer=os.environ.get("AZURE_OPENAI_DEPLOYMENT_SUMMARIZER", "gpt-5.1"),
        )
    
    def is_configured(self) -> bool:
        """Check if Azure OpenAI is properly configured."""
        return bool(self.endpoint and self.api_key)


class AppConfig(BaseModel):
    """Main application configuration."""
    searchapi: SearchAPIConfig = Field(default_factory=SearchAPIConfig)
    azure_openai: AzureOpenAIConfig = Field(default_factory=AzureOpenAIConfig)
    
    # Tagging settings
    tagging_temperature: float = Field(
        default=0.2,
        description="Temperature for ad tagging LLM calls (low for consistency)"
    )
    summarizer_temperature: float = Field(
        default=0.5,
        description="Temperature for summarization LLM calls (slightly higher for creativity)"
    )
    
    # Rate limiting
    llm_request_delay_seconds: float = Field(
        default=0.5,
        description="Delay between LLM requests to avoid rate limiting"
    )
    
    @classmethod
    def from_env(cls) -> "AppConfig":
        """Load full configuration from environment variables."""
        return cls(
            searchapi=SearchAPIConfig.from_env(),
            azure_openai=AzureOpenAIConfig.from_env(),
            tagging_temperature=float(os.environ.get("TAGGING_TEMPERATURE", "0.2")),
            summarizer_temperature=float(os.environ.get("SUMMARIZER_TEMPERATURE", "0.5")),
            llm_request_delay_seconds=float(os.environ.get("LLM_REQUEST_DELAY", "0.5")),
        )


@lru_cache(maxsize=1)
def get_config() -> AppConfig:
    """
    Get the application configuration (cached).
    
    Returns:
        AppConfig instance loaded from environment variables
    """
    return AppConfig.from_env()


def require_azure_openai_config() -> AzureOpenAIConfig:
    """
    Get Azure OpenAI config, raising an error if not configured.
    
    Returns:
        AzureOpenAIConfig instance
        
    Raises:
        ValueError: If Azure OpenAI is not properly configured
    """
    config = get_config().azure_openai
    if not config.is_configured():
        raise ValueError(
            "Azure OpenAI is not configured. "
            "Please set AZURE_OPENAI_ENDPOINT and AZURE_OPENAI_API_KEY environment variables."
        )
    return config
