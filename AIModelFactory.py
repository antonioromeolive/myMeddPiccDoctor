# ---------------------------------------------------------------------------
# MIT License - Copyright (c) 2026 Antonio Romeo
# Author:  Antonio Romeo
# Version: 1.0
# Date:    2026-03-14
# ---------------------------------------------------------------------------
"""
Factory class to create instances of AIModel subclasses based on model name and provider.
"""
#import rom_util as ru
import rom_const as rc

from AIModel import AIModel
from AIModelAzure4o import AIModelAzure4o
from AIModelAzure5 import AIModelAzure5 
from AIModelAzure51 import AIModelAzure51 
from AIModelAzure54 import AIModelAzure54 
from rom_exceptions import ModelNotSupported
from rom_exceptions import ProviderNotSupported
from rom_exceptions import ModelNotConfigured

class Model_Fake(AIModel):
    def speak(self):
        return "I am a fake model!"
    
    def identify(self):
        return "This is a fake model."

# Factory with a nested registry and additional methods.
class AIModelFactory:

    # Nested registry mapping providers to their supported AI models.
    _registry = {
        "azure": {
            "gpt-4o": AIModelAzure4o, 
            "gpt-5":AIModelAzure5,
            "gpt-5.1":AIModelAzure51,
            "gpt-5.4":AIModelAzure54
        }
    }

    @classmethod
    def create(cls, model_name: str = rc.GPT_MODELSIZE_DEFAULT, model_provider: str = rc.AZURE_MODEL_PROVIDER) -> AIModel:
        """
        Create a model instance.
        """
        model_class: AIModel = None
        model_instance: AIModel = None

        #check if the provider exists in the registry:
        if model_provider.lower() not in cls._registry:
            raise ProviderNotSupported(model_provider, f"Provider '{model_provider}' is not supported.")

        #check if model is in the registry for the provider
        if model_name.lower() not in cls._registry[model_provider.lower()]:
            raise ModelNotSupported(model_name, f"Model '{model_name}' is not supported for provider '{model_provider}'.")

        # Normalize the provider and model names to lowercase
        try:
            model_class = cls._registry[model_provider.lower()][model_name.lower()]
            
            # Verifica se il modello è configurato
            if not model_class.is_configured():
                raise ModelNotConfigured(model_name, model_provider, f"The model '{model_name}' for provider '{model_provider}' is not configured properly.")
            
            # Istanzia il modello
            model_instance = model_class()
        except KeyError as exc:
            raise ValueError(f"Unsupported provider or model: {model_provider}, {model_name}") from exc

        return model_instance

    @classmethod
    def get_model(cls, model_name: str = rc.GPT_MODELSIZE_DEFAULT, model_provider: str = rc.AZURE_MODEL_PROVIDER) -> AIModel:
        return cls.create(model_name, model_provider)


    @classmethod
    def supported_providers_list(cls) -> list[str]:
        """
        Returns a list of supported AI Providers.
        """
        return list(cls._registry.keys())

    @classmethod
    def supported_models_list(cls, the_provider:str=rc.AZURE_MODEL_PROVIDER) -> list[str]:
        """
        Returns a list of supported model types for a given provider.
        if the_provider is not provide default to "azure"
        if the_provider is None or "" then return a list of ALL models for ALL Providers.
        """
        result: list[str]   = []

        if the_provider is None or the_provider.strip() == "":
            for provider, models in cls._registry.items():
                for model_name in models:
                    result.append(model_name)
        elif the_provider.lower() in cls._registry:
            for model_name in cls._registry[the_provider.lower()]:
                result.append(model_name)
        else:
            pass
       
        return result
    
    @classmethod
    def is_supported(cls, the_provider:str, model: str) -> bool:
        """
        Checks if the given provider and model are supported.
        """
        return the_provider.lower() in cls._registry and model.lower() in cls._registry[the_provider.lower()]
    
    @classmethod
    def is_supported_provider(cls, the_provider: str) -> bool:
        """
        Checks if the given provider is supported.
        """
        return the_provider.lower() in cls._registry
    
    @classmethod
    def providers_for_model(cls, model: str) -> list:
        """
        Returns a list of providers that support the given model.
        """
        providers = []
        for the_provider, models in cls._registry.items():
            if model.lower() in models:
                providers.append(the_provider)
        return providers


    @classmethod
    def is_model_configured(cls, model: str, the_provider: str=rc.AZURE_MODEL_PROVIDER) -> bool:
        """
        Checks if the given model is configured for the specified provider 
        """
        conf_model_list = cls.configured_model_list(the_provider)
        result = model in conf_model_list
        return result

    @classmethod
    def configured_model_list(cls, the_provider:str = rc.AZURE_MODEL_PROVIDER) -> list[str]:
        
        result: list[str] = []

        if the_provider.lower() in cls._registry:
            for model_name in cls._registry[the_provider.lower()]:
                if cls._registry[the_provider.lower()][model_name].is_configured():
                    result.append(model_name)

        return result
    
    
    @classmethod
    def get_a_random_configured_model_name(cls, the_provider:str = rc.AZURE_MODEL_PROVIDER) -> str:
        """
        Returns a random configured model for the specified provider.
        """
        import random
        random_model_name:str        = ""
        configured_models: list[str] = cls.configured_model_list(the_provider)
        if configured_models:
            random_model_name = random.choice(configured_models)
        else:
            raise ModelNotConfigured(random_model_name, the_provider, f"No configured models found for provider: {the_provider}")
        return random_model_name
    
    
    @classmethod
    def get_model_environment_variables(cls, the_model:str = rc.ALL_MODELS, the_provider:str = rc.ALL_PROVIDERS) ->list[str]:
        """
        Returns a list of supported environment variables for the specified model size.
        """
        result: list[str] = []
        for provider, models in cls._registry.items():
            for model_name, model_class in models.items():
                if (the_model == rc.ALL_MODELS or the_model.lower() == model_name.lower()) and \
                   (the_provider == rc.ALL_PROVIDERS or the_provider.lower() == provider.lower()):
                    # Check if the model class has the method to get environment variables
                    if hasattr(model_class, "get_required_variables"):
                        env_vars = model_class.get_required_variables()
                        if isinstance(env_vars, list):
                            result.extend(env_vars)
        # Remove duplicates
        result = list(set(result))

        return result



# Example usage:

if __name__ == "__main__":
    print("This script is not intended to be executed directly... running some test while we are here....")
    provider_choice = "Azure"  # could be input from a user or another part of your application
    model_choice = rc.GPT_MODELSIZE_DEFAULT  # could be input from a user or another part of your application
    animal:AIModel = AIModelFactory.create(model_choice, provider_choice)
    
    # Using the method implemented in the base class
    print("******************************************")
    print("The DEFAULT MODEL NAME IS: " + animal.get_model_name())
    
  
    supported_providers:list[str] = AIModelFactory.supported_providers_list()
    #list supported providers and models
    print(f"Supported providers: {supported_providers}")
        
    for current_provider in supported_providers:
        model_list: list[str] = AIModelFactory.supported_models_list(current_provider)
        print(f"Supported models for {current_provider}:", model_list)

        for current_model in model_list:

            if AIModelFactory.is_model_configured(current_model, current_provider):
                the_model_obj:AIModel = AIModelFactory.create(current_model, current_provider)
                print(f"I just Instantiated the {current_provider}/{current_model} object. here is the name: {the_model_obj.get_model_name()}")
            else:
                print(f"I just SKIPPED the {current_provider}/{current_model} object because it is NOT configured on this machine")


    try:
        the_model_obj:AIModel = AIModelFactory.create("fakeunconfigured", "fake")
    except Exception as e:
        print(f"An exception occurred: {e}")

    print("That's all folks")
    
    #cycle and instantiate all models for all supported providers and print model names




