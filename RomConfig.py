# ---------------------------------------------------------------------------
# MIT License - Copyright (c) 2026 Antonio Romeo
# Author:  Antonio Romeo
# Version: 1.0
# Date:    2026-03-14
# ---------------------------------------------------------------------------
import os
import RomProperties    as rp
import rom_const        as rc


class RomConfig:
    _instance                 = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super(RomConfig, cls).__new__(cls)
            cls.__initialize()
        return cls._instance
    
    @classmethod
    def __initialize(cls):
        cls.DEBUG_MODE:bool     = rc.DEBUG_MODE_DEFAULT
        cls.FAKE_AI_MODE:bool   = rc.FAKE_AI_MODE_DEFAULT
        cls.DEBUG_ON_FILE:bool  = rc.DEBUG_ON_FILE_DEFAULT
        cls.DEBUG_FILENAME      = rc.DEBUG_FILENAME_DEFAULT
        cls.CONV_DB_FILENAME    = rc.CONVERSATIONS_DB_FILENAME_DEFAULT
        cls.PROMPT_DB_FILENAME  = rc.PROMPTS_DB_FILENAME_DEFAULT
        cls.PROPERTY_FILENAME   = rc.PROPERTY_FILENAME_DEFAULT
        cls.CHAT_DIRECTORY      = rc.CHAT_DIRECTORY_DEFAULT
        cls.DB_DIRECTORY:str    = rc.DB_DIRECTORY_DEFAULT
        cls.LOG_DIRECTORY:str   = rc.LOG_DIRECTORY_DEFAULT
        cls.CHAT_FILENAME_EXT   = rc.CHAT_EXTENSION_DEFAULT        
        cls.CONVERSATIONS_DB    = rc.CONVERSATIONS_DB_FILENAME_DEFAULT
        cls.PROMPTS_DB          = rc.PROMPTS_DB_FILENAME_DEFAULT        
        cls.RU_PROPERTIES       = None

    def set_config(self, debug_mode: bool, FAKE_AI_MODE: bool, debug_on_file: bool, debug_filename: str, property_filename: str, chat_directory: str, chat_file_ext:str, conv_db:str, prompts_db:str) -> None:
        """
        Sets the configuration parameters.

        Args:
            debug_mode (bool): Flag indicating whether debug mode is enabled.
            FAKE_AI_MODE (bool): Flag indicating whether to use fake AI mode.
            debug_on_file (bool): Flag indicating whether debug output should be written to a file.
            debug_filename (str): The name of the debug output file.
            property_filename (str): The name of the property file. If None or empty string, the default property file is used.
            chat_directory (str): The directory where chat files are stored.
            chat_file_ext (str): The file extension for chat files.
            conv_db (str): The filename for the conversations database.
            prompts_db (str): The filename for the prompts database.

        Returns:
            None
        """
        RomConfig.FAKE_AI_MODE           = FAKE_AI_MODE
        RomConfig.DEBUG_MODE             = debug_mode
        RomConfig.DEBUG_ON_FILE          = debug_on_file
        RomConfig.DEBUG_FILENAME    = debug_filename
        RomConfig.CHAT_DIRECTORY    = chat_directory
        RomConfig.CHAT_FILENAME_EXT = chat_file_ext
        RomConfig.CONVERSATIONS_DB  = conv_db
        RomConfig.PROMPTS_DB        = prompts_db
        RomConfig.DB_DIRECTORY           = os.path.dirname(conv_db) #set the DB directory to the one of the conversation DB
        
        if property_filename is not None and property_filename != "" and self.PROPERTY_FILENAME != property_filename:
            RomConfig.PROPERTY_FILENAME = property_filename
            RomConfig.RU_PROPERTIES          = rp.RomProperties(property_filename)
        else: 
            RomConfig.RU_PROPERTIES          = rp.RomProperties()
            RomConfig.PROPERTY_FILENAME = self.RU_PROPERTIES.getPropertyFilename()

    def get_chat_filename_ext(self) -> str:
        return RomConfig.CHAT_FILENAME_EXT
    
    def set_chat_filename_ext(self, chat_filename_ext: str) -> None:
        RomConfig.CHAT_FILENAME_EXT = chat_filename_ext

    def set_debug_mode(self, debug_mode: bool) -> None:
        RomConfig.DEBUG_MODE = debug_mode
    
    def set_FAKE_AI_MODE(self, FAKE_AI_MODE: bool) -> None:
        RomConfig.FAKE_AI_MODE = FAKE_AI_MODE

    def set_debug_on_file(self, debug_on_file: bool) -> None:
        RomConfig.DEBUG_ON_FILE = debug_on_file

    def set_debug_filename(self, filename: str) -> None:
        RomConfig.DEBUG_FILENAME = filename
    
    def set_property_filename(self, filename: str) -> None:
        """ the property filename is the file containing the properties for the program 
            it can be setup and used before calling the set_config function, if needed.
            the set_config() call does NOT change the property file if the filename is the same as the one already set
            by using this call.
        """
        RomConfig.PROPERTY_FILENAME = filename
        RomConfig.RU_PROPERTIES = rp.RomProperties(filename)

    def set_chat_directory(self, chat_directory: str) -> None:
        RomConfig.CHAT_DIRECTORY = chat_directory

    def set_log_directory(self, log_directory: str) -> None:
        RomConfig.LOG_DIRECTORY = log_directory

    def get_log_directory(self) -> str:
        return RomConfig.LOG_DIRECTORY

    def set_db_directory(self, db_directory: str) -> None:
        RomConfig.DB_DIRECTORY = db_directory

    def get_db_directory(self) -> str:
        return RomConfig.DB_DIRECTORY

    def get_debug_mode(self) -> bool:
        return RomConfig.DEBUG_MODE
    
    def get_fake_ai_mode(self) -> bool:
        return RomConfig.FAKE_AI_MODE 
    
    def get_debug_on_file(self) -> bool:
        return RomConfig.DEBUG_ON_FILE
    
    def get_debug_filename(self) -> str:
        return RomConfig.DEBUG_FILENAME
    
    def get_property_filename(self) -> str:
        return RomConfig.PROPERTY_FILENAME
    
    def get_chat_directory(self) -> str:
        return RomConfig.CHAT_DIRECTORY
    
    def get_properties(self) -> rp.RomProperties:
        return RomConfig.RU_PROPERTIES
    
    def get_conversations_db(self) -> str:
        return RomConfig.CONVERSATIONS_DB
    
    def set_conversations_db(self, new_db:str) -> None:
        RomConfig.CONVERSATIONS_DB = new_db
    
    def set_prompts_db(self, new_db:str) -> None:
        RomConfig.PROMPTS_DB = new_db
        
    def get_prompts_db(self) -> str:
        return RomConfig.PROMPTS_DB
    
if __name__ == '__main__':
    print("RomConfig.py - not an executable module.")
