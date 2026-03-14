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

CONVERSATIONS_DB_DEFAULT_FILENAME=rc.CONVERSATIONS_DB_FILENAME_DEFAULT

#Class to store conversations in a DB format (sqllite)
class AIConversationDB:
    """ 
        CREATE TABLE IF NOT EXISTS conversations (
        chat TEXT NOT NULL,
        model TEXT NOT NULL,
        msg_number INTEGER NOT NULL,
        role TEXT NOT NULL,
        msg_type TEXT NOT NULL,               
        content_text TEXT,
        content_image_url TEXT,
        sticky BOOLEAN NOT NULL,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        PRIMARY KEY (chat, msg_number))
    """
    def __init__(self, conversation_db_name: str = CONVERSATIONS_DB_DEFAULT_FILENAME) -> None:
        self.__db_name: str = conversation_db_name.strip() if conversation_db_name else CONVERSATIONS_DB_DEFAULT_FILENAME
        #check if it is an existing db
        self.__db_conn = None
        self.__db_cursor = None

        if len(self.__db_name)==0:
            print("Error: DB name is empty... using default name: ", CONVERSATIONS_DB_DEFAULT_FILENAME)
            self.__db_name = CONVERSATIONS_DB_DEFAULT_FILENAME

        # Ensure the directory exists. No need to create an empty file—the SQLite connection will do that.
        db_dir = os.path.dirname(self.__db_name)
        if db_dir and not os.path.exists(db_dir):
            try:
                os.makedirs(db_dir, exist_ok=True)
                print(f"Directory '{db_dir}' created for the CONVERSATION database.")
            except Exception as e:
                print(f"Error creating directory {db_dir}: {e}", file=sys.stderr)
                raise e

            print(f"Conversations Database created: {self.__db_name:}...")

        try:
            # Connect to an SQLite database (or create it if it doesn't exist)
            self.__db_conn = sqlite3.connect(self.__db_name)
            # Create a cursor object to execute SQL commands
            self.__db_cursor = self.__db_conn.cursor()
            # Create a table
            self.__db_cursor.execute('''
            CREATE TABLE IF NOT EXISTS conversations (
                chat TEXT NOT NULL,
                model TEXT NOT NULL,
                msg_number INTEGER NOT NULL,
                role TEXT NOT NULL,
                msg_type TEXT NOT NULL,               
                content_text TEXT,
                content_image_url TEXT,
                sticky BOOLEAN NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                PRIMARY KEY (chat, msg_number))
            ''')
            self.__db_conn.commit()
        except sqlite3.Error as e:
            print(f"SQLite error: {e}", file=sys.stderr)
        except Exception as e:
            print(f"Unexpected error: {e}", file=sys.stderr)
        finally:
            if self.__db_conn is not None:
                self.__db_cursor.close()  # Ensure the cursor is closed

    def close(self):
        """Closes the database connection."""
        if self.__db_conn:
            self.__db_conn.close()
            self.__db_conn = None

    def insert_row(self, l_chat, l_model, l_msg_number, l_role, l_msg_type, l_content_text, l_content_image_url, l_sticky):

        if self.__db_conn is not None:
            try:
                # Create a cursor object to execute SQL commands
                self.__cursor = self.__db_conn.cursor()

                # Insert data into the table
                self.__cursor.execute('''
                INSERT INTO conversations (chat, model, msg_number, role, msg_type, content_text, content_image_url, sticky)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                ''', (l_chat, l_model, l_msg_number, l_role, l_msg_type, l_content_text, l_content_image_url, l_sticky))
                # Commit the changes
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
                self.__cursor.close()
        else:
            print("Database connection is not available.")
            

    def update_row(self, l_chat, l_msg_number, l_model, l_role, l_msg_type, l_content_text, l_content_image_url, l_sticky):
        
        if self.__db_conn is not None:
            try:
                # Create a cursor object to execute SQL commands
                self.__cursor = self.__db_conn.cursor()

                # Update data in the table
                self.__cursor.execute('''
                UPDATE conversations
                SET model = ?, role = ?, msg_type = ?, content_text = ?, content_image_url = ?, sticky = ?
                WHERE chat = ? AND msg_number = ?
                ''', (l_model, l_role, l_msg_type, l_content_text, l_content_image_url, l_sticky, l_chat, l_msg_number))
                # Commit the changes
                self.__db_conn.commit()
            except sqlite3.Error as e:
                print(f"SQLite error: {e}", file=sys.stderr)
                self.__db_conn.rollback()  # Rollback the transaction on error
            except Exception as e:
                print(f"Unexpected error: {e}", file=sys.stderr)
                self.__db_conn.rollback()  # Rollback the transaction on error
            finally:
                self.__cursor.close()
        else:
            print("Database connection is not available.")

    def upsert_row(self, l_chat, l_model, l_msg_number, l_role, l_msg_type, l_content_text, l_content_image_url, l_sticky):
        if self.__db_conn is not None:
            try:
                # Create a cursor object to execute SQL commands
                self.__cursor = self.__db_conn.cursor()

                # Insert data into the table
                self.__cursor.execute('''
                INSERT OR REPLACE INTO conversations (chat, model, msg_number, role, msg_type, content_text, content_image_url, sticky)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                ''', (l_chat, l_model, l_msg_number, l_role, l_msg_type, l_content_text, l_content_image_url, l_sticky))
                # Commit the changes
                self.__db_conn.commit()
            except sqlite3.IntegrityError as e:
                print(f"IntegrityError: {e}", file=sys.stderr)
                self.__db_conn.rollback()  # Rollback the transaction on error
            finally:
                self.__cursor.close()
        else:
            print("Database connection is not available.")


    def delete_chat(self, l_chat):
        if self.__db_conn is not None:
            try:
                # Create a cursor object to execute SQL commands
                self.__cursor = self.__db_conn.cursor()

                # Delete data from the table
                self.__cursor.execute('''
                DELETE FROM conversations WHERE chat = ?
                ''', (l_chat,))
                # Commit the changes
                self.__db_conn.commit()
            except sqlite3.Error as e:
                print(f"SQLite error: {e}", file=sys.stderr)
                self.__db_conn.rollback()
        else:
            print("Database connection is not available.")


    def delete_row(self, l_chat, l_msg_number):
        if self.__db_conn is not None:
            try:
                # Create a cursor object to execute SQL commands
                self.__cursor = self.__db_conn.cursor()

                # Delete data from the table
                self.__cursor.execute('''
                DELETE FROM conversations WHERE chat = ? AND msg_number = ?
                ''', (l_chat, l_msg_number))
                # Commit the changes
                self.__db_conn.commit()
            except sqlite3.Error as e:
                print(f"SQLite error: {e}", file=sys.stderr)
                self.__db_conn.rollback()  # Rollback the transaction on error
            except Exception as e:
                print(f"Unexpected error: {e}", file=sys.stderr)
                self.__db_conn.rollback()  # Rollback the transaction on error
            finally:
                self.__cursor.close()  # Ensure the cursor is closed
        else:
            print("Database connection is not available.")

    def get_all_rows(self):
        """
        Retrieve all rows from the 'conversations' table in the database.
        This method executes a SQL query to fetch all rows from the 'conversations' table.
        It handles any SQLite errors or unexpected exceptions that may occur during the process.
        Returns:
            list: A list of tuples, where each tuple represents a row in the 'conversations' table.
                  If an error occurs, an empty list is returned.
        """
        if self.__db_conn is not None:
            try:
                # Create a cursor object to execute SQL commands
                self.__cursor = self.__db_conn.cursor()

                # Retrieve data from the table
                self.__cursor.execute('SELECT * FROM conversations')
                rows = self.__cursor.fetchall()
                return rows
            except sqlite3.Error as e:
                print(f"SQLite error: {e}", file=sys.stderr)
                return []
            except Exception as e:
                print(f"Unexpected error: {e}", file=sys.stderr)
                return []
            finally:
                self.__cursor.close()  # Ensure the cursor is closed
        else:
            print("Database connection is not available.")

    def get_chat(self, l_chat):
        if self.__db_conn is not None:
            try:
                # Create a cursor object to execute SQL commands
                self.__cursor = self.__db_conn.cursor()

                # Retrieve data from the table
                self.__cursor.execute('SELECT * FROM conversations WHERE chat = ?', (l_chat,))
                rows = self.__cursor.fetchall()
                return rows
            except sqlite3.Error as e:
                print(f"SQLite error: {e}", file=sys.stderr)
                return []
            except Exception as e:
                print(f"Unexpected error: {e}", file=sys.stderr)
                return []
            finally:
                self.__cursor.close()
        else:
            print("Database connection is not available.")

###############################################################
# Example usage and testing....
if __name__ == "__main__":
    # Use a test database filename.
    db = AIConversationDB("TESTConversations.db")
    
    print("Inserting rows...")
    db.insert_row('TESTChat Filename1', 'Model Size1', 1, 'ROLE1', 'TYPE1', 
                  'CONTENT1', 'IMAGE_URL1', False)
    db.insert_row('TESTChat Filename2', 'Model Size2', 2, 'ROLE2', 'TYPE2', 
                  'CONTENT2', 'IMAGE_URL2', True)

    print("Current rows in the database:")
    all_rows = db.get_all_rows()
    for row in all_rows:
        print(row)

    print("Updating rows...")
    db.update_row('TESTChat Filename1', 1, 'Model Size1-updated', 'ROLE1', 'TYPE1', 
                  'CONTENT1', 'IMAGE_URL1', False)
    db.update_row('TESTChat Filename2', 2, 'Model Size2-updated', 'ROLE2', 'TYPE2', 
                  'CONTENT2', 'IMAGE_URL2', True)
    db.upsert_row('TESTChat Filename3-upserted', 'Model Size3-upserted', 3, 'ROLE3', 'TYPE3', 
                  'CONTENT3', 'IMAGE_URL3', True)

    print("Rows after update/upsert:")
    all_rows = db.get_all_rows()
    for row in all_rows:
        print(row)

    print("Deleting one row (TESTChat Filename1, msg 1)...")
    db.delete_row('TESTChat Filename1', 1)
    
    print("Rows after deleting one row:")
    all_rows = db.get_all_rows()
    for row in all_rows:
        print(row)

    print("Deleting entire chat (TESTChat Filename2)...")
    db.delete_chat('TESTChat Filename2')
    
    print("Rows after deleting one chat (should have fewer rows):")
    all_rows = db.get_all_rows()
    for row in all_rows:
        print(row)

    print("Deleting all test rows...")
    all_rows = db.get_all_rows()
    for row in all_rows:
        if row[0].startswith("TEST"):
            db.delete_row(row[0], row[2])
            print(f"Deleted row from chat: {row[0]}, msg_number: {row[2]}")

    # Close the database connection when done.
    print("All test rows deleted.")
    print("End of Conversations database test.")
    db.close()
