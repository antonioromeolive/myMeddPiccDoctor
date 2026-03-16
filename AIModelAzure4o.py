# ---------------------------------------------------------------------------
# MIT License - Copyright (c) 2026 Antonio Romeo
# Author:  Antonio Romeo
# Version: 1.0
# Date:    2026-03-14
# ---------------------------------------------------------------------------
import os
from decimal import Decimal
from openai import AzureOpenAI
from AIModel import AIModel
import rom_const as rc

class AIModelAzure4o(AIModel):

    _PRICE_x_1000_PROMPTtokens:Decimal      = Decimal('0.0025')
    _PRICE_x_1000_COMPLETIONtokens:Decimal  = Decimal('0.0100')
    _PRICE_x_1000_REASONINGtokens:Decimal   = Decimal('0.0')

    _IS_VISION_SUPPORTED:bool     = True
    _IS_AUDIO_SUPPORTED:bool      = False
    _IS_REASONING_SUPPORTED:bool  = False
    _HAS_REASONING_SUMMARY:bool   = False
    _REASONING_EFFORT        = rc.DEFAULT_REASONING_EFFORT

    _MAX_TOTAL_TOKENS: int        = 128000
    _DEFAULT_RESPONSE_TOKENS: int = 4096
    _MAX_RESPONSE_TOKENS: int     = 16384

    def __init__(self) -> None:
        if not AIModelAzure4o.is_configured():
            raise ValueError("Model AIModelAzure4o is not configured. Missing environment variables: " + ", ".join(AIModelAzure4o.get_missing_variables()))

        super().__init__()
        
        self._AZURE_KEY: str           = os.getenv("AZURE_GPT4O_KEY")
        self._AZURE_ENDPOINT: str      = os.getenv("AZURE_GPT4O_EP") 
        self._AZURE_DEPLOYMENT: str    = os.getenv("AZURE_GPT4O_DEP")
        self._AZURE_API_VERSION: str   = os.getenv("AZURE_GPT4O_VER")
        self._AZURE_MODEL_NAME:str     = os.getenv("AZURE_GPT4O_MODEL")
        self._AZURE_REGISTRY_NAME: str = self._AZURE_MODEL_NAME
        self._MODEL_FRIENDLY_NAME: str = "Azure GPT-4o"
        self._PROVIDER:str             = "azure"

        self._AZURE_GPT_URL:str        = self._AZURE_ENDPOINT + "/openai/deployments/" + self._AZURE_DEPLOYMENT + "/chat/completions?api-version=" + self._AZURE_API_VERSION  
        self._USERDEFINED_RESPONSE_TOKENS: int    = AIModelAzure4o._DEFAULT_RESPONSE_TOKENS
        self._PROMPT_COST:Decimal                 = Decimal('0.0')
        self._RESPONSE_COST:Decimal               = Decimal('0.0')
        self._REASONING_COST:Decimal              = Decimal('0.0')

        self._azureopenaiclient                = AzureOpenAI(api_key=self._AZURE_KEY, api_version=self._AZURE_API_VERSION, azure_endpoint=self._AZURE_ENDPOINT)
        self._azureopenaiclient.api_type       = self._PROVIDER
        self._azureopenaiclient.api_key        = self._AZURE_KEY 
        self._azureopenaiclient.api_base       = self._AZURE_ENDPOINT
        self._azureopenaiclient.api_version    = self._AZURE_API_VERSION


    @classmethod
    def get_required_variables(cls) -> list[str]:
        return [
            "AZURE_GPT4O_DEP",
            "AZURE_GPT4O_EP",
            "AZURE_GPT4O_KEY",
            "AZURE_GPT4O_MODEL",
            "AZURE_GPT4O_VER"
        ]

    
    # Example usage:
if __name__ == '__main__':
    print("AIModelAzure4o.py - not an executable file.")
    if not AIModelAzure4o.is_configured():
        print("Model is not configured properly.")
        print("Required variables:", AIModelAzure4o.get_required_variables())
    else:
        test:AIModelAzure4o = AIModelAzure4o()
        print("model is: " + test.get_model_name())
        print(f"Is configured: {test.is_configured()}")

        conversation = [
            {"role": "system", "content": "You are a helpful assistant."},
            {"role": "user", "content": "What is the capital of France?"}
        ]
        answer = test.get_answer_from_messages(conversation)
        print("AI answer:", answer)
    
    
    print("that's all folks")
