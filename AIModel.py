# ---------------------------------------------------------------------------
# MIT License - Copyright (c) 2026 Antonio Romeo
# Author:  Antonio Romeo
# Version: 1.0
# Date:    2026-03-14
# ---------------------------------------------------------------------------
import os
import time
from decimal import Decimal
from abc import ABC, abstractmethod
import re
import json
import openai

import rom_const as rc
import rom_util as ru

import openai_answers_decoder2 as oad
from rom_printing_utils import printColor, printColorSameLine, debugLog, debugJson
from AIConversation import AIConversation

class AIModel(ABC):
    """
    AIModel is the super() of all models. Expected behaviour of each implementation:
    if the child class method is_configured() return false an error is raised in the constructor.
    There is no fallback mechanism. The caller MUST put the creation in a try/catch or
    check is_configured() before creating the model.
    """
    _PRICE_x_1000_PROMPTtokens:Decimal     = Decimal('0.0')
    _PRICE_x_1000_COMPLETIONtokens:Decimal = Decimal('0.0')
    _PRICE_x_1000_REASONINGtokens:Decimal  = Decimal('0.0')


    #CHILD classess should ONLY redefine values if different from this default....
    _IS_VISION_SUPPORTED:bool     = True
    _IS_AUDIO_SUPPORTED:bool      = False
    _IS_REASONING_SUPPORTED:bool  = False
    _HAS_REASONING_SUMMARY:bool   = False
    _IS_TOOL_USE_SUPPORTED:bool   = False
    _IS_CHAT_SUPPORTED:bool       = True  #can't use the chat if False. use completion instead.
    _IS_COMPLETION_SUPPORTED:bool = False #if False, the model does not support completion API
    _IS_RESPONSE_SUPPORTED:bool   = False #if False, the model does not support response API
    
    _MAX_TOTAL_TOKENS: int        = 128000
    _DEFAULT_RESPONSE_TOKENS: int = 4096
    _MAX_RESPONSE_TOKENS: int     = 4096
    
    _IS_TOP_P_SUPPORTED: bool     = True
    _IS_STOP_SUPPORTED: bool      = True
    _MAXTOKENPARAMETERNAME:str    = rc.OAI_MAX_TOKENS_NAME_DEFAULT

    def __init__(self):
        self._AZURE_DEPLOYMENT:str         = ""
        self._AZURE_ENDPOINT:str           = ""
        self._AZURE_KEY:str                = ""
        self._AZURE_MODEL_NAME:str         = ""
        self._MODEL_FRIENDLY_NAME:str      = ""
        self._AZURE_REGISTRY_NAME:str      = self._AZURE_MODEL_NAME
        self._AZURE_API_VERSION:str        = ""
        self._AZURE_GPT_URL:str            = ""
        self._PROVIDER:str                 = ""
        self._REASONING_EFFORT: str        = rc.DEFAULT_REASONING_EFFORT

        self._USERDEFINED_RESPONSE_TOKENS: int    = AIModel._DEFAULT_RESPONSE_TOKENS

        self._PROMPT_COST:Decimal          = Decimal('0.0')
        self._RESPONSE_COST:Decimal        = Decimal('0.0')
        self._REASONING_COST:Decimal       = Decimal('0.0')
        self._PROMPT_TOKENS:int            = 0
        self._REASONING_TOKENS:int         = 0
        self._COMPLETION_TOKENS:int        = 0      
        self._TOTAL_TOKENS:int             = 0      
        self._last_call_prompt_tokens:int  = 0
        self._last_call_response_tokens:int = 0
        self._last_call_reasoning_tokens:int = 0
        self._last_call_total_tokens:int     = 0        

        self._azureopenaiclient            = None
        self._last_reasoning_summary: str | None  = ""
        self._last_error_message: str | None       = None

    @staticmethod
    def _parse_reset_duration(reset_value: str) -> int:
        """Parse x-ratelimit-reset-tokens/requests values like '42s', '1m12s', '2m' into seconds."""
        if not reset_value:
            return 0
        total_seconds = 0
        match_m = re.search(r'(\d+)m', reset_value)
        match_s = re.search(r'(\d+(?:\.\d+)?)s', reset_value)
        if match_m:
            total_seconds += int(match_m.group(1)) * 60
        if match_s:
            total_seconds += int(float(match_s.group(1)))
        return total_seconds


    def is_tool_use_supported(self) -> bool:
        """
        Return true if the model supports tool use capabilities
        """
        return self._IS_TOOL_USE_SUPPORTED
    
    def get_tools(self) -> str:
        """
        By defaults tools will not be used.
        """
        return None

    @classmethod
    def get_max_total_tokens(cls) -> int:
        return cls._MAX_TOTAL_TOKENS
    
    @classmethod
    def get_max_response_tokens(cls) -> int:
        return cls._MAX_RESPONSE_TOKENS
    
    @classmethod
    def get_default_response_tokens(cls) -> int:
        return cls._DEFAULT_RESPONSE_TOKENS

    @classmethod
    def get_price_x_1000_prompt_tokens(cls) -> Decimal:
        return cls._PRICE_x_1000_PROMPTtokens
    
    @classmethod
    def get_price_x_1000_completion_tokens(cls) -> Decimal:
        return cls._PRICE_x_1000_COMPLETIONtokens

    @classmethod
    def get_price_x_1000_reasoning_tokens(cls) -> Decimal:
        return cls._PRICE_x_1000_REASONINGtokens

    @classmethod
    def is_chat_supported(cls) -> bool:
        """
        Return true if the model supports chat capabilities
        """
        return cls._IS_CHAT_SUPPORTED

    @classmethod
    def is_completion_supported(cls) -> bool:
        """
        Return true if the model supports completion capabilities
        """
        return cls._IS_COMPLETION_SUPPORTED

    @classmethod
    def is_response_supported(cls) -> bool:
        """
        Return true if the model supports response capabilities
        """
        return cls._IS_RESPONSE_SUPPORTED

    #get the last reasoning summary if exists. None otherwise
    #It should be called right after the get_answer_from_messages() call
    def get_last_reasoning_summary(self) -> str:
        return self._last_reasoning_summary

    def get_last_error_message(self) -> str | None:
        return self._last_error_message

    def get_last_call_prompt_tokens(self) -> int:
        return self._last_call_prompt_tokens

    def get_last_call_response_tokens(self) -> int:
        return self._last_call_response_tokens

    def get_last_call_reasoning_tokens(self) -> int:
        return self._last_call_reasoning_tokens

    def get_last_call_total_tokens(self) -> int:
        return self._last_call_total_tokens

    @classmethod
    def is_configured(cls) -> bool:
        # Example implementation: Check if all required variables are set
        result:bool = True
        required_vars: list[str] = cls.get_required_variables()
        for var in required_vars:
            result = result and (os.getenv(var) is not None)
        return result

    @classmethod
    def get_missing_variables(cls) -> list[str]:
        """
        Return a list of required environment variables that are not set.
        """
        return [var for var in cls.get_required_variables() if os.getenv(var) is None]

    def get_provider(self) -> str:
        return self._PROVIDER

    @classmethod
    def is_vision_supported(cls) -> bool:
        """
        Return true if the model supports vision capabilities
        """
        return cls._IS_VISION_SUPPORTED

    @classmethod
    def is_audio_supported(cls) -> bool:
        """
        Return true if the model supports audio capabilities
        """
        return cls._IS_AUDIO_SUPPORTED
    
    def get_model_friendly_name(self) -> str:
        return self._MODEL_FRIENDLY_NAME

    def get_model_registry_name(self) -> str:
        return self._AZURE_REGISTRY_NAME

    def get_model_name(self) -> str:
        return self._AZURE_MODEL_NAME
    
    def get_azure_endpoint(self) -> str:
        """
        Return the Azure endpoint for the model
        """
        return self._AZURE_ENDPOINT

    def get_azure_key(self) -> str:
        """
        Return the Azure key for the model
        """
        return self._AZURE_KEY

    def get_azure_api_version(self) -> str:
        """
        Return the Azure API version for the model
        """
        return self._AZURE_API_VERSION

    def get_azure_url(self) -> str:
        """
        Return the Azure URL for the model
        """
        return self._AZURE_GPT_URL
    
    def get_reasoning_effort(self)-> str:
        return self._REASONING_EFFORT
    
    def set_reasoning_effort(self, new_value: str) -> str:
        """
        Set the reasoning effort for the model
        new_value must be one of the following:
        - rc.HIGH_REASONING_EFFORT
        - rc.MEDIUM_REASONING_EFFORT
        - rc.LOW_REASONING_EFFORT
        Returns the new value set
        """
        if new_value in [rc.HIGH_REASONING_EFFORT, rc.MEDIUM_REASONING_EFFORT, rc.LOW_REASONING_EFFORT]:
            debugLog(f"Setting reasoning effort to {new_value}", "red", "AIModel.set_reasoning_effort()")
            self._REASONING_EFFORT = new_value
        else:
            debugLog(f"Invalid reasoning effort {new_value}. Keeping previous value {self._REASONING_EFFORT}", "red", "AIModel.set_reasoning_effort()")             
        
        return self._REASONING_EFFORT

    def get_model_deployment_name(self) -> str:
        return self._AZURE_DEPLOYMENT

    @classmethod
    @abstractmethod
    def get_required_variables(cls) -> list[str]:
        """
        Return a list of required environment variables for the model
        """

    @classmethod
    def get_required_variables_as_string(cls) -> str:
        """
        Return a list of required environment variables for the model
        """
        return ", ".join(cls.get_required_variables())

    @classmethod
    def get_system_role(cls) -> str:
        """
        Return the system role for the model
        New models may have a different system role than the default one (like "user" or "developer")
        """
        return rc.ROLE_SYSTEM

    @classmethod
    def get_STOP(cls) -> str:
        """
        Return the stop sequence for the model
        New models may have a different stop sequence than the default one (like "user" or "developer")
        """
        return rc.OAI_STOP_DEFAULT
    
    @classmethod
    def get_TOP_P(cls) -> float:
        """
        Return the top_p value for the model
        New models may have a different top_p value than the default one (like 0.95 or 0.99)
        """
        return rc.OAI_TOP_P_DEFAULT
    
    @classmethod
    def is_top_p_supported(cls) -> bool:
        """
        Return true if the model supports top_p sampling
        """
        return cls._IS_TOP_P_SUPPORTED
    
    @classmethod
    def is_stop_supported(cls) -> bool:
        """
        Return true if the model supports stop sequences
        """
        return cls._IS_STOP_SUPPORTED
    
    @classmethod
    def get_TEMPERATURE(cls) -> float:
        """
        Return the temperature value for the model
        New models may have a different temperature value than the default one (like 0.7 or 0.9)
        """
        return rc.OAI_TEMPERATURE_DEFAULT

    def get_user_defined_response_tokens(self) -> int:
        """
        Return the user-defined response tokens for the model
        """
        return self._USERDEFINED_RESPONSE_TOKENS
    
    def set_user_defined_response_tokens(self, new_value:int) -> int:
        """
        Set the user-defined response tokens for the model
        Returns the new value set
        """
        result:int = new_value
        if result < 1 or result > self.get_max_response_tokens():
            result = self.get_default_response_tokens()
            debugLog(f"User-defined response tokens {new_value} is out of range. Setting to MAX default {result}", "red", "AIModel.set_user_defined_response_tokens()")
        else:
            debugLog(f"Setting user-defined response tokens to {new_value}", "red", "AIModel.set_user_defined_response_tokens()")

        self._USERDEFINED_RESPONSE_TOKENS = result        
        
        return result


    @classmethod
    def get_maxtokens_parameter_name(cls) -> str:
        """
        Return the name of the max_tokens parameter for the model
        New models may have a different name for this parameter than the default one (like "max_tokens" or "max_tokens_count")
        """
        return cls._MAXTOKENPARAMETERNAME

    @classmethod    
    def is_reasoning_supported(cls) -> bool:
        """
        Return true if the model supports reasoning capabilities
        """
        return cls._IS_REASONING_SUPPORTED
    
    @classmethod    
    def has_reasoning_summary(cls) -> bool:
        """
        Return the reasoning level for the model as "low", "medium", or "high".
        If the reasoning level is not set, return "none".
        """
        return cls._HAS_REASONING_SUMMARY

    def get_azureclient(self):
        return self._azureopenaiclient

    def messages_to_prompt(self, messages: list[dict]) -> str:
        """
        Convert a list of chat messages to a prompt string for completions.create.
        """
        prompt_lines = []
        for msg in messages:
            role = msg.get("role", "user")
            content = msg.get("content", "")
            # You can customize the format as needed
            if role == "system":
                prompt_lines.append(f"[SYSTEM]: {content}")
            elif role == "assistant":
                prompt_lines.append(f"Assistant: {content}")
            else:
                prompt_lines.append(f"User: {content}")
        return "\n".join(prompt_lines) + "\nAssistant:"
        

    def get_answer_from_messages(self, l_chat_memory:list[dict[str, str]], oai_streaming_mode:bool=False, output_format:dict|None=None, print_answer:bool=False)->str:
        """this function take a conversation in input and pass to openai
            it returns a string with the answer. The answer is NOT added to the conversation history
            The conversation should be obtained from the get_conversation_python_memory_payload() function
            of the current conversation object (AIConversation).
            But in reality ANY conversation with the same format should work.
            Returns the answer as a string.
            Returns NOANSWER_STRING if no answer has been received.

            output_format: optional dict passed verbatim as the chat-completions
            "response_format" parameter (e.g. {"type": "json_object"} for native
            JSON mode, or {"type": "json_schema", "json_schema": {...}} for
            Structured Outputs). When None (the default) the call behaves exactly
            as before and no "response_format" is sent. Only applied to the chat
            completions API.
        """
        debugLog("Question asked requested...passing to GPT", "red", "AIModel.getAnswerFromMessages()")
        OAI_FREQUENCY_PENALTY: float = rc.AITALKER_DEFAULT_OAI_FREQUENCY_PENALTY
        OAI_PRESENCE_PENALTY: float  = rc.AITALKER_DEFAULT_OAI_PRESENCE_PENALTY

        max_retries:int    = rc.MAX_CHAT_RETRY_DEFAULT
        g_delay:int        = rc.CHAT_RETRY_DELAY_SECS_DEFAULT
        backoff_factor:int = rc.BACKOFF_FACTOR_DEFAULT

        current_retry:int       = 0
        last_retry:int          = 0

        l_user_defined_response_token = self.get_user_defined_response_tokens()
        answer:str              = rc.AITALKER_NOANSWER_STRING
        response                = None
        #total_tokens:int        = 0
        #completion_tokens:int   = 0
        #prompt_tokens:int       = 0

        #the code will execute the first of these that returns true (chat > completion > response)
        use_chat_api:bool       = self.__class__.is_chat_supported()
        use_completion_api:bool = self.__class__.is_completion_supported()
        use_response_api:bool   = self.__class__.is_response_supported()
        finish_reason: str | None = None
        finish_description: str | None = None


        while current_retry < max_retries:

            try:
                current_retry += 1
                current_deploy: str = self.get_model_deployment_name()
                debugLog("Before chatcompletion.create...", "red", "DBG.AIModel-001")
                answer:str = ""
                
                the_oai_client = self._azureopenaiclient
                OAI_STREAMING_MODE: bool = oai_streaming_mode
                #OAI_STREAMING_MODE: bool = True


                #if not self.get_aom_model().is_system_message_supported(self.get_aom_model().getModelNamec()):
                #change the "role" in l_chat_memory[0] to "user"

                #     if l_chat_memory and l_chat_memory[0].get("role") == "system":
                if l_chat_memory and len(l_chat_memory)>0:
                    l_chat_memory[0]["role"] = self.get_system_role()
                    debugLog("System role set to: " + l_chat_memory[0]["role"], "red", "AIModel.getAnswerFromMessages()")
                    debugLog("New Memory: " + json.dumps(l_chat_memory), "red", "AIModel.getAnswerFromMessages()")
                else:
                    printColor("Warning: No messages in chat memory!", "red")
                    debugLog("No messages in chat memory!", "red", "AIModel.getAnswerFromMessages()")
                    return rc.AITALKER_NOANSWER_STRING
                
                json_response = None

                #setting parameter - some #@òà#ò! at openai libraries decide to change parameter names...
                max_token_name:str = self.__class__.get_maxtokens_parameter_name()

                new_temp:float  = self.get_TEMPERATURE()
                new_top_p:float = self.get_TOP_P()
                new_stop:str    = self.get_STOP()

                REASONING_EFFORT: str = self.get_reasoning_effort()
                is_reasoning:bool = self.is_reasoning_supported()
                has_reasoning_summary:bool = self.has_reasoning_summary()
                self._last_reasoning_summary = None
                self._last_error_message = None

                is_top_p_supported: bool = self.is_top_p_supported()
                is_stop_supported: bool  = self.is_stop_supported()

                msg_name:str = ""
                msg_content:str = ""
 
                if use_chat_api:
                    debugLog("Using chat API...", "red", "DBG.AIModel-0010")
                    msg_name    = rc.MSG_NAMES_CHAT
                    msg_content = l_chat_memory

                    params = {
                        "model":              current_deploy,
                        msg_name:             msg_content,
                        "temperature":        new_temp,
                        "frequency_penalty":  OAI_FREQUENCY_PENALTY,
                        "presence_penalty":   OAI_PRESENCE_PENALTY,
                        "stream":             OAI_STREAMING_MODE
                    }

                    if max_token_name:
                        params[max_token_name] = l_user_defined_response_token

                    if is_top_p_supported:
                        params["top_p"] = new_top_p

                    if is_reasoning:
                        params["reasoning_effort"] = REASONING_EFFORT

                    if output_format is not None:
                        params["response_format"] = output_format
                        debugLog(f"Using response_format: {output_format}", "red", "DBG.AIModel-001a-fmt")

                    debugLog("Using chat completions...", "red", "DBG.AIModel-001a")
                    response = the_oai_client.chat.completions.create(**params)
                elif use_completion_api:
                    debugLog("Using completion API...", "red", "DBG.AIModel-0011")
                    msg_name    = rc.MSG_NAMES_COMPLETION
                    msg_content = self.messages_to_prompt(l_chat_memory)

                    params = {
                        "model":              current_deploy,
                        msg_name:             msg_content,
                        "temperature":        new_temp,
                        "stream":             OAI_STREAMING_MODE
                    }
                    params[max_token_name] = l_user_defined_response_token
                    
                    if is_top_p_supported and new_top_p is not None:
                        params["top_p"] = new_top_p                    
                    
                    if is_stop_supported and new_stop is not None:
                        params["stop"] = new_stop                        
                    
                    debugLog("Using completions...", "red", "DBG.AIModel-001b")
                    response = the_oai_client.completions.create(**params)

                elif use_response_api:
                    debugLog("Using response API...", "red", "DBG.AIModel-0012")
                    #response API does not support chat, so we use the messages as input
                    msg_name    = rc.MSG_NAMES_RESPONSE
                    msg_content = self.messages_to_prompt(l_chat_memory)

                    params = {
                        "model":              current_deploy,
                        msg_name:             msg_content,
                        "stream":             OAI_STREAMING_MODE                        
                    }
                    if is_reasoning and REASONING_EFFORT:
                        params["reasoning"] = {
                            "effort": REASONING_EFFORT,  # "minimal" | "low" | "medium" | "high"
                            "summary": "auto",  # optional, only if you want summaries
                        }

                    if new_temp is not None:
                        params["temperature"] = new_temp
                    
                    if is_top_p_supported and new_top_p is not None:
                        params["top_p"] = new_top_p

                    if self.get_user_defined_response_tokens() > 0:
                        params["max_output_tokens"] = self.get_user_defined_response_tokens()

                    if self.is_tool_use_supported():
                        tool_use_parm: str = self.get_tools()
                        if tool_use_parm:
                            debugLog(f"Adding tool use instruction: {tool_use_parm}", "red", "AIModel.getAnswerFromMessages()")
                            params["tools"] = tool_use_parm

                    if output_format is not None:
                        # The Responses API takes structured-output config under
                        # text.format, with the json_schema fields flattened (unlike
                        # chat.completions, which nests them under a "json_schema" key).
                        # Translate the chat-shaped dict the callers pass so the same
                        # output_format value enforces on both APIs.
                        responses_format = dict(output_format)
                        if responses_format.get("type") == "json_schema" and "json_schema" in responses_format:
                            nested = responses_format.pop("json_schema")
                            responses_format = {"type": "json_schema", **nested}
                        params["text"] = {"format": responses_format}
                        debugLog(f"Using text.format: {responses_format}", "red", "DBG.AIModel-001c-fmt")

                    debugLog("Using responses...", "red", "DBG.AIModel-001c")
                    response = the_oai_client.responses.create(**params)
                    debugLog("AFTER Using responses...", "red", "DBG.AIModel-001c-bis")
                else:
                    raise ValueError("No supported API (chat, completion, response) for the model " + self.__class__.__name__)

                if OAI_STREAMING_MODE:

                    debugLog("STREAMING MODE...", "red", "DBG.AIModel-002")

                    printColorSameLine(f"{self.__class__.__name__}:", "cyan")
                    if use_chat_api:
                        for chunk in response:
                            #debugLog(str(chunk), "red", "DBG.AIModel-003")
                            #printColor(chunk, "green")
                            if chunk is not None and chunk.choices is not None and len(chunk.choices)>0:
                                the_delta:str = chunk.choices[0].delta.content
                                if the_delta is not None:
                                    #printColorSameLine(the_delta.strip(), "green")
                                    print(the_delta, end="")
                                    answer = answer + the_delta
                    elif use_completion_api:
                        for chunk in response:
                            #debugLog(str(chunk), "red", "DBG.AIModel-003")
                            #printColor(chunk, "green")
                            if chunk is not None and chunk.choices is not None and len(chunk.choices)>0:
                                the_delta:str = chunk.choices[0].text
                                if the_delta is not None:
                                    #printColorSameLine(the_delta.strip(), "green")
                                    print(the_delta, end="")
                                    answer = answer + the_delta
                    elif use_response_api:

                        for event in response:
                            debugLog(repr(event), "red", "DBG.AIModel-003-response")

                            # Responses API streaming: eventi con type + delta
                            if getattr(event, "type", None) == "response.output_text.delta":
                                the_delta = event.delta or ""
                                if the_delta:
                                    print(the_delta, end="")
                                    answer += the_delta
              
                    print("")

                    # In streaming mode, estimate tokens using tiktoken since usage stats aren't available
                    self._last_call_prompt_tokens    = self.get_token_count(str(l_chat_memory))
                    self._last_call_response_tokens  = self.get_token_count(answer)
                    self._last_call_reasoning_tokens = 0  # Not available in streaming
                    self._last_call_total_tokens     = self._last_call_response_tokens

                else:
                    debugLog("NOT streaming mode...", "red", "DBG.AIModel-004")
                    #print("01 ***************+++ ")
                    json_response = json.loads(response.model_dump_json(indent=2))
                    #json_response = response.model_dump_json()

                    debugJson(json_response)
                    debugLog("After openai call...", "red", "DBG.AIModel-005")
                    #print("02 ***************+++ ")
                    if use_chat_api:
                        answer = oad.get_answer(json_response)
                    elif use_completion_api:
                        answer = oad.get_answer_from_completion(json_response)
                    elif use_response_api:
                        incomplete_reason = oad.get_incomplete_details_reason(json_response)
                        if incomplete_reason:
                            debugLog("Response is incomplete.", "yellow", "AIModel.getAnswerFromMessages()")
                            finish_reason = incomplete_reason
                            answer = rc.AITALKER_NOANSWER_STRING
                        else:
                            debugLog("Response is complete.", "yellow", "AIModel.getAnswerFromMessages()")
                            answer = oad.get_answer_from_response(json_response)

                    # Extract finish_reason for chat/completion APIs (shared structure)
                    if use_chat_api or use_completion_api:
                        try:
                            finish_reason = json_response["choices"][0].get("finish_reason")
                        except Exception:
                            debugLog("No finish_reason in response.", "yellow", "AIModel.getAnswerFromMessages()")

                    # Evaluate finish_reason
                    fr = str(finish_reason).lower() if finish_reason else ""
                    normal_completion = fr in ("", "stop", "complete")

                    if finish_reason and not normal_completion:
                        debugLog(f"finish_reason: {finish_reason}", "yellow", "AIModel.getAnswerFromMessages()")
                        if fr == "length":
                            finish_description = "The model's output was cut off because it reached the maximum token limit."
                        elif fr in ("function_call", "tool_call"):
                            finish_description = json_response["choices"][0].get("message", {}).get("function_call") or json_response["choices"][0].get("function_call")
                            debugLog(f"Model requested function call: {finish_description}", "pink", "AIModel.getAnswerFromMessages()")
                        elif "filter" in fr or fr in ("content_filter", "filtered", "blocked"):
                            finish_description = oad.get_content_filter_results(json_response)
                        else:
                            finish_description = f"Unexpected finish reason: {finish_reason}"
                        self._last_error_message = f"{finish_reason}: {finish_description}"
                        printColor(self._last_error_message, "yellow")
                    
                    #print("05 ***************+++ ")

                    #add the reasoing summary if present so the caller can log it calling get_last_reasoning_summary()
                    #after the get_answer_from_messages() call
                    #only supported by response API
                    if has_reasoning_summary and use_response_api:
                        self._last_reasoning_summary = oad.get_reasoning_summary(response)
                        if print_answer:
                            printColor(f"Reasoning: {self.get_last_reasoning_summary()}", "gray")
                    else:
                        self._last_reasoning_summary = None

                    self._last_call_prompt_tokens    = oad.get_prompt_tokens(json_response)
                    self._last_call_response_tokens  = oad.get_completion_tokens(json_response)
                    self._last_call_reasoning_tokens = oad.get_reasoning_tokens(json_response)
                    self._last_call_total_tokens     = oad.get_total_tokens(json_response)
                    if print_answer:
                        printColorSameLine(f"{self.__class__.__name__}:", "cyan")
                        printColor(answer, "green")

                debugLog("BOT: " + answer, "red", "DBG.AIModel-006")
                debugLog(f"Prompt tokens: {self._last_call_prompt_tokens}", "yellow", "AIModel.getAnswerFromMessages()")
                debugLog(f"Response tokens: {self._last_call_response_tokens}", "yellow", "AIModel.getAnswerFromMessages()")
                debugLog(f"Reasoning tokens: {self._last_call_reasoning_tokens}", "yellow", "AIModel.getAnswerFromMessages()")
                debugLog(f"Total tokens: {self._last_call_total_tokens}", "yellow", "AIModel.getAnswerFromMessages()")

                self._PROMPT_TOKENS    += self._last_call_prompt_tokens
                self._COMPLETION_TOKENS += self._last_call_response_tokens
                self._REASONING_TOKENS += self._last_call_reasoning_tokens
                self._TOTAL_TOKENS     += self._last_call_total_tokens

                break

            except openai.APITimeoutError as e:
                printColor(f"Retry {current_retry} of {max_retries} - APITimeoutError occurred: {e}", "red")
                last_retry     = current_retry
                
                if response is not None:
                    response_str=str(response)
                    debugLog("Response: " + response_str, "red", "DBG.AIModel-007")

                eccezione:str = str(e)
                debugLog("APITimeoutError: " + eccezione, "red", "DBG.AIModel-008")

                if current_retry < max_retries:
                    printColor(f"Attempt {current_retry} of {max_retries} failed. Retrying in {g_delay} seconds...(press SPACE to continue)", "red")
                    # Wait for the specified delay before retrying
                    printColor(f"Sleeping for {g_delay} seconds...", "red")
                    time.sleep(g_delay)
                    g_delay *= backoff_factor   
                else:
                    printColor(f"Attempt {current_retry} of {max_retries} failed. No more retries...", "red")

                continue

            except openai.APIConnectionError as e:
                cause_detail = f" Cause: {e.__cause__}" if e.__cause__ else ""
                target_url = f" URL: {e.request.url}" if e.request else ""
                printColor(f"Retry {current_retry} of {max_retries} - APIConnectionError: {e}.{cause_detail}{target_url}", "red")
                last_retry     = current_retry

                if response is not None:
                    response_str=str(response)
                    debugLog("Response: " + response_str, "red", "DBG.AIModel-009")

                eccezione:str = str(e)
                debugLog("APIConnectionError: " + eccezione + cause_detail + target_url, "red", "DBG.AIModel-010")
                if current_retry < max_retries:
                    printColor(f"Attempt {current_retry} of {max_retries} failed. Retrying in {g_delay} seconds...(press SPACE to continue)", "red")
                    # Wait for the specified delay before retrying
                    printColor(f"Sleeping for {g_delay} seconds...", "red")
                    time.sleep(g_delay)
                    g_delay *= backoff_factor   
                else:
                    printColor(f"Attempt {current_retry} of {max_retries} failed. No more retries...", "red")

                continue


            except openai.BadRequestError as e:
                printColor(f"LAST Retry {current_retry} of {max_retries} - BadRequestError: {e}", "red")
                last_retry     = current_retry
                current_retry  = max_retries + 1 
                
                if response is not None:
                    response_str=str(response)
                    debugLog("Response: " + response_str, "red", "DBG.AIModel-011")

                eccezione:str = str(e)
                debugLog("Invalid request: " + eccezione, "red", "DBG.AIModel-012")

                continue

            except openai.AuthenticationError as e:
                printColor(f"LAST Retry {current_retry} of {max_retries} - AuthenticationError: {e}", "red")
                last_retry     = current_retry
                current_retry  = max_retries + 1   #force exit later on since there is no way to change credentials without rebooting

                if response is not None:
                    response_str=str(response)
                    debugLog("Response: " + response_str, "red", "DBG.AIModel-013")

                eccezione:str = str(e)
                debugLog("AuthenticationError: " + eccezione, "red", "DBG.AIModel-014")
                continue

            except openai.PermissionDeniedError as e:
                printColor(f"LAST Retry {current_retry} of {max_retries} - PermissionDeniedError: {e}", "red")
                last_retry     = current_retry
                current_retry = max_retries + 1   #force exit later on since there is no way to change credentials without rebooting

                if response is not None:
                    response_str=str(response)
                    debugLog("Response: " + response_str, "red", "DBG.AIModel-015")

                eccezione:str = str(e)
                debugLog("PermissionDeniedError: " + eccezione, "red", "DBG.AIModel-016")
                continue

            except openai.RateLimitError as e:
                printColor(f"Retry {current_retry} of {max_retries} failed. RateLimitError: {e}", "red")
                last_retry     = current_retry

                if response is not None:
                    response_str=str(response)
                    debugLog("Response: " + response_str, "red", "DBG.AIModel-017")

                eccezione:str = str(e)
                debugLog("Rate limit exceeded: " + eccezione, "red", "DBG.AIModel-018")

                # Try to extract wait time from HTTP response headers first
                retry_after_from_header: int = 0
                if e.response is not None:
                    headers = e.response.headers
                    retry_after_header = headers.get("retry-after")
                    remaining_requests = headers.get("x-ratelimit-remaining-requests")
                    remaining_tokens = headers.get("x-ratelimit-remaining-tokens")
                    reset_requests = headers.get("x-ratelimit-reset-requests")
                    reset_tokens = headers.get("x-ratelimit-reset-tokens")
                    printColor(f"Rate limit headers - retry-after: {retry_after_header}, "
                               f"remaining-requests: {remaining_requests}, remaining-tokens: {remaining_tokens}, "
                               f"reset-requests: {reset_requests}, reset-tokens: {reset_tokens}", "yellow")
                    if retry_after_header:
                        try:
                            retry_after_from_header = int(float(retry_after_header)) + 1
                        except (ValueError, TypeError):
                            retry_after_from_header = 0
                    elif reset_tokens:
                        # TPM limit hit: parse x-ratelimit-reset-tokens (e.g. "42s", "1m12s")
                        retry_after_from_header = AIModel._parse_reset_duration(reset_tokens) + 1
                        printColor(f"TPM limit: token bucket resets in {retry_after_from_header}s (from x-ratelimit-reset-tokens: {reset_tokens})", "yellow")

                #if the max number of tokens has been passed, retry with a lower number of tokens (remove 2 oldest messages)
                if "maximum context length" in eccezione:
                    debugLog("Conversation is too long. Reducing max_messages AND user_defined_token...", "red", "DBG.AIModel-019")
                elif retry_after_from_header > 0:
                    g_delay = retry_after_from_header
                    printColor(f"Using retry-after header: waiting {g_delay} seconds", "yellow")
                elif "Please retry after" in eccezione:
                    #extract the number following the "Please retry after"
                    # Extract the number following "Please retry after"
                    match = re.search(r'Please retry after\s+(\d+(?:\.\d+)?)\s*(?:second|sec)', eccezione, re.IGNORECASE)
                    if match:
                        g_delay = int(float(match.group(1))) + 1
                    else:
                        # Fallback if pattern doesn't match
                        debugLog(f"Could not parse retry delay from: {eccezione}", "yellow", "AIModel.getAnswerFromMessages()")
                        g_delay *= backoff_factor
                else:
                    g_delay *= backoff_factor

                if current_retry < max_retries:
                    printColor(f"Attempt {current_retry} of {max_retries} failed. Retrying in {g_delay} seconds...(press SPACE to continue)", "red")
                    # Wait for the specified delay before retrying
                    printColor(f"Sleeping for {g_delay} seconds...", "red")
                    time.sleep(g_delay)

                else:
                    printColor(f"Attempt {current_retry} of {max_retries} failed. No more retries...", "red")

                continue

            except openai.ConflictError as e:
                printColor(f"Retry {current_retry} - A ConflictError occurred: {e}", "red")
                last_retry     = current_retry

                eccezione:str = str(e)
                if response is not None:
                    response_str=str(response)
                    debugLog("Response: " + response_str, "red", "DBG.AIModel-0020")

                debugLog("openai.ConflictError: " + eccezione, "red", "DBG.AIModel-0021")

                g_delay *= backoff_factor

                if current_retry < max_retries:
                    printColor(f"Attempt {current_retry} of {max_retries} failed. Retrying in {g_delay} seconds...(press SPACE to continue)", "red")
                    # Wait for the specified delay before retrying
                    printColor(f"Sleeping for {g_delay} seconds...", "red")
                    time.sleep(g_delay)
                else:
                    printColor(f"Attempt {current_retry} of {max_retries} failed. No more retries...", "red")

                continue

            except openai.InternalServerError as e:
                printColor(f"LAST Retry {current_retry} - An InternalServerError occurred: {e}", "red")
                last_retry     = current_retry
                current_retry = max_retries + 1   #force exit later 
                
                if response is not None:
                    response_str=str(response)
                    debugLog("Response: " + response_str, "red", "DBG.AIModel-0022")

                eccezione:str = str(e)
                debugLog("openai.InternalServerError: " + eccezione, "red", "DBG.AIModel-0023")
                continue

            except openai.APIStatusError as e:
                printColor(f"LAST Retry {current_retry} of {max_retries} - APIStatusError occurred: {e}", "red")
                last_retry    = current_retry
                current_retry = max_retries + 1   #force exit later 
                
                if response is not None:
                    response_str=str(response)
                    debugLog("Response: " + response_str, "red", "DBG.AIModel-0024")

                eccezione:str = str(e)
                debugLog("openai.APIStatusError: " + eccezione, "red", "DBG.AIModel-0025")
                continue
            
            except openai.APIResponseValidationError as e:
                printColor(f"LAST Retry {current_retry} of {max_retries} - APIResponseValidationError occurred: {e}", "red")
                last_retry     = current_retry
                current_retry = max_retries + 1   #force exit later 
                
                if response is not None:
                    response_str=str(response)
                    debugLog("Response: " + response_str, "red", "DBG.AIModel-0026")

                eccezione:str = str(e)
                debugLog("openai.APIResponseValidationError: " + eccezione, "red", "DBG.AIModel-0027")
                continue

            except openai.APIError as e:
                printColor(f"LAST Retry {current_retry} of {max_retries} - APIError: {e}", "red")
                last_retry     = current_retry
                current_retry = max_retries + 1   #force exit later 
                
                if response is not None:
                    response_str=str(response)
                    debugLog("Response: " + response_str, "red", "DBG.AIModel-0028")

                eccezione:str = str(e)
                debugLog("APIError: " + eccezione, "red", "DBG.AIModel-0029")
                continue

            except openai.OpenAIError as e:
                printColor(f"LAST Retry {current_retry} of {max_retries} - General OpenAIError: {e}", "red")
                last_retry     = current_retry
                current_retry = max_retries + 1   #force exit later 

                if response is not None:
                    response_str=str(response)
                    debugLog("Response: " + response_str, "red", "DBG.AIModel-0030")

                eccezione:str = str(e)
                debugLog("General OpenAI error: " + eccezione, "red", "DBG.AIModel-0031")
                continue

            except Exception as e:
                printColor(f"LAST Retry {current_retry} of {max_retries} - Exception (generic) occurred: {e}", "red")
                last_retry     = current_retry
                current_retry = max_retries + 1   #force exit later 

                if response is not None:
                    response_str=str(response)
                    debugLog("Response: " + response_str, "red", "DBG.AIModel-0032")

                eccezione:str = str(e)
                debugLog("General Exception: " + eccezione, "red", "DBG.AIModel-0033")
                continue

        if current_retry > max_retries:
            printColor(f"LOG.0072 - Attempt to get an answer from Azure OpenAI server failed. {last_retry} of {max_retries} times", "red")
            answer = rc.AITALKER_NOANSWER_STRING
            # If all retries fail, raise an exception or return an appropriate value
            #raise ConnectionError("myLocalChatGPT: All attempts to connect to the Azure OpenAI server failed.")

        return answer 
    ### end of getAnswerFromMessages()

    #this should NOt BE REDEFINED
    def get_token_count(self, the_string: str) -> int:
        """return num of tokens from a string for the current model"""
        l_model_name:str = self.get_model_name()

        num_tokens = ru.num_tokens_from_string(the_string, l_model_name)
        return num_tokens

    def get_conversation_token_count(self, convers: AIConversation) -> int:
        """ return num of tokens of a conversation... model name sample: gpt-4 """
        conversation_string = convers.get_memory_messages()

        for i in range(len(convers)):
            conversation_string: str = conversation_string + convers[i]["content"] + " "
        num_tokens: int = self.get_token_count(conversation_string)
        return num_tokens
    
if __name__ == "__main__":
    print("This is not an executable module.")

    class AIModelTester(AIModel):

        def __init__(self) -> None:
            super().__init__()            
            self._AZURE_MODEL_NAME = "gpt-4o"
        
        @classmethod
        def get_required_variables(cls) -> list[str]:
            return ["THIS IS A TEST IMPLEMENTATION"]
        
        def get_model_name(self) -> str:
            return self._AZURE_MODEL_NAME
        

    print("This is the AIModel class. It is an abstract base class and cannot be instantiated directly.")
    the_new_class:AIModelTester = AIModelTester()
    print("class name: " + the_new_class.get_model_name())
    print("Counting Tokens of this string: ", the_new_class.get_token_count("Counting Tokens of this string: "))

    print("That's all folks.")
