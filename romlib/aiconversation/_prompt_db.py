# ------------------------------------------------------------------------------
# File:          _prompt_db.py
# Project:       myLocalChat
# Author:        Antonio Romeo
# Version:       2.0.61
# Last modified: 2026-11-04
# Copyright (c) 2024-2026 Antonio Romeo
# License:       MIT - see LICENSE.TXT in the project root
# SPDX-License-Identifier: MIT
# ------------------------------------------------------------------------------

import logging
import sqlite3
import os
import time
from ._hooks import WARNING, report
from ._sqlite import (DatabaseInUseError, _retry_on_transient, is_corruption_error, rename_corrupt_db, report_corrupt_db,
                      report_corrupt_db_not_renamed, report_db_error, report_db_read_error, report_db_not_open,
                      _TRANSIENT_ERROR_MESSAGES, _LOCK_ERROR_MESSAGES, _MAX_RETRIES, _BASE_BACKOFF_SECONDS)

PROMPTS_DB_DEFAULT_FILENAME: str = "AIPrompts.db"    #the file name of the DB when none is given

logger = logging.getLogger(__name__)

class AIPromptDB:
    #the program rebuilding the DB from the chat files, named in the message of a damaged DB
    REBUILD_SCRIPT: str = "save_prompts_2_db.py"
    def __init__(self, db_name: str) -> None:
        self.__db_name: str = db_name.strip()
        #check if it is an existing db
        self.__db_conn = None
        self.__db_cursor = None

        if len(self.__db_name)==0:
            report(WARNING, logger, "DB-007", f"The prompts DB file name is empty: using {PROMPTS_DB_DEFAULT_FILENAME}",
                   "Set the DB file (the prompts DB property)")
            self.__db_name = PROMPTS_DB_DEFAULT_FILENAME

        # Ensure the directory exists. No need to create an empty file—the SQLite connection will do that.
        db_dir = os.path.dirname(self.__db_name)
        if db_dir and not os.path.exists(db_dir):
            try:
                os.makedirs(db_dir, exist_ok=True)
                print(f"Directory '{db_dir}' created for the PROMPTS database.")
            except Exception as e:
                report_db_error(self.__db_name, f"Creation of the folder {db_dir}", e)
                raise e

            print(f"Prompts Database created: {db_name}...")

        for attempt in range(_MAX_RETRIES):
            try:
                # Close any previous failed connection attempt
                if self.__db_conn is not None:
                    try:
                        self.__db_conn.close()
                    except Exception:
                        pass
                    self.__db_conn = None
                    self.__db_cursor = None

                # Connect to an SQLite database (or create it if it doesn't exist)
                self.__db_conn = sqlite3.connect(self.__db_name, timeout=30)

                # Configure PRAGMAs — always DELETE journal mode, never WAL: WAL is unsafe on network
                # file systems and OneDrive folders, and these short, rare connections do not need it
                self.__db_conn.execute('PRAGMA journal_mode=DELETE;')
                self.__db_conn.execute('PRAGMA synchronous=FULL;')
                self.__db_conn.execute('PRAGMA busy_timeout=30000;')
                self.__db_conn.execute('PRAGMA temp_store=MEMORY;')

                # Create a cursor object to execute SQL commands — kept alive for reuse
                self.__db_cursor = self.__db_conn.cursor()
                # Create a table for prompts with versioning
                self.__db_cursor.execute('''
                CREATE TABLE IF NOT EXISTS prompts (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    conversation TEXT NOT NULL,
                    prompt TEXT NOT NULL,
                    version INTEGER NOT NULL,
                    description TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    UNIQUE(conversation, version))
                ''')
                self.__db_conn.commit()
                return  # success — exit the retry loop

            except (sqlite3.OperationalError, sqlite3.DatabaseError, OSError) as e:
                error_msg = str(e).lower()

                # DB locked / file in use by another process → fail fast with a clear,
                # actionable error so the caller can alert the user instead of cascading
                # (and without triggering the corrupt-DB backup path).
                if any(msg in error_msg for msg in _LOCK_ERROR_MESSAGES):
                    if self.__db_conn is not None:
                        try:
                            self.__db_conn.close()
                        except Exception:
                            pass
                        self.__db_conn = None
                        self.__db_cursor = None
                    raise DatabaseInUseError(self.__db_name) from e

                is_io_error = any(msg in error_msg for msg in _TRANSIENT_ERROR_MESSAGES) or isinstance(e, OSError)
                is_malformed = is_corruption_error(e)

                if (is_io_error or is_malformed) and attempt < _MAX_RETRIES - 1:
                    # Close the connection FIRST so file handles are released
                    if self.__db_conn is not None:
                        try:
                            self.__db_conn.close()
                        except Exception:
                            pass
                        self.__db_conn = None
                        self.__db_cursor = None

                    if is_malformed:
                        # Genuine corruption: rename it and let SQLite create a new one (OSError if it cannot be renamed)
                        report_corrupt_db(self.__db_name, rename_corrupt_db(self.__db_name), self.REBUILD_SCRIPT)
                    else:
                        # Transient I/O error — retry WITHOUT destroying the DB.
                        logger.info("DB init I/O error (attempt %s/%s), retrying: %s", attempt + 1, _MAX_RETRIES, e)

                    wait = _BASE_BACKOFF_SECONDS * (2 ** attempt)
                    time.sleep(wait)
                    continue

                report_db_error(self.__db_name, f"Opening (attempts: {attempt + 1})", e)
                raise
            except Exception as e:
                report_db_error(self.__db_name, "Opening", e)
                raise

    def close(self) -> None:
        """Close the database connection and cursor explicitly."""
        if self.__db_cursor:
            self.__db_cursor.close()
            self.__db_cursor = None
        if self.__db_conn:
            self.__db_conn.close()
            self.__db_conn = None

    def _recover_if_corrupt(self, error: BaseException) -> None:
        """A damaged DB file (is_corruption_error): rename it to *.CORRUPTED.db and open a new empty DB in its place.
        The operation that met the error still fails: the caller re-raises it."""
        if not is_corruption_error(error):
            return
        self.close()
        try:
            corrupted_path = rename_corrupt_db(self.__db_name)
        except OSError as exc:
            report_corrupt_db_not_renamed(self.__db_name, exc)
            return
        report_corrupt_db(self.__db_name, corrupted_path, self.REBUILD_SCRIPT)
        self.__init__(self.__db_name)

    @_retry_on_transient
    def insert_prompt(self, the_prompt:str, the_conversation: str, the_description: str) -> None:
        if self.__db_conn is not None and self.__db_cursor is not None:
            try:
                found:bool = False

                # Check if the conversation already exists
                self.__db_cursor.execute('''
                SELECT version, prompt FROM prompts WHERE conversation = ?
                ''', (the_conversation,))
                existing_prompts = self.__db_cursor.fetchall()

                # Check if the new prompt is different from all existing versions
                for version, existing_prompt in existing_prompts:
                    if the_prompt.strip().lower() == existing_prompt.strip().lower():
                        print(f"Prompt already exists for conversation '{the_conversation}' with version {version}.")
                        found = True
                        break
                    else:
                        print(f"Prompt is different from existing prompt for conversation '{the_conversation}' with version {version}. INSERTING NEW VERSION.")

                if not found:
                    # Insert the new prompt with the next version number
                    max_version = max([version for version, _ in existing_prompts], default=0)
                    new_version = max_version + 1

                    self.__db_cursor.execute('''
                    INSERT INTO prompts (prompt, conversation, version, description)
                    VALUES (?, ?, ?, ?)
                    ''', (the_prompt, the_conversation, new_version, the_description))

                    self.__db_conn.commit()

            except sqlite3.IntegrityError as e:
                report_db_error(self.__db_name, f"Insert of the prompt of {the_conversation}", e)
                self.__db_conn.rollback()
                self._recover_if_corrupt(e)
                raise
            except sqlite3.Error as e:
                report_db_error(self.__db_name, f"Insert of the prompt of {the_conversation}", e)
                self.__db_conn.rollback()
                self._recover_if_corrupt(e)
                raise
        else:
            report_db_not_open(self.__db_name, f"insert of the prompt of {the_conversation}")



    @_retry_on_transient
    def get_prompts(self, the_chat: str) -> list:
        if self.__db_conn is not None and self.__db_cursor is not None:
            try:
                # Retrieve prompts for the given conversation
                self.__db_cursor.execute('''
                SELECT * FROM prompts WHERE conversation = ? ORDER BY version
                ''', (the_chat,))
                rows = self.__db_cursor.fetchall()
                return rows
            except sqlite3.Error as e:
                report_db_read_error(self.__db_name, f"the prompts of {the_chat}", e, self.REBUILD_SCRIPT)
                self._recover_if_corrupt(e)
                return []
            except Exception as e:
                report_db_read_error(self.__db_name, f"the prompts of {the_chat}", e, self.REBUILD_SCRIPT)
                return []
        else:
            report_db_not_open(self.__db_name, f"reading the prompts of {the_chat}")
            return []

    @_retry_on_transient
    def delete_prompt(self, the_conversation: str, version: int) -> None:
        if self.__db_conn is not None and self.__db_cursor is not None:
            try:
                # Delete the specified prompt by conversation + version (matches UNIQUE constraint)
                self.__db_cursor.execute('''
                DELETE FROM prompts WHERE conversation = ? AND version = ?
                ''', (the_conversation, version))
                self.__db_conn.commit()
            except sqlite3.Error as e:
                report_db_error(self.__db_name, f"Delete of the prompt of {the_conversation} version {version}", e)
                self.__db_conn.rollback()
                self._recover_if_corrupt(e)
                raise
        else:
            report_db_not_open(self.__db_name, f"delete of the prompt of {the_conversation} version {version}")


    @_retry_on_transient
    def delete_conversation(self, the_conversation: str) -> None:
        """ Delete all prompts for the specified conversation """
        if self.__db_conn is not None and self.__db_cursor is not None:
            try:
                # Delete all prompts for the specified conversation
                self.__db_cursor.execute('''
                DELETE FROM prompts WHERE conversation = ?
                ''', (the_conversation,))
                self.__db_conn.commit()
            except sqlite3.Error as e:
                report_db_error(self.__db_name, f"Delete of the prompts of {the_conversation}", e)
                self.__db_conn.rollback()
                self._recover_if_corrupt(e)
                raise
        else:
            report_db_not_open(self.__db_name, f"delete of the prompts of {the_conversation}")


###############################################################
# Example usage and testing....
if __name__ == "__main__":
    db = AIPromptDB("TESTPROMPTDB.db")

    print("Inserting prompts...")
    db.insert_prompt('the_prompt1', 'the_chat1',  'inserting a new prompt on chat1')
    db.insert_prompt('the_prompt1', 'the_chat1',  'inserting a existing prompt on chat1')
    db.insert_prompt('the_prompt2 NEW', 'the_chat1',  'inserting a new prompt on chat1')

    db.insert_prompt('the_prompt1', 'the_chat3',  'inserting a new prompt on chat3')
    db.insert_prompt('the_prompt1', 'the_chat3',  'inserting a existing prompt on chat3')
    db.insert_prompt('the_prompt2 NEW', 'the_chat3',  'inserting a new prompt on chat3')

    print("Retrieving prompts for Conversation1...")
    prompts = db.get_prompts('the_chat1')
    for prompt in prompts:
        print(prompt)

    print("Deleting a prompt from Conversation1...")
    db.delete_prompt('the_chat1', 1)


    print("Retrieving prompts for Conversation1 after deletion...")
    prompts = db.get_prompts('the_chat1')
    for prompt in prompts:
        print(prompt)

    print("Deleting all prompts from Conversation3...")
    db.delete_conversation('the_chat3')

    print("Retrieving prompts for Conversation3 after deletion...")
    prompts = db.get_prompts('the_chat3')
    for prompt in prompts:
        print(prompt)

    db.close()
    db = None

    print("End of AIPromptsDB.py test...")
