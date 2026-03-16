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

class AIModelAzure51(AIModel):

    _PRICE_x_1000_PROMPTtokens:Decimal      = Decimal('0.00125')
    _PRICE_x_1000_COMPLETIONtokens:Decimal  = Decimal('0.010')      #0.01 for gpt5chat
    _PRICE_x_1000_REASONINGtokens:Decimal   = Decimal('0.0')         

    _IS_VISION_SUPPORTED:bool     = True
    _IS_AUDIO_SUPPORTED:bool      = False
    _IS_REASONING_SUPPORTED:bool  = True
    _HAS_REASONING_SUMMARY:bool   = True
    _REASONING_EFFORT: str        = rc.DEFAULT_REASONING_EFFORT
    
    #ONLY ONE OF THIS SHOULD BE TRUE AT A TIME
    _IS_CHAT_SUPPORTED:bool       = False  #can't use the chat if False. use completion instead.
    _IS_COMPLETION_SUPPORTED:bool = False  #if False, the model does not support completion API
    _IS_RESPONSE_SUPPORTED:bool   = True   #if False, the model does not support response API

    _MAX_TOTAL_TOKENS: int        = 400000
    _DEFAULT_RESPONSE_TOKENS: int = 8192
    _MAX_RESPONSE_TOKENS: int     = 128000      #max=128,000	and resp. 16,384 for the gpt5chat model
    _IS_TOP_P_SUPPORTED: bool     = False
    _IS_STOP_SUPPORTED: bool      = False
    _MAXTOKENPARAMETERNAME:str    = rc.OAI_NEW_MAX_TOKEN_NAME

    def __init__(self) -> None:
        if not AIModelAzure51.is_configured():
            raise ValueError("Model AIModelAzure51 is not configured. Missing environment variables: " + ", ".join(AIModelAzure51.get_missing_variables()))

        super().__init__()
        
        self._AZURE_KEY: str           = os.getenv("AZURE_GPT51_KEY")
        self._AZURE_ENDPOINT: str      = os.getenv("AZURE_GPT51_EP") 
        self._AZURE_DEPLOYMENT: str    = os.getenv("AZURE_GPT51_DEP")
        self._AZURE_API_VERSION: str   = os.getenv("AZURE_GPT51_VER")
        self._AZURE_MODEL_NAME:str     = os.getenv("AZURE_GPT51_MODEL")
        self._AZURE_REGISTRY_NAME: str = self._AZURE_MODEL_NAME
        self._MODEL_FRIENDLY_NAME: str = "Azure GPT-5.1"

        self._PROVIDER:str             = "azure"

        self._AZURE_GPT_URL:str        = self._AZURE_ENDPOINT + "/openai/deployments/" + self._AZURE_DEPLOYMENT + "/chat/completions?api-version=" + self._AZURE_API_VERSION  
        self._USERDEFINED_RESPONSE_TOKENS: int    = AIModelAzure51._DEFAULT_RESPONSE_TOKENS
        self._PROMPT_COST:Decimal                 = Decimal('0.0')
        self._RESPONSE_COST:Decimal               = Decimal('0.0')
        self._REASONING_COST:Decimal              = Decimal('0.0')

        self._azureopenaiclient                = AzureOpenAI(api_key=self._AZURE_KEY, api_version=self._AZURE_API_VERSION, azure_endpoint=self._AZURE_ENDPOINT)
        self._azureopenaiclient.api_type       = self._PROVIDER
        self._azureopenaiclient.api_key        = self._AZURE_KEY 
        self._azureopenaiclient.api_base       = self._AZURE_ENDPOINT
        self._azureopenaiclient.api_version    = self._AZURE_API_VERSION


    @classmethod
    def get_TEMPERATURE(cls) -> float:
        """
        Return the temperature value for the model
        New models may have a different temperature value than the default one (like 0.7 or 0.9)
        """
        return 1
    
    @classmethod
    def get_required_variables(cls) -> list[str]:
        return [
            "AZURE_GPT51_DEP",
            "AZURE_GPT51_EP",
            "AZURE_GPT51_KEY",
            "AZURE_GPT51_MODEL",
            "AZURE_GPT51_VER"
        ]


# Example usage:
if __name__ == '__main__':
    print("AIModelAzure51.py - not an executable file.")
    if not AIModelAzure51.is_configured():
        print("Model is not configured properly.")
        print("Required variables:", AIModelAzure51.get_required_variables())
    else:
        test:AIModelAzure51 = AIModelAzure51()
        print("model is: " + test.get_model_name())
        print(f"Is configured: {test.is_configured()}")

        conversation = [
            {"role": "system", "content": "You are a helpful assistant."},
            {"role": "user", "content": "What is the capital of France?"}
        ]
        answer = test.get_answer_from_messages(conversation)
        print("AI answer:", answer)
    
    print("that's all folks")
