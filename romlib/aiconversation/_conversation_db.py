# ------------------------------------------------------------------------------
# File:          _conversation_db.py
# Project:       myLocalChat
# Author:        Antonio Romeo
# Version:       2.0.66
# Last modified: 2026-11-04
# Copyright (c) 2024-2026 Antonio Romeo
# License:       MIT - see LICENSE.TXT in the project root
# SPDX-License-Identifier: MIT
# ------------------------------------------------------------------------------

import sqlite3
import os
import time
import logging
from ._hooks import WARNING, report
from ._sqlite import (DatabaseInUseError, _retry_on_transient, is_corruption_error, rename_corrupt_db, report_corrupt_db,
                      report_corrupt_db_not_renamed, report_db_error, report_db_read_error, report_db_not_open,
                      _TRANSIENT_ERROR_MESSAGES, _LOCK_ERROR_MESSAGES, _MAX_RETRIES, _BASE_BACKOFF_SECONDS)

logger = logging.getLogger(__name__)

CONVERSATIONS_DB_DEFAULT_FILENAME: str = "AIConversations.db"    #the file name of the DB when none is given

#Class to store conversations in a DB format (sqllite)
class AIConversationDB:
    #the program rebuilding the DB from the chat files, named in the message of a damaged DB
    REBUILD_SCRIPT: str = "save_conversations_2_db.py"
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
        content_file_name TEXT,
        tool_call_id TEXT,
        tool_name TEXT,
        usage TEXT,
        PRIMARY KEY (chat, msg_number))
    """
    def __init__(self, conversation_db_name: str) -> None:
        self.__db_name: str = conversation_db_name.strip() if conversation_db_name else CONVERSATIONS_DB_DEFAULT_FILENAME
        #check if it is an existing db
        self.__db_conn = None
        self.__db_cursor = None

        if len(self.__db_name)==0:
            report(WARNING, logger, "DB-006", f"The conversations DB file name is empty: using {CONVERSATIONS_DB_DEFAULT_FILENAME}",
                   "Set the DB file (-b, or the DB properties)")
            self.__db_name = CONVERSATIONS_DB_DEFAULT_FILENAME

        # Ensure the directory exists. No need to create an empty file—the SQLite connection will do that.
        db_dir = os.path.dirname(self.__db_name)
        if db_dir and not os.path.exists(db_dir):
            try:
                os.makedirs(db_dir, exist_ok=True)
                print(f"Directory '{db_dir}' created for the CONVERSATION database.")
            except Exception as e:
                report_db_error(self.__db_name, f"Creation of the folder {db_dir}", e)
                raise e

            print(f"Conversations Database created: {self.__db_name:}...")

        for attempt in range(_MAX_RETRIES):
            try:
                # Close any previous failed connection attempt
                if self.__db_conn is not None and self.__db_cursor is not None:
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
                    content_file_name TEXT,
                    tool_call_id TEXT,
                    tool_name TEXT,
                    usage TEXT,
                    PRIMARY KEY (chat, msg_number))
                ''')
                # A db created before content_file_name / the tool columns existed: add them. Nullable and appended
                # last, in this order, so every existing SELECT * index is unchanged and older app versions keep working with it.
                self.__db_cursor.execute('PRAGMA table_info(conversations)')
                existing_columns = [col[1] for col in self.__db_cursor.fetchall()]
                for column in ['content_file_name', 'tool_call_id', 'tool_name', 'usage']:
                    if column not in existing_columns:
                        self.__db_cursor.execute(f'ALTER TABLE conversations ADD COLUMN {column} TEXT')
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

    def close(self):
        """Closes the database connection."""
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
    def insert_row(self, l_chat, l_model, l_msg_number, l_role, l_msg_type, l_content_text, l_content_image_url, l_sticky, l_content_file_name=None):

        if self.__db_conn is not None and self.__db_cursor is not None:
            try:
                # Insert data into the table
                self.__db_cursor.execute('''
                INSERT INTO conversations (chat, model, msg_number, role, msg_type, content_text, content_image_url, sticky, content_file_name)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                ''', (l_chat, l_model, l_msg_number, l_role, l_msg_type, l_content_text, l_content_image_url, l_sticky, l_content_file_name))
                # Commit the changes
                self.__db_conn.commit()
            except sqlite3.IntegrityError as e:
                report_db_error(self.__db_name, f"Insert of chat={l_chat} msg={l_msg_number}", e)
                self.__db_conn.rollback()
                self._recover_if_corrupt(e)
                raise
            except sqlite3.Error as e:
                report_db_error(self.__db_name, f"Insert of chat={l_chat} msg={l_msg_number}", e)
                self.__db_conn.rollback()
                self._recover_if_corrupt(e)
                raise
        else:
            report_db_not_open(self.__db_name, f"insert of chat={l_chat} msg={l_msg_number}")


    @_retry_on_transient
    def update_row(self, l_chat, l_msg_number, l_model, l_role, l_msg_type, l_content_text, l_content_image_url, l_sticky, l_content_file_name=None):

        if self.__db_conn is not None and self.__db_cursor is not None:
            try:
                # Update data in the table
                self.__db_cursor.execute('''
                UPDATE conversations
                SET model = ?, role = ?, msg_type = ?, content_text = ?, content_image_url = ?, sticky = ?, content_file_name = ?
                WHERE chat = ? AND msg_number = ?
                ''', (l_model, l_role, l_msg_type, l_content_text, l_content_image_url, l_sticky, l_content_file_name, l_chat, l_msg_number))
                # Commit the changes
                self.__db_conn.commit()
            except sqlite3.Error as e:
                report_db_error(self.__db_name, f"Update of chat={l_chat} msg={l_msg_number}", e)
                self.__db_conn.rollback()
                self._recover_if_corrupt(e)
                raise
        else:
            report_db_not_open(self.__db_name, f"update of chat={l_chat} msg={l_msg_number}")

    @_retry_on_transient
    def upsert_row(self, l_chat, l_model, l_msg_number, l_role, l_msg_type, l_content_text, l_content_image_url, l_sticky, l_content_file_name=None):
        if self.__db_conn is not None and self.__db_cursor is not None:
            try:
                # Insert data into the table
                self.__db_cursor.execute('''
                INSERT OR REPLACE INTO conversations (chat, model, msg_number, role, msg_type, content_text, content_image_url, sticky, content_file_name)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                ''', (l_chat, l_model, l_msg_number, l_role, l_msg_type, l_content_text, l_content_image_url, l_sticky, l_content_file_name))
                # Commit the changes
                self.__db_conn.commit()
            except sqlite3.IntegrityError as e:
                report_db_error(self.__db_name, f"Upsert of chat={l_chat} msg={l_msg_number}", e)
                self.__db_conn.rollback()
                self._recover_if_corrupt(e)
                raise
            except sqlite3.Error as e:
                report_db_error(self.__db_name, f"Upsert of chat={l_chat} msg={l_msg_number}", e)
                self.__db_conn.rollback()
                self._recover_if_corrupt(e)
                raise
        else:
            report_db_not_open(self.__db_name, f"upsert of chat={l_chat} msg={l_msg_number}")

    @_retry_on_transient
    def upsert_rows_batch(self, l_chat: str, l_model: str, rows: list) -> int:
        """Batch upsert: delete all existing rows for a chat and insert new ones in a single transaction.

        Args:
            l_chat: Chat identifier (used for delete)
            l_model: Fallback model name, used for rows that don't carry their own model
            rows: List of tuples (msg_number, role, msg_type, content_text, content_image_url, sticky)
                  or (msg_number, role, msg_type, content_text, content_image_url, sticky, model)
                  or (msg_number, role, msg_type, content_text, content_image_url, sticky, model, content_file_name)
                  or (msg_number, role, msg_type, content_text, content_image_url, sticky, model, content_file_name,
                      tool_call_id, tool_name)
                  or (..., tool_call_id, tool_name, usage): the usage of an answer as JSON text (None without one)

        Returns:
            Number of rows inserted
        """
        if self.__db_conn is None or self.__db_cursor is None:
            report_db_not_open(self.__db_name, f"save of chat={l_chat}")
            return 0

        try:
            # Delete all existing rows for this chat
            self.__db_cursor.execute('DELETE FROM conversations WHERE chat = ?', (l_chat,))

            # Bulk insert with executemany — single transaction.
            # A row may carry its own per-message model (index 6); when the column
            # is absent (legacy 6-tuple callers) fall back to the chat-level l_model.
            # The file name (index 7), the tool call id and name (8, 9) and the usage (10) are optional the same way:
            # shorter tuples store NULL.
            batch_data = [
                (l_chat, (row[6] if len(row) > 6 else l_model), row[0], row[1], row[2], row[3], row[4], row[5],
                 (row[7] if len(row) > 7 else None), (row[8] if len(row) > 8 else None), (row[9] if len(row) > 9 else None),
                 (row[10] if len(row) > 10 else None))
                for row in rows
            ]
            self.__db_cursor.executemany('''
                INSERT OR REPLACE INTO conversations
                (chat, model, msg_number, role, msg_type, content_text, content_image_url, sticky, content_file_name,
                 tool_call_id, tool_name, usage)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', batch_data)

            # Single commit for the entire batch
            self.__db_conn.commit()
            return len(rows)

        except sqlite3.Error as e:
            report_db_error(self.__db_name, f"Save of chat={l_chat}", e)
            self.__db_conn.rollback()
            self._recover_if_corrupt(e)
            raise

    @_retry_on_transient
    def delete_chat(self, l_chat):
        if self.__db_conn is not None and self.__db_cursor is not None:
            try:
                # Delete data from the table
                self.__db_cursor.execute('''
                DELETE FROM conversations WHERE chat = ?
                ''', (l_chat,))
                # Commit the changes
                self.__db_conn.commit()
            except sqlite3.Error as e:
                report_db_error(self.__db_name, f"Delete of chat={l_chat}", e)
                self.__db_conn.rollback()
                self._recover_if_corrupt(e)
                raise
        else:
            report_db_not_open(self.__db_name, f"delete of chat={l_chat}")


    @_retry_on_transient
    def delete_row(self, l_chat, l_msg_number):
        if self.__db_conn is not None and self.__db_cursor is not None:
            try:
                # Delete data from the table
                self.__db_cursor.execute('''
                DELETE FROM conversations WHERE chat = ? AND msg_number = ?
                ''', (l_chat, l_msg_number))
                # Commit the changes
                self.__db_conn.commit()
            except sqlite3.Error as e:
                report_db_error(self.__db_name, f"Delete of chat={l_chat} msg={l_msg_number}", e)
                self.__db_conn.rollback()
                self._recover_if_corrupt(e)
                raise
        else:
            report_db_not_open(self.__db_name, f"delete of chat={l_chat} msg={l_msg_number}")

    @_retry_on_transient
    def get_all_rows(self):
        """
        Retrieve all rows from the 'conversations' table in the database.
        This method executes a SQL query to fetch all rows from the 'conversations' table.
        It handles any SQLite errors or unexpected exceptions that may occur during the process.
        Returns:
            list: A list of tuples, where each tuple represents a row in the 'conversations' table.
                  If an error occurs, an empty list is returned.
        """
        if self.__db_conn is not None and self.__db_cursor is not None:
            try:
                # Retrieve data from the table
                self.__db_cursor.execute('SELECT * FROM conversations')
                rows = self.__db_cursor.fetchall()
                return rows
            except sqlite3.Error as e:
                report_db_read_error(self.__db_name, "the list of chats", e, self.REBUILD_SCRIPT)
                self._recover_if_corrupt(e)
                return []
            except Exception as e:
                report_db_read_error(self.__db_name, "the list of chats", e, self.REBUILD_SCRIPT)
                return []
        else:
            report_db_not_open(self.__db_name, "reading the list of chats")
            return []

    @_retry_on_transient
    def get_chat(self, l_chat):
        if self.__db_conn is not None and self.__db_cursor is not None:
            try:
                # Retrieve data from the table
                self.__db_cursor.execute('SELECT * FROM conversations WHERE chat = ?', (l_chat,))
                rows = self.__db_cursor.fetchall()
                return rows
            except sqlite3.Error as e:
                report_db_error(self.__db_name, f"Read of chat={l_chat}", e)
                self._recover_if_corrupt(e)
                raise
        else:
            raise sqlite3.OperationalError(f"Database connection to {self.__db_name} is not available")

###############################################################
# Example usage and testing....
if __name__ == "__main__":
    # Use a test database filename.
    db = AIConversationDB("TESTConversations.db")

    print("Inserting rows...")
    db.insert_row('TESTChat Filename1', 'Model Size1', 1, 'ROLE1', 'TYPE1',
                  'CONTENT1', 'IMAGE_URL1', False, 'FILE_NAME1')
    db.insert_row('TESTChat Filename2', 'Model Size2', 2, 'ROLE2', 'TYPE2',
                  'CONTENT2', 'IMAGE_URL2', True)

    print("Current rows in the database:")
    all_rows = db.get_all_rows()
    for row in all_rows:
        print(row)

    print("Updating rows...")
    db.update_row('TESTChat Filename1', 1, 'Model Size1-updated', 'ROLE1', 'TYPE1',
                  'CONTENT1', 'IMAGE_URL1', False, 'FILE_NAME1-updated')
    db.update_row('TESTChat Filename2', 2, 'Model Size2-updated', 'ROLE2', 'TYPE2',
                  'CONTENT2', 'IMAGE_URL2', True)
    db.upsert_row('TESTChat Filename3-upserted', 'Model Size3-upserted', 3, 'ROLE3', 'TYPE3',
                  'CONTENT3', 'IMAGE_URL3', True, 'FILE_NAME3')

    print("Rows after update/upsert:")
    all_rows = db.get_all_rows()
    for row in all_rows:
        print(row)

    print("Testing batch upsert...")
    batch_rows = [
        (0, 'system', 'text', 'You are a helpful assistant', None, False),
        (1, 'user', 'text', 'Hello batch!', None, False),
        (2, 'assistant', 'text', 'Hi there from batch!', None, False),
        (3, 'user', 'file', 'Read this file', 'data:application/pdf;base64,JVBERi0=', False, 'TestModel', 'report.pdf'),
    ]
    count = db.upsert_rows_batch('TESTBatchChat', 'TestModel', batch_rows)
    print(f"Batch inserted {count} rows")

    print("Rows after batch upsert:")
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
