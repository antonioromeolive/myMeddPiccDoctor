# ---------------------------------------------------------------------------
# MIT License - Copyright (c) 2026 Antonio Romeo
# Author:  Antonio Romeo
# Version: 1.0
# Date:    2026-03-14
# ---------------------------------------------------------------------------
import sys
import sqlite3
import os
import rom_const as rc

PROMPTS_DB_DEFAULT_FILENAME = rc.PROMPTS_DB_FILENAME_DEFAULT

class AIPromptDB:
    def __init__(self, db_name: str = PROMPTS_DB_DEFAULT_FILENAME) -> None:
        self.__db_name: str = db_name.strip()
        #check if it is an existing db
        self.__db_conn = None
        self.__db_cursor = None

        self.__db_name: str = db_name.strip() if db_name else PROMPTS_DB_DEFAULT_FILENAME
        #check if it is an existing db
        self.__db_conn = None
        self.__db_cursor = None

        if len(self.__db_name)==0:
            print("Error: DB name is empty... using default name: ", PROMPTS_DB_DEFAULT_FILENAME)
            self.__db_name = PROMPTS_DB_DEFAULT_FILENAME
        
        # Ensure the directory exists. No need to create an empty file—the SQLite connection will do that.
        db_dir = os.path.dirname(self.__db_name)
        if db_dir and not os.path.exists(db_dir):
            try:
                os.makedirs(db_dir, exist_ok=True)
                print(f"Directory '{db_dir}' created for the PROMPTS database.")
            except Exception as e:
                print(f"Error creating directory {db_dir}: {e}", file=sys.stderr)
                raise e

            print(f"Prompts Database created: {db_name}...")

        try:
            # Connect to an SQLite database (or create it if it doesn't exist)
            self.__db_conn = sqlite3.connect(self.__db_name)
            # Create a cursor object to execute SQL commands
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
        except sqlite3.Error as e:
            print(f"SQLite error: {e}", file=sys.stderr)
        except Exception as e:
            print(f"Unexpected error: {e}", file=sys.stderr)
        finally:
            if self.__db_conn is not None:
                self.__db_cursor.close()  # Ensure the cursor is closed

    def close(self) -> None:
        """Close the database connection and cursor explicitly."""
        if self.__db_cursor:
            self.__db_cursor.close()
            self.__db_cursor = None
        if self.__db_conn:
            self.__db_conn.close()
            self.__db_conn = None

    def insert_prompt(self, the_prompt:str, the_conversation: str, the_description: str) -> None:
        if self.__db_conn is not None:
            try:
                found:bool = False
                # Create a cursor object to execute SQL commands
                self.__db_cursor = self.__db_conn.cursor()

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
                print(f"IntegrityError: {e}", file=sys.stderr)
                self.__db_conn.rollback()  # Rollback the transaction on error
            except sqlite3.Error as e:
                print(f"SQLite error: {e}", file=sys.stderr)
                self.__db_conn.rollback()  # Rollback the transaction on error
            except Exception as e:
                print(f"Unexpected error: {e}", file=sys.stderr)
                self.__db_conn.rollback()  # Rollback the transaction on error
            finally:
                self.__db_cursor.close()  # Ensure the cursor is closed
        else:
            print("Database connection is not available.")



    def get_prompts(self, the_chat: str) -> list:
        if self.__db_conn is not None:
            try:
                # Create a cursor object to execute SQL commands
                self.__db_cursor = self.__db_conn.cursor()

                # Retrieve prompts for the given conversation
                self.__db_cursor.execute('''
                SELECT * FROM prompts WHERE conversation = ? ORDER BY version
                ''', (the_chat,))
                rows = self.__db_cursor.fetchall()
                return rows
            except sqlite3.Error as e:
                print(f"SQLite error: {e}", file=sys.stderr)
                return []
            except Exception as e:
                print(f"Unexpected error: {e}", file=sys.stderr)
                return []
            finally:
                self.__db_cursor.close()  # Ensure the cursor is closed
        else:
            print("Database connection is not available.")

    def delete_prompt(self, the_prompt: str, version: int) -> None:
        if self.__db_conn is not None:
            try:
                # Create a cursor object to execute SQL commands
                self.__db_cursor = self.__db_conn.cursor()

                # Delete the specified prompt
                self.__db_cursor.execute('''
                DELETE FROM prompts WHERE prompt = ? AND version = ?
                ''', (the_prompt, version))
                self.__db_conn.commit()
            except sqlite3.Error as e:
                print(f"SQLite error: {e}", file=sys.stderr)
                self.__db_conn.rollback()  # Rollback the transaction on error
            except Exception as e:
                print(f"Unexpected error: {e}", file=sys.stderr)
                self.__db_conn.rollback()  # Rollback the transaction on error
            finally:
                self.__db_cursor.close()  # Ensure the cursor is closed
        else:
            print("Database connection is not available.")


    def delete_conversation(self, the_conversation: str) -> None:
        """ Delete all prompts for the specified conversation """
        if self.__db_conn is not None:
            try:
                # Create a cursor object to execute SQL commands
                self.__db_cursor = self.__db_conn.cursor()

                # Delete all prompts for the specified conversation
                self.__db_cursor.execute('''
                DELETE FROM prompts WHERE conversation = ?
                ''', (the_conversation,))
                self.__db_conn.commit()
            except sqlite3.Error as e:
                print(f"SQLite error: {e}", file=sys.stderr)
                self.__db_conn.rollback()  # Rollback the transaction on error
            except Exception as e:
                print(f"Unexpected error: {e}", file=sys.stderr)
                self.__db_conn.rollback()  # Rollback the transaction on error
            finally:
                self.__db_cursor.close()  # Ensure the cursor is closed
        else:
            print("Database connection is not available.")
            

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

    print("Deleting all prompts from Conversation2...")
    db.delete_conversation('the_chat3')

    print("Retrieving prompts for Conversation2 after deletion...")
    prompts = db.get_prompts('the_chat3')
    for prompt in prompts:
        print(prompt)

    #delete the db file
    db.close()
    db = None
    #os.remove("TESTPROMPTDB.db")
    #print("TESTPROMPTDB.db file removed...")

    print("End of AIPromptsDB.py test...")