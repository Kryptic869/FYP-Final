import os
import psycopg2
from dotenv import load_dotenv
from cryptography.fernet import Fernet
from api.logger_config import get_logger
from psycopg2.extras import RealDictCursor


# Loading environment variables
load_dotenv()

DB_HOST = os.getenv("DB_HOST")
DB_PORT = os.getenv("DB_PORT")
DB_NAME = os.getenv("DB_NAME")
DB_USER = os.getenv("DB_USER")
DB_PASS = os.getenv("DB_PASS")

logger = get_logger("database", "database.log")

# # Generate a key and instantiate a Fernet instance
# # Store this key securely (e.g., in an environment variable or a secret manager)
# ENCRYPTION_KEY = os.getenv("ENCRYPTION_KEY")
# cipher_suite = Fernet(ENCRYPTION_KEY)

# # Encrypt tokens before storing them
# def encrypt_token(token):
#     return cipher_suite.encrypt(token.encode()).decode()

# # Decrypt tokens when retrieving them
# def decrypt_token(encrypted_token):
#     return cipher_suite.decrypt(encrypted_token.encode()).decode()
DB_PORT = os.getenv("DB_PORT")

# PostgreSQL Connection Function
def get_db_connection():
    print()
    return psycopg2.connect(
        host=DB_HOST,
        port=DB_PORT,
        dbname=DB_NAME,
        user=DB_USER,
        password=DB_PASS,
    )

# Initialise Database 
def init_db():
    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS github_users (
            user_id VARCHAR(255) PRIMARY KEY,
            full_name TEXT,
            username VARCHAR(255) UNIQUE,
            email TEXT
        );
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS trello_users (
            user_id VARCHAR(255) PRIMARY KEY,
            full_name TEXT,
            username VARCHAR(255) UNIQUE,
            email TEXT
        );
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS linked_users (
            id SERIAL PRIMARY KEY,
            github_user_id VARCHAR(255) NOT NULL,
            trello_user_id VARCHAR(255) NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (github_user_id) REFERENCES github_users(user_id),
            FOREIGN KEY (trello_user_id) REFERENCES trello_users(user_id)
        );
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS github_tokens (
            id SERIAL PRIMARY KEY,
            user_id VARCHAR(255) UNIQUE, 
            token TEXT,
            FOREIGN KEY (user_id) REFERENCES github_users(user_id)
        );
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS trello_tokens (
            id SERIAL PRIMARY KEY,
            user_id VARCHAR(255) UNIQUE,
            token TEXT,
            token_secret TEXT,
            FOREIGN KEY (user_id) REFERENCES trello_users(user_id)
        );
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS github_repositories (
            repo_id VARCHAR(255) PRIMARY KEY,
            user_id VARCHAR(255) NOT NULL,
            repo_full_name TEXT,
            url TEXT,
			created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
			updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES github_users(user_id)
        );
    """)
	
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS trello_boards (
            board_id VARCHAR(255) PRIMARY KEY,
            user_id VARCHAR(255) NOT NULL,
            board_name TEXT,
            url TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES trello_users(user_id)
        );
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS linked_projects (
            id SERIAL PRIMARY KEY,
            github_repo_id VARCHAR(255) NOT NULL UNIQUE,
            trello_board_id VARCHAR(255) NOT NULL UNIQUE,
            linked_user_id INT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (github_repo_id) REFERENCES github_repositories(repo_id),
            FOREIGN KEY (trello_board_id) REFERENCES trello_boards(board_id),
            FOREIGN KEY (linked_user_id) REFERENCES linked_users(id)
        );
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS trello_lists (
            list_id VARCHAR(255) PRIMARY KEY,
            board_id VARCHAR(255) NOT NULL,
            list_name TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (board_id) REFERENCES trello_boards(board_id)
        );
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS github_issues (
            issue_id VARCHAR(255) PRIMARY KEY,
            repo_id VARCHAR(255) NOT NULL,
            title TEXT,
            url TEXT,
            state VARCHAR(50),
            created_at TIMESTAMP,
            updated_at TIMESTAMP,
            FOREIGN KEY (repo_id) REFERENCES github_repositories(repo_id)
        );
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS github_pull_requests (
            pr_id VARCHAR(255) PRIMARY KEY,
            repo_id VARCHAR(255) NOT NULL,
            issue_id VARCHAR(255) NOT NULL UNIQUE,
            pr_number INT,
            title TEXT,
            url TEXT,
            state VARCHAR(50),
            created_at TIMESTAMP,
            updated_at TIMESTAMP,
            FOREIGN KEY (repo_id) REFERENCES github_repositories(repo_id),
            FOREIGN KEY (issue_id) REFERENCES github_issues(issue_id)
        );
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS trello_cards (
            card_id VARCHAR(255) PRIMARY KEY,
            list_id VARCHAR(255) NOT NULL,
            name TEXT,
            url TEXT,
            created_at TIMESTAMP,
            updated_at TIMESTAMP,
            FOREIGN KEY (list_id) REFERENCES trello_lists(list_id)
        );
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS github_webhooks (
            webhook_id VARCHAR(255) PRIMARY KEY,
            webhook_secret TEXT,
            repo_id VARCHAR(255) NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (repo_id) REFERENCES github_repositories(repo_id)
        );
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS trello_webhooks (
            webhook_id VARCHAR(255) PRIMARY KEY,
            webhook_secret TEXT,
            board_id VARCHAR(255) NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (board_id) REFERENCES trello_boards(board_id)
        );
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS issue_card_links (
            id SERIAL PRIMARY KEY,
            github_issue_id VARCHAR(255) NOT NULL,
            trello_card_id VARCHAR(255) NOT NULL, 
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (github_issue_id) REFERENCES github_issues(issue_id),
            FOREIGN KEY (trello_card_id) REFERENCES trello_cards(card_id)
        );
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS list_status_mappings (
            id SERIAL PRIMARY KEY,
            linked_user_id INT NOT NULL,
            list_id VARCHAR(255) NOT NULL,
            board_id VARCHAR(255) NOT NULL,
            status VARCHAR(50) NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (linked_user_id) REFERENCES linked_users(id),
            FOREIGN KEY (list_id) REFERENCES trello_lists(list_id),
            FOREIGN KEY (board_id) REFERENCES trello_boards(board_id),
            UNIQUE (linked_user_id, list_id)
        );
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS trello_comments (
            comment_id VARCHAR(255) PRIMARY KEY,
            comment_text TEXT,
            card_id VARCHAR(255) NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (card_id) REFERENCES trello_cards(card_id)
        );
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS github_comments (
            comment_id VARCHAR(255) PRIMARY KEY,
            comment_text TEXT,
            comment_url TEXT,
            issue_id VARCHAR(255) NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (issue_id) REFERENCES github_issues(issue_id)
        );
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS comments_links (
            id SERIAL PRIMARY KEY,
            github_comment_id VARCHAR(255) NOT NULL,
            trello_comment_id VARCHAR(255) NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (github_comment_id) REFERENCES github_comments(comment_id),
            FOREIGN KEY (trello_comment_id) REFERENCES trello_comments(comment_id)
        );
    """)

    conn.commit()
    cursor.close()
    conn.close()


# github_users and trello_users tables are used to store user information for GitHub and Trello respectively.
# The tables include fields for user ID, full name, username, and email address.
def save_user_info(platform, user_id, full_name, username, email):
    """
    Saving the user information in the database.

    :param platform: The platform for which the user information is being saved.
    :param user_id: The user ID of the user on the platform.
    :param full_name: The full name of the user.
    :param username: The username of the user.
    :param email: The email address of the user.
    :return: The result message indicating success or failure.
    """
    try: 
        conn = get_db_connection()
        cursor = conn.cursor()
        user_id = str(user_id) # Ensure user_id is a string

        # Check if the user already exists
        if platform == "github":
            cursor.execute("SELECT user_id FROM github_users WHERE user_id = %s", (user_id,))
        elif platform == "trello":
            cursor.execute("SELECT user_id FROM trello_users WHERE user_id = %s", (user_id,))

        existing_user = cursor.fetchone()

        if existing_user:
            # Update the existing user's information
            if platform == "github":
                cursor.execute(
                    "UPDATE github_users SET full_name = %s, username = %s, email = %s WHERE user_id = %s",
                    (full_name, username, email, user_id)
                )
                result = "GitHub user information updated successfully."
            elif platform == "trello":
                cursor.execute(
                    "UPDATE trello_users SET full_name = %s, username = %s, email = %s WHERE user_id = %s",
                    (full_name, username, email, user_id)
                )
                result = "Trello user information updated successfully."
        else:
            # Insert new user information
            if platform == "github":
                cursor.execute(
                    "INSERT INTO github_users (user_id, full_name, username, email) VALUES (%s, %s, %s, %s)",
                    (user_id, full_name, username, email)
                )
                result = "GitHub user information saved successfully."
            elif platform == "trello":
                cursor.execute(
                    "INSERT INTO trello_users (user_id, full_name, username, email) VALUES (%s, %s, %s, %s)",
                    (user_id, full_name, username, email)
                )
                result = "Trello user information saved successfully."

        conn.commit()
        return result

    except Exception as e:
        error_msg = f"Error saving user info: {e}"
        logger.error(error_msg)
        return "Database error occurred."
    
    finally:
        cursor.close()
        conn.close()


# github_users and trello_users tables are used to retrieve user information for GitHub and Trello respectively.
def get_user_info(platform, user_id):
    """
    Getting the user information from the database.

    :param platform: The platform for which the user information is being retrieved.
    :param user_id: The user ID of the user on the platform.
    :return: The user information or None if not found.
    """
    conn = get_db_connection()
    cursor = conn.cursor()
    user_id = str(user_id) # Ensure user_id is a string

    if platform == "github":
        cursor.execute("SELECT full_name, username, email FROM github_users WHERE user_id = %s", (user_id,))
    elif platform == "trello":
        cursor.execute("SELECT full_name, username, email FROM trello_users WHERE user_id = %s", (user_id,))

    result = cursor.fetchone()
    cursor.close()
    conn.close()

    return result


# linked_users table is used to store the mapping between GitHub and Trello users.
# The table includes fields for user IDs from both platforms, and timestamp for creation.
# The user IDs are foreign keys referencing the user IDs in the respective user tables.
def add_linked_user(github_user_id, trello_user_id):
    """
    Adding a linked user entry in the database.

    :param github_user_id: The user ID of the user on GitHub.
    :param trello_user_id: The user ID of the user on Trello.
    :return: The result message indicating success or failure.
    """
    try:
        conn = get_db_connection()
        cursor = conn.cursor()

        # Check if the user already exists in the linked_users table
        cursor.execute("SELECT id FROM linked_users WHERE github_user_id = %s AND trello_user_id = %s", (github_user_id, trello_user_id))
        existing_linked_user = cursor.fetchone()

        if existing_linked_user:
            result = "Linked user already exists."
        else:
            # Insert new linked user information
            cursor.execute(
                "INSERT INTO linked_users (github_user_id, trello_user_id) VALUES (%s, %s)",
                (github_user_id, trello_user_id)
            )
            result = "Linked user information saved successfully."

        conn.commit()
        return result

    except Exception as e:
        error_msg = f"Error saving linked user info: {e}"
        logger.error(error_msg)
        return "Database error occurred."

    finally:
        cursor.close()
        conn.close()

    
def get_linked_user_trello(github_user_id):
    """
    Getting the Trello user's linked GitHub user ID from the database.

    :param github_user_id: The user ID of the user on GitHub.
    :return: The linked user ID or None if not found.
    """
    conn = get_db_connection()
    cursor = conn.cursor()
    github_user_id = str(github_user_id) # Ensure github_user_id is a string

    
    cursor.execute("SELECT trello_user_id FROM linked_users WHERE github_user_id = %s", (github_user_id,))
    
    result = cursor.fetchone()
    cursor.close()
    conn.close()

    return result[0] if result else None


def get_linked_user_github(trello_user_id):
    """
    Getting the GitHub user's linked Trello user ID from the database.

    :param trello_user_id: The user ID of the user on Trello.
    :return: The linked user ID or None if not found.
    """
    conn = get_db_connection()
    cursor = conn.cursor()
    trello_user_id = str(trello_user_id) # Ensure trello_user_id is a string

    cursor.execute("SELECT github_user_id FROM linked_users WHERE trello_user_id = %s", (trello_user_id,)) 

    result = cursor.fetchone()
    cursor.close()
    conn.close()

    return result[0] if result else None 


def get_linked_user_id_trello(github_user_id):
    """
    Getting the internal linked user ID from the database, provided a GitHub User ID.

    :param github_user_id: The user ID of the user on GitHub.
    :return: The internal linked user ID or None if not found.
    """
    conn = get_db_connection()
    cursor = conn.cursor()
    github_user_id = str(github_user_id) # Ensure github_user_id is a string

    if github_user_id is not None:
        cursor.execute("SELECT id FROM linked_users WHERE github_user_id = %s", (github_user_id,))
    else:
        logger.error("ERROR in get_linked_user_id_trello: GitHub user ID is None")

    result = cursor.fetchone()
    cursor.close()
    conn.close()

    return result[0] if result else None


def get_linked_user_id_github(trello_user_id):
    """
    Getting the internal linked user ID from the database, provided a Trello User ID.

    :param trello_user_id: The user ID of the user on Trello.
    :return: The internal linked user ID or None if not found.
    """
    conn = get_db_connection()
    cursor = conn.cursor()
    trello_user_id = str(trello_user_id) # Ensure trello_user_id is a string

    if trello_user_id is not None:
        cursor.execute("SELECT id FROM linked_users WHERE trello_user_id = %s", (trello_user_id,))
    else:
        logger.error("ERROR in get_linked_user_id_github: Trello user ID is None")

    result = cursor.fetchone()
    cursor.close()
    conn.close()

    return result[0] if result else None


# github_tokens and trello_tokens tables are used to store OAuth tokens for GitHub and Trello respectively.
# The tables include fields for user ID, token, and token secret (for Trello).
# The user ID is a foreign key referencing the user ID in the respective user tables.
# The token is used for authentication when making API requests to the respective platforms.
# The token secret is used for OAuth 1.0a authentication with Trello.
# The tables are designed to handle both new and existing users, allowing for easy updates to token information.
def save_token(platform, platform_user_id, token, token_secret=None):
    """
    Saving or updating OAuth tokens in the database.

    :param platform: The platform for which the token is being saved.
    :param platform_user_id: The platform-specific user ID.
    :param token: The OAuth token to save.
    :param token_secret: The OAuth token secret. (for Trello OAuth 1.0a).
    :return: The platform-specific user ID.
    """
    conn = get_db_connection()
    cursor = conn.cursor()
    platform_user_id = str(platform_user_id) # Ensure platform_user_id is a string

    # Step 1: Checking if user already exists on given platform
    if platform == "github": 
        cursor.execute("SELECT id FROM github_tokens WHERE user_id = %s", (platform_user_id,))
    elif platform == "trello":
        cursor.execute("SELECT id FROM trello_tokens WHERE user_id = %s", (platform_user_id,))

    existing_user = cursor.fetchone()

    if existing_user:
        user_id = existing_user[0] # Getting the user ID of the existing user

        # Step 2: Updating existing users' tokens
        if platform == "github":
            cursor.execute(
                "UPDATE github_tokens SET token = %s, user_id = %s WHERE id = %s",
                (token, platform_user_id, user_id)
            )
            
        elif platform == "trello":
            cursor.execute(
                "UPDATE trello_tokens SET token = %s, token_secret = %s, user_id = %s WHERE id = %s",
                (token, token_secret, platform_user_id, user_id)
            )
    else:
        # No existing user. 
        # Step 3: Creating a new user entry
        if platform == "github":
            cursor.execute(
                "INSERT INTO github_tokens (user_id, token) VALUES (%s, %s)", 
                (platform_user_id, token)
            )
        elif platform == "trello":
            cursor.execute(
                "INSERT INTO trello_tokens (user_id, token, token_secret) VALUES (%s, %s, %s)", 
                (platform_user_id, token, token_secret)
            )
        
    conn.commit()
    cursor.close()
    conn.close()

    return platform_user_id


def get_token(platform, platform_user_id):
    """
    Getting OAuth tokens from the database.

    :param user_id: The user ID of the user on GitHub/Trello.
    :param platform: The platform for which the token is being retrieved. ("github" or "trello")
    :return: The OAuth access token and secret (if platform is Trello) or None.
    """
    conn = get_db_connection()
    cursor = conn.cursor()
    platform_user_id = str(platform_user_id) # Ensure platform_user_id is a string

    if platform == "github":
        cursor.execute("SELECT token FROM github_tokens WHERE user_id = %s", (platform_user_id,))
        result = cursor.fetchone()
        cursor.close()
        conn.close()
        return result[0] if result else None

    elif platform == "trello":
        cursor.execute("SELECT token, token_secret FROM trello_tokens WHERE user_id = %s", (platform_user_id,))
        result = cursor.fetchone()
        cursor.close()
        conn.close()

        if result:
            return {
                "access_token": result[0],
                "access_token_secret": result[1]
            }
        else:
            return None     
        

# github_repositories and trello_boards tables are used to store repository and board information for GitHub and Trello respectively.
# The tables include fields for user ID, repository/board ID, full name, URL, and timestamps for creation and updates.
# The user ID is a foreign key referencing the user ID in the respective user tables.
# The repository/board ID is used to uniquely identify the repository or board in the respective platform.
# The tables are designed to handle both new and existing repositories/boards, allowing for easy updates to their information.
def save_github_repo_info(user_id, repo_id, repo_full_name, url):
    """
    Saving or updating GitHub repository information in the database.

    :param user_id: The user ID of the user on GitHub.
    :param repo_id: The repository ID.
    :param repo_full_name: The full name of the repository.
    :param url: The URL of the repository.
    :return: None
    """
    try: 
        conn = get_db_connection()
        cursor = conn.cursor()
        user_id = str(user_id) # Ensure user_id is a string

        # Check if the repository already exists
        cursor.execute("SELECT repo_id FROM github_repositories WHERE repo_id = %s", (repo_id,))
        existing_repo = cursor.fetchone()

        if existing_repo:
            # Update the existing repository's information
            cursor.execute(
                "UPDATE github_repositories SET repo_full_name = %s, url = %s, updated_at = CURRENT_TIMESTAMP WHERE repo_id = %s",
                (repo_full_name, url, repo_id)
            )
            result = "Repository information updated successfully."
        else:
            # Insert new repository information
            cursor.execute(
                "INSERT INTO github_repositories (repo_id, user_id, repo_full_name, url) VALUES (%s, %s, %s, %s)",
                (repo_id, user_id, repo_full_name, url)
            )
            result = "Repository information saved successfully."

        conn.commit()
        return result

    except Exception as e:
        error_msg = f"Error saving GitHub repository info: {e}"
        logger.error(error_msg)
        return f"Database error occurred while saving GitHub repository info. {error_msg}"

    finally:
        cursor.close()
        conn.close()


def get_github_repo_info(user_id, repo_id):
    """
    Getting GitHub repository information from the database.

    :param user_id: The user ID of the user on GitHub.
    :param repo_id: The repository ID.
    :return: The repository information or None if not found.
    """
    conn = get_db_connection()
    cursor = conn.cursor()
    user_id = str(user_id) # Ensure user_id is a string

    cursor.execute("SELECT repo_full_name, url FROM github_repositories WHERE user_id = %s AND repo_id = %s", (user_id, repo_id))
    result = cursor.fetchone()
    cursor.close()
    conn.close()
    
    return {
        "repo_full_name": result[0],
        "url": result[1]
    } if result else None


def get_github_repo_name(user_id, repo_id):
    """
    Getting the GitHub repository name from the database.

    :param user_id: The user ID of the user on GitHub.
    :param repo_id: The repository ID.
    :return: The repository name or None if not found.
    """
    conn = get_db_connection()
    cursor = conn.cursor()
    user_id = str(user_id) # Ensure user_id is a string

    cursor.execute("SELECT repo_full_name FROM github_repositories WHERE user_id = %s AND repo_id = %s", (user_id, repo_id))
    result = cursor.fetchone()
    cursor.close()
    conn.close()

    return result[0] if result else None


def save_trello_board_info(user_id, board_id, board_name, url):
    """
    Saving or updating Trello board information in the database.

    :param user_id: The user ID of the user on Trello.
    :param board_id: The board ID.
    :param board_name: The name of the board.
    :param url: The URL of the board.
    :return: The result message indicating success or failure.
    """
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        user_id = str(user_id) # Ensure user_id is a string

        # Check if the board already exists
        cursor.execute("SELECT board_id FROM trello_boards WHERE board_id = %s", (board_id,))
        existing_board = cursor.fetchone()

        if existing_board:
            # Update the existing board's information
            cursor.execute(
                "UPDATE trello_boards SET board_name = %s, url = %s, updated_at = CURRENT_TIMESTAMP WHERE board_id = %s",
                (board_name, url, board_id)
            )
            result = "Board information updated successfully."
        else:
            # Insert new board information
            cursor.execute(
                "INSERT INTO trello_boards (board_id, user_id, board_name, url) VALUES (%s, %s, %s, %s)",
                (board_id, user_id, board_name, url)
            )
            result = "Board information saved successfully."

        conn.commit()
        return result
    
    except Exception as e:
        error_msg = f"Error saving Trello board info: {e}"
        logger.error(error_msg)
        return f"Database error occurred while saving Trello board info. {error_msg}"

    finally:
        cursor.close()
        conn.close()


def get_trello_board_name(user_id, board_id):
    """
    Getting Trello board information from the database.

    :param user_id: The user ID of the user on Trello.
    :param board_id: The board ID.
    :return: The board information or None if not found.
    """
    conn = get_db_connection()
    cursor = conn.cursor()
    user_id = str(user_id) # Ensure user_id is a string

    cursor.execute("SELECT board_name FROM trello_boards WHERE user_id = %s AND board_id = %s", (user_id, board_id))
    result = cursor.fetchone()
    cursor.close()
    conn.close()

    return result


# linked_projects table is used to store the mapping between GitHub repositories and Trello boards.
# The table includes fields for GitHub repository ID, Trello board ID, and timestamp for creation.
# The GitHub repository ID is a foreign key referencing the repository ID in the github_repositories table.
# The Trello board ID is a foreign key referencing the board ID in the trello_boards table.
def add_linked_project(github_repo_id, trello_board_id, linked_user_id):
    """
    Adding a linked project entry in the database.

    :param github_repo_id: The repository ID of the user on GitHub.
    :param trello_board_id: The board ID of the user on Trello.
    :return: The result message indicating success or failure.
    """
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        messages = []

        # Check if the GitHub repo is already linked
        cursor.execute("SELECT id FROM linked_projects WHERE github_repo_id = %s", (github_repo_id,))
        if cursor.fetchone():
            messages.append("GitHub repo is already linked.")

        # Check if the Trello board is already linked
        cursor.execute("SELECT id FROM linked_projects WHERE trello_board_id = %s", (trello_board_id,))
        if cursor.fetchone():
            messages.append("Trello board is already linked.")

        # Check if both are linked together
        cursor.execute("SELECT id FROM linked_projects WHERE github_repo_id = %s AND trello_board_id = %s", (github_repo_id, trello_board_id))
        if cursor.fetchone():
            messages.append("Linked project already exists.")

        # If no conflicts found, insert new linked project
        if not messages:
            cursor.execute(
                "INSERT INTO linked_projects (github_repo_id, trello_board_id, linked_user_id) VALUES (%s, %s, %s)",
                (github_repo_id, trello_board_id, linked_user_id)
            )
            messages.append("Linked project information saved successfully.")

        conn.commit()
        return messages

    except Exception as e:
        error_msg = f"Error saving linked project info: {e}"
        logger.error(error_msg)
        return f"Database error occurred while saving linked project info. {error_msg}"

    finally:
        cursor.close()
        conn.close()

    
def get_linked_projects(github_repo_id=None, trello_board_id=None):
    """
    Getting the linked projects' other platform IDs from the database.

    :param github_repo_id: The repository ID of the user on GitHub.
    :param trello_board_id: The board ID of the user on Trello.
    :return: The linked project information or None if not found.
    """
    conn = get_db_connection()
    cursor = conn.cursor()

    if github_repo_id:
        cursor.execute("SELECT trello_board_id FROM linked_projects WHERE github_repo_id = %s", (github_repo_id,))
    elif trello_board_id:
        cursor.execute("SELECT github_repo_id FROM linked_projects WHERE trello_board_id = %s", (trello_board_id,))

    result = cursor.fetchone()
    cursor.close()
    conn.close()

    return result[0] if result else None


def get_board_id_by_id(project_id):
    """
    Getting the Trello board ID from the linked project ID.
    
    :param project_id: The ID of the linked project.
    :return: The Trello board ID or None if not found.
    """
    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute("SELECT trello_board_id FROM linked_projects WHERE id = %s", (project_id,))
    result = cursor.fetchone()
    cursor.close()
    conn.close()

    return result[0] if result else None


def fetch_linked_projects(linked_user_id):
    """
    Fetching linked projects for a user based on GitHub or Trello user ID.

    :param linked_user_id: The internal linked user ID.
    :return: A list of linked projects with GitHub and Trello IDs.
    """
    conn = get_db_connection()
    cursor = conn.cursor(cursor_factory=RealDictCursor)

    try:
        cursor.execute("""
                    SELECT
                        lp.id AS id,
                        gr.repo_full_name AS "githubName",
                        tb.board_name AS "trelloName",
                        gr.url AS "githubUrl",
                        tb.url AS "trelloUrl"
                    FROM linked_projects lp
                        JOIN trello_boards tb ON lp.trello_board_id = tb.board_id
                        JOIN github_repositories gr ON lp.github_repo_id = gr.repo_id
                    WHERE lp.linked_user_id = %s
        """, (linked_user_id,))
        linked_projects = cursor.fetchall()

        return linked_projects

    except Exception as e:
        error_msg = f"Error fetching linked projects: {e}"
        logger.error(error_msg)
        return []

    finally:
        cursor.close()
        conn.close()


# trello_lists table is used to store list information for Trello.
# The table includes fields for list ID, board ID, list name, and timestamps for creation and updates.
# The board ID is a foreign key referencing the board ID in the trello_boards table.
# The list ID is used to uniquely identify the list in Trello.
# The table is designed to handle both new and existing lists, allowing for easy updates to their information.
def save_trello_list_info(list_id, board_id, list_name):
    """
    Saving or updating Trello list information in the database.

    :param list_id: The list ID.
    :param board_id: The board ID.
    :param list_name: The name of the list.
    :param url: The URL of the list.
    :return: None
    """
    try:
        conn = get_db_connection()
        cursor = conn.cursor()

        # Check if the list already exists
        cursor.execute("SELECT list_id FROM trello_lists WHERE list_id = %s", (list_id,))
        existing_list = cursor.fetchone()

        if existing_list:
            # Update the existing list's information
            cursor.execute(
                "UPDATE trello_lists SET list_name = %s updated_at = CURRENT_TIMESTAMP WHERE list_id = %s",
                (list_name, list_id)
            )
            result = "List information updated successfully."
        else:
            # Insert new list information
            cursor.execute(
                "INSERT INTO trello_lists (list_id, board_id, list_name) VALUES (%s, %s, %s)",
                (list_id, board_id, list_name)
            )
            result = "List information saved successfully."

        conn.commit()
        return result
    
    except Exception as e:
        error_msg = f"Error saving Trello list info: {e}"
        logger.error(error_msg)
        return f"Database error occurred while saving Trello list info. {error_msg}"

    finally:
        cursor.close()
        conn.close()


def get_trello_list_name(list_id):
    """
    Getting Trello list name from the database.

    :param user_id: The user ID of the user on Trello.
    :param list_id: The list ID.
    :return: The list information or None if not found.
    """
    list_id = str(list_id) # Ensure list_id is a string
    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute("SELECT list_name FROM trello_lists WHERE list_id = %s", (list_id,))
    result = cursor.fetchone()
    cursor.close()
    conn.close()

    return result[0] if result else None


def get_trello_list_by_board_id(board_id):
    """
    Getting Trello list information from the database (trello_lists table) by board ID.

    :param board_id: The board ID.
    :return: A list of dicts with list_id and list_name, or error if not found.
    """
    try: 
        conn = get_db_connection()
        cursor = conn.cursor()

        cursor.execute("""
                       SELECT list_id, list_name 
                       FROM trello_lists 
                       WHERE board_id = %s
                       """, (board_id,))
        
        rows = cursor.fetchall()

        lists = [{"list_id": row[0], "list_name": row[1]} for row in rows]
        return lists
    
    except Exception as e:
        error_msg = f"Error getting Trello list info from database: {e}"
        logger.error(error_msg)
        return "Database error occurred while getting Trello list info."

    finally:
        cursor.close()
        conn.close()


# github_issues table is used to store issue information for GitHub.
# The table includes fields for issue ID, repository ID, title, URL, state (open/closed), and timestamps for creation and updates.
# The repository ID is a foreign key referencing the repository ID in the github_repositories table.
# The issue ID is used to uniquely identify the issue in GitHub.
# The table is designed to handle both new and existing issues, allowing for easy updates to their information.
def save_github_issue_info(issue_id, repo_id, title, url, state):

    """
    Saving or updating GitHub issue information in the database.

    :param issue_id: The issue ID.
    :param repo_id: The repository ID.
    :param title: The title of the issue.
    :param url: The URL of the issue.
    :param state: The state of the issue (open/closed).
    :return: The result message indicating success or failure.
    """
    try: 
        conn = get_db_connection()
        cursor = conn.cursor()
        issue_id = str(issue_id) # Ensure issue_id is a string

        # Check if the issue already exists
        cursor.execute("SELECT issue_id FROM github_issues WHERE issue_id = %s", (issue_id,))
        existing_issue = cursor.fetchone()

        if existing_issue:
            # Update the existing issue's information
            cursor.execute(
                "UPDATE github_issues SET title = %s, state = %s, updated_at = CURRENT_TIMESTAMP WHERE issue_id = %s",
                (title, state, issue_id)
            )
            result = "Issue information updated successfully."
        else:
            # Insert new issue information
            cursor.execute(
                "INSERT INTO github_issues (issue_id, repo_id, title, url, state) VALUES (%s, %s, %s, %s, %s)",
                (issue_id, repo_id, title, url, state)
            )
            result = "Issue information saved successfully."

        conn.commit()
        return result

    except Exception as e:
        error_msg = f"Error saving GitHub issue info: {e}"
        logger.error(error_msg)
        return f"Database error occurred while saving GitHub issue info. {error_msg}"

    finally:
        cursor.close()
        conn.close()


def get_github_issue_info(issue_id):
    """
    Getting GitHub issue information from the database.

    :param issue_id: The issue ID.
    :return: The issue information or None if not found.
    """
    conn = get_db_connection()
    cursor = conn.cursor()
    issue_id = str(issue_id) # Ensure issue_id is a string

    cursor.execute("SELECT title, url, state FROM github_issues WHERE issue_id = %s", (issue_id,))
    result = cursor.fetchone()
    cursor.close()
    conn.close()

    return result


def get_github_issue_name(issue_id):
    """
    Getting the GitHub issue name from the database.

    :param issue_id: The issue ID.
    :return: The issue name or None if not found.
    """
    conn = get_db_connection()
    cursor = conn.cursor()
    issue_id = str(issue_id) # Ensure issue_id is a string

    cursor.execute("SELECT title FROM github_issues WHERE issue_id = %s", (issue_id,))
    result = cursor.fetchone()
    cursor.close()
    conn.close()

    return result[0] if result else None


def search_issue_by_name(issue_title, repo_id):
    """
    Searching for GitHub issues by title in the database.

    :param issue_title: The title of the issue to search for.
    :param repo_id: The repository ID in which to search for the issue.

    :return: A list of dictionaries containing issue_id, repo_id, title, url, and state.
    """
    try:
        conn = get_db_connection()
        cursor = conn.cursor()

        cursor.execute("""
            SELECT issue_id
            FROM github_issues
            WHERE title ILIKE %s AND repo_id = %s
        """, ('%' + issue_title + '%', repo_id))

        rows = cursor.fetchall()
        issue_ids = [row[0] for row in rows if row[0]]

        return issue_ids

    except Exception as e:
        error_msg = f"Error searching GitHub issues by name: {e}"
        logger.error(error_msg)
        return "Database error occurred while searching GitHub issues by name."

    finally:
        cursor.close()
        conn.close()


# github_pull_requests table is used to store pull request information for GitHub.
# The table includes fields for pull request ID, repository ID, title, URL, and timestamps for creation and updates.
# The repository ID is a foreign key referencing the repository ID in the github_repositories table.
# The pull request ID is used to uniquely identify the pull request in GitHub.
# The table is designed to handle both new and existing pull requests, allowing for easy updates to their information.
def save_github_pull_request_info(pr_id, repo_id, issue_id, title, number=None, url=None, state=None):
    """
    Saving or updating GitHub pull request information in the database.

    :param pr_id: The pull request ID.
    :param repo_id: The repository ID.
    :param issue_id: The issue ID associated with the pull request.
    :param title: The title of the pull request.
    :param number: The pull request number. (optional)
    :param url: The URL of the pull request. (optional)
    :param state: The state of the pull request. (optional)
    :return: The result message indicating success or failure.
    """
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        pr_id = str(pr_id) # Ensure pr_id is a string
        repo_id = str(repo_id) # Ensure repo_id is a string

        # Check if the pull request already exists
        cursor.execute("SELECT pr_id FROM github_pull_requests WHERE pr_id = %s", (pr_id,))
        existing_pr = cursor.fetchone()

        if existing_pr:
            # Update the existing pull request's information
            cursor.execute(
                "UPDATE github_pull_requests SET title = %s, updated_at = CURRENT_TIMESTAMP WHERE pr_id = %s",
                (title, pr_id)
            )
            result = "Pull request information updated successfully."
        else:
            # Insert new pull request information
            cursor.execute(
                "INSERT INTO github_pull_requests (pr_id, repo_id, issue_id, pr_number, title, url, state) VALUES (%s, %s, %s, %s, %s, %s, %s)",
                (pr_id, repo_id, issue_id, number, title, url, state)
            )
            result = "Pull request information saved successfully."

        conn.commit()
        return result

    except Exception as e:
        error_msg = f"Error saving GitHub pull request info: {e}"
        logger.error(error_msg)
        return f"Database error occurred while saving GitHub pull request info. {error_msg}"

    finally:
        cursor.close()
        conn.close()


def get_github_pull_request_issue(pr_id):
    """
    Getting GitHub pull request information from the database.

    :param pr_id: The pull request ID.
    :return: The pull request information or None if not found.
    """
    conn = get_db_connection()
    cursor = conn.cursor()
    pr_id = str(pr_id) # Ensure pr_id is a string

    cursor.execute("SELECT issue_id FROM github_pull_requests WHERE pr_id = %s", (pr_id,))
    result = cursor.fetchone()
    cursor.close()
    conn.close()

    return result[0] if result else None


def get_github_pull_request_number(issue_id):
    """
    Getting the GitHub pull request number from the database.

    :param issue_id: The issue ID associated with the pull request.
    :return: The pull request number or None if not found.
    """
    conn = get_db_connection()
    cursor = conn.cursor()
    issue_id = str(issue_id) # Ensure issue_id is a string

    cursor.execute("SELECT pr_number FROM github_pull_requests WHERE issue_id = %s", (issue_id,))
    result = cursor.fetchone()
    cursor.close()
    conn.close()

    return result[0] if result else None


def get_github_pull_request_id(issue_id):
    """
    Getting the GitHub pull request ID from the database.

    :param issue_id: The issue ID associated with the pull request.
    :return: The pull request ID or None if not found.
    """
    conn = get_db_connection()
    cursor = conn.cursor()
    issue_id = str(issue_id) # Ensure issue_id is a string

    cursor.execute("SELECT pr_id FROM github_pull_requests WHERE issue_id = %s", (issue_id,))
    result = cursor.fetchone()
    cursor.close()
    conn.close()

    return result[0] if result else None


# trello_cards table is used to store card information for Trello.
# The table includes fields for card ID, list ID, name, URL, and timestamps for creation and updates.
# The list ID is a foreign key referencing the list ID in the trello_lists table.
# The card ID is used to uniquely identify the card in Trello.
# The table is designed to handle both new and existing cards, allowing for easy updates to their information.
def save_trello_card_info(card_id, url=None, list_id=None, name=None):
    """
    Saving or updating Trello card information in the database.

    :param card_id: The card ID.
    :param list_id: The list ID to which the card belongs.
    :param name: The name of the card.
    :param url: The URL of the card.
    :return: The result message indicating success or failure.
    """
    try:
        conn = get_db_connection()
        cursor = conn.cursor()

        # Check if the card already exists
        cursor.execute("SELECT card_id FROM trello_cards WHERE card_id = %s", (card_id,))
        existing_card = cursor.fetchone()

        if existing_card:
            updates = []
            params = []

            if name:
                updates.append("name = %s")
                params.append(name)

            if list_id:
                updates.append("list_id = %s")
                params.append(list_id)

            if url:
                updates.append("url = %s")
                params.append(url)

            if updates:
                # Prepare the SQL update statement
                # Joining the updates with commas
                set_clause = ", ".join(updates) + ", updated_at = CURRENT_TIMESTAMP"
                sql = f"UPDATE trello_cards SET {set_clause} WHERE card_id = %s"
                params.append(card_id)
                cursor.execute(sql, tuple(params))
                result = "Card updated successfully."
            else:
                result = "Card already exists. No updates made."

        else:
            # Insert new card information
            cursor.execute(
                "INSERT INTO trello_cards (card_id, list_id, name, url) VALUES (%s, %s, %s, %s)",
                (card_id, list_id, name, url)
            )
            result = "Card information saved successfully."

        conn.commit()
        return result

    except Exception as e:
        error_msg = f"Error saving Trello card info: {e}"
        logger.error(error_msg)
        return f"Database error occurred while saving Trello card info. {error_msg}"

    finally:
        cursor.close()
        conn.close()


def get_trello_card_info(card_id):
    """
    Getting Trello card information from the database.

    :param user_id: The user ID of the user on Trello.
    :param card_id: The card ID.
    :return: The card information or None if not found.
    """
    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute("SELECT name, url, list_id FROM trello_cards WHERE card_id = %s", (card_id,))
    result = cursor.fetchone()
    cursor.close()
    conn.close()

    return result


def get_trello_card_list_id(card_id):
    """
    Getting the Trello card's list ID from the database.

    :param card_id: The card ID.
    :return: The list ID or None if not found.
    """
    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute("SELECT list_id FROM trello_cards WHERE card_id = %s", (card_id,))
    result = cursor.fetchone()
    cursor.close()
    conn.close()

    return result[0] if result else None


def delete_trel_card(card_id):
    """
    Deleting a Trello card from the database.

    :param card_id: The card ID to be deleted.
    :return: The result message indicating success or failure.
    """
    try:
        conn = get_db_connection()
        cursor = conn.cursor()

        # Check if the card exists
        cursor.execute("SELECT card_id FROM trello_cards WHERE card_id = %s", (card_id,))
        existing_card = cursor.fetchone()

        if existing_card:
            # Delete the card
            cursor.execute("DELETE FROM trello_cards WHERE card_id = %s", (card_id,))
            conn.commit()
            result = f"Trello card '{card_id}' deleted successfully."
        else:
            result = f"Trello card '{card_id}' not found."

        return result

    except Exception as e:
        error_msg = f"Error deleting Trello card: {e}"
        logger.error(error_msg)
        return "Database error occurred while deleting Trello card."
    
    finally:
        cursor.close()
        conn.close()


# github_webhooks and trello_webhooks tables are used to store webhook information for GitHub and Trello respectively.
# The tables include fields for user ID, webhook ID, repository/board ID, and timestamps for creation and updates.
# The user ID is a foreign key referencing the user ID in the respective user tables.
def add_platform_webhook(platform, webhook_id, webhook_secret, repo_id=None, board_id=None):
    """
    Adding a platform webhook to the database.

    :param platform: The platform for which the webhook is being added.
    :param webhook_id: The webhook ID.
    :param webhook_secret: The webhook secret.
    :param repo_id: The repository ID (for GitHub webhooks).
    :param board_id: The board ID (for Trello webhooks).
    :return: The result message indicating success or failure.
    """
    try:
        conn = get_db_connection()
        cursor = conn.cursor()

        # Checking if webhook already exists on given platform
        if platform == "github":
            cursor.execute("SELECT repo_id FROM github_webhooks WHERE repo_id = %s", (repo_id,))
        elif platform == "trello":
            cursor.execute("SELECT board_id FROM trello_webhooks WHERE board_id = %s", (board_id,))
        
        existing_webhook = cursor.fetchone()

        if existing_webhook:
            result = "Webhook already exists."
        else:
            # Inserting new webhook information
            if platform == "github":
                cursor.execute(
                    "INSERT INTO github_webhooks (webhook_id, webhook_secret, repo_id) VALUES (%s, %s, %s)",
                    (webhook_id, webhook_secret, repo_id)
                )
                result = "GitHub webhook added successfully."
            elif platform == "trello":
                cursor.execute(
                    "INSERT INTO trello_webhooks (webhook_id, webhook_secret, board_id) VALUES (%s, %s, %s)",
                    (webhook_id, webhook_secret, board_id)
                )
                result = "Trello webhook added successfully."
            else:
                raise ValueError("Invalid platform specified. Use 'github' or 'trello'.")

        conn.commit()
        return result

    except Exception as e:
        error_msg = f"Error adding platform webhook: {e}"
        logger.error(error_msg)
        return "Database error occurred while adding platform webhook."
    
    finally:
        cursor.close()
        conn.close()


def get_platform_webhook(platform, webhook_id):
    """
    Getting a platform webhook from the database.

    :param platform: The platform for which the webhook is being retrieved.
    :param user_id: The user ID of the user on the platform.
    :param webhook_id: The webhook ID.
    :return: The webhook information or None if not found.
    """
    conn = get_db_connection()
    cursor = conn.cursor()

    if platform == "github":
        cursor.execute("SELECT repo_id FROM github_webhooks WHERE webhook_id = %s", (webhook_id))
    elif platform == "trello":
        cursor.execute("SELECT board_id FROM trello_webhooks WHERE webhook_id = %s", (webhook_id))
    else:
        raise ValueError("Invalid platform specified. Use 'github' or 'trello'.")

    result = cursor.fetchone()
    cursor.close()
    conn.close()

    return result[0] if result else None


def get_platform_webhook_secret(platform, repo_id=None, board_id=None):
    """
    Getting the webhook secret for a given platform and repository ID.

    :param platform: The platform for which the webhook secret is being retrieved.
    :param repo_id: The repository ID.
    :return: The webhook secret or None if not found.
    """
    conn = get_db_connection()
    cursor = conn.cursor()
    repo_id = str(repo_id) # Ensure repo_id is a string
    board_id = str(board_id) # Ensure board_id is a string

    if platform == "github":
        cursor.execute("SELECT webhook_secret FROM github_webhooks WHERE repo_id = %s", (repo_id,))
    elif platform == "trello":
        cursor.execute("SELECT webhook_secret FROM trello_webhooks WHERE board_id = %s", (board_id,))
    else:
        raise ValueError("Invalid platform specified. Use 'github' or 'trello'.")

    result = cursor.fetchone()
    cursor.close()
    conn.close()

    return result[0] if result else None


def check_if_webhook_exists(platform, repo_id=None, board_id=None):
    """
    Checking if a webhook exists for a given platform and repository or board ID.

    :param platform: The platform for which the webhook is being checked.
    :param repo_id: The repository ID (for GitHub webhooks).
    :param board_id: The board ID (for Trello webhooks).
    :return: The webhook ID if found, None otherwise.
    """
    conn = get_db_connection()
    cursor = conn.cursor()

    if platform == "github":
        cursor.execute("SELECT webhook_id FROM github_webhooks WHERE repo_id = %s", (repo_id,))
    elif platform == "trello":
        cursor.execute("SELECT webhook_id FROM trello_webhooks WHERE board_id = %s", (board_id,))
    else:
        raise ValueError("Invalid platform specified. Use 'github' or 'trello'.")

    result = cursor.fetchone()
    cursor.close()
    conn.close()

    return result[0] if result else None


def delete_trel_webhook(board_id):
    """
    Deleting a Trello webhook from the database.

    :param board_id: The board ID for which the webhook is being deleted.
    :return: The result message indicating success or failure.
    """
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        board_id = str(board_id) # Ensure board_id is a string

        # Check if the webhook exists
        cursor.execute("SELECT webhook_id FROM trello_webhooks WHERE board_id = %s", (board_id,))
        existing_webhook = cursor.fetchone()

        if existing_webhook:
            # Delete the webhook
            cursor.execute("DELETE FROM trello_webhooks WHERE board_id = %s", (board_id,))
            conn.commit()
            result = "Trello webhook deleted successfully."
        else:
            result = "Trello webhook does not exist."

        return result

    except Exception as e:
        error_msg = f"Error deleting Trello webhook: {e}"
        logger.error(error_msg)
        return "Database error occurred while deleting Trello webhook."

    finally:
        cursor.close()
        conn.close()


# issue_card_links table is used to store the mapping between GitHub issues and Trello cards.
# The table includes fields for GitHub issue ID, Trello card ID, and timestamps for creation and updates.
# The table is designed to handle both new and existing mappings, allowing for easy updates to their information.
# The mapping is used to link issues and cards for synchronisation purposes.
def add_or_update_issue_card_link(issue_id, card_id):
    """
    Adding or updating a mapping between a GitHub issue and a Trello card.

    :param issue_id: The GitHub issue ID.
    :param card_id: The Trello card ID.
    :return: The result message indicating success or failure.
    """
    try: 
        conn = get_db_connection()
        cursor = conn.cursor()
        issue_id = str(issue_id) # Ensure issue_id is a string

        # Check if the mapping already exists
        cursor.execute(
            "SELECT id FROM issue_card_links WHERE github_issue_id = %s AND trello_card_id = %s",
            (issue_id, card_id)
        )
        existing_mapping = cursor.fetchone()

        if existing_mapping:
            # Update the existing mapping
            cursor.execute(
                """
                UPDATE issue_card_links 
                SET updated_at = CURRENT_TIMESTAMP 
                WHERE github_issue_id = %s AND trello_card_id = %s
                """,
                (issue_id, card_id)
            )
            result = "Issue-Card link updated successfully."
        else:
            # Insert a new mapping
            cursor.execute(
                """
                INSERT INTO issue_card_links (github_issue_id, trello_card_id) 
                VALUES (%s, %s)
                """,
                (issue_id, card_id)
            )
            result = "Issue-Card link added successfully."

        conn.commit()
        return result

    except Exception as e:
        error_msg = f"Error adding/updating issue-card link: {e}"
        logger.error(error_msg)
        return "Database error occurred while adding/updating issue-card link."
    
    finally:
        cursor.close()
        conn.close()


def get_linked_card_by_issue(github_issue_id):
    """
    Getting the Trello card ID linked to a GitHub issue.

    :param github_issue_id: The GitHub issue ID.
    :return: The Trello card ID or None if not found.
    """
    github_issue_id = str(github_issue_id) # Ensure github_issue_id is a string

    conn = get_db_connection()
    cursor = conn.cursor()
    github_issue_id = str(github_issue_id) # Ensure github_issue_id is a string

    cursor.execute("SELECT trello_card_id FROM issue_card_links WHERE github_issue_id = %s", (github_issue_id,))
    result = cursor.fetchone()
    cursor.close()
    conn.close()

    return result[0] if result else None


def get_linked_issue_by_card(trello_card_id):
    """
    Getting the GitHub issue ID linked to a Trello card.

    :param trello_card_id: The Trello card ID.
    :return: The GitHub issue ID or None if not found.
    """
    trello_card_id = str(trello_card_id) # Ensure trello_card_id is a string

    conn = get_db_connection()
    cursor = conn.cursor()
    trello_card_id = str(trello_card_id) # Ensure trello_card_id is a string

    cursor.execute("SELECT github_issue_id FROM issue_card_links WHERE trello_card_id = %s", (trello_card_id,))
    result = cursor.fetchone()
    cursor.close()
    conn.close()

    return result[0] if result else None


# list_status_mappings table is used to store the mapping between Trello lists and GitHub issue states.
# The table includes fields for Trello list ID, GitHub issue state, and timestamps for creation and updates.
# The table is designed to handle both new and existing mappings, allowing for easy updates to their information.
# The mapping is used to synchronise the status of issues and cards between the two platforms.
def add_list_status_mapping(linked_user_id, board_id, mappings: dict):
    """
    Add or update mappings between Trello lists (on a given board) and GitHub issue states.
    
    :param linked_user_id: The ID of the linked user.
    :param board_id: The ID of the Trello board the lists belong to.
    :param mappings: A dictionary mapping Trello list IDs to GitHub issue states {list_id: status}.
    :return: The result message indicating success or failure.
    """
    board_id = str(board_id)  # Ensure board_id is a string

    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        valid_mappings = 0

        for list_id, status in mappings.items():
            if status is None:
                logger.warning(f"List ID {list_id} has no status. Skipping.")
                continue

            cursor.execute(
                """
                INSERT INTO list_status_mappings 
                    (linked_user_id, board_id, list_id, status) 
                VALUES (%s, %s, %s, %s)
                ON CONFLICT (linked_user_id, list_id) DO UPDATE
                SET 
                    status = EXCLUDED.status, 
                    board_id = EXCLUDED.board_id,
                    updated_at = CURRENT_TIMESTAMP;
                """,
                (linked_user_id, board_id, list_id, status)
            )
            valid_mappings += 1
        
        conn.commit()

        if valid_mappings == 0:
            return "No valid list-status mappings were added to the database."
        return f"{valid_mappings} list-status mappings added or updated successfully."
    
    except Exception as e:
        error_msg = f"Error adding/updating list-status mapping: {e}"
        logger.error(error_msg)
        return "Database error occurred while adding/updating list-status mapping."
    
    finally:
        cursor.close()
        conn.close()


def get_list_status_mapping(linked_user_id, board_id):
    """
    Fetch all list→status mappings for a user, including board IDs.

    :param linked_user_id: The ID of the linked user.
    :param board_id: The ID of the Trello board.
    :return: List of dicts: [{ "board_id": ..., "list_id": ..., "status": ... }, ...]
    """
    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute("""
                SELECT list_id, status 
                FROM list_status_mappings 
                WHERE linked_user_id = %s AND board_id = %s
                """, (linked_user_id, board_id))
    mappings = cursor.fetchall()
    cursor.close()
    conn.close()

    return [
        {"list_id": row[0], "status": row[1]} 
        for row in mappings
    ]


def get_list_mapping(linked_user_id, status, board_id):
    """
    Given a user, a status and a board, return the Trello list ID.

    :param linked_user_id: The ID of the linked user.
    :param status: The status of the list/GitHub issue.
    :param board_id: The ID of the Trello board.
    :return: The list ID or None if not found.
    """
    board_id = str(board_id)  # Ensure board_id is a string

    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute("SELECT list_id FROM list_status_mappings WHERE linked_user_id = %s AND status = %s AND board_id = %s", (linked_user_id, status, board_id))
   
    result = cursor.fetchone()
    cursor.close()
    conn.close()

    return result[0] if result else None


def get_list_status(linked_user_id, list_id):
    """
    Given a user and a list ID, return its mapped status.

    :param linked_user_id: The ID of the linked user.
    :param list_id: The Trello list ID.
    :return: The status of the list or None if not found.
    """
    list_id = str(list_id)  # Ensure list_id is a string

    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute("SELECT status FROM list_status_mappings WHERE linked_user_id = %s AND list_id = %s", (linked_user_id, list_id))

    result = cursor.fetchone()
    cursor.close()
    conn.close()

    return result[0] if result else None


def get_to_do_list(linked_user_id, board_id):
    """
    Getting the 'To Do' list ID for a given board based on the linked user ID.

    :param linked_user_id: The ID of the linked user.
    :param board_id: The board ID.
    :return: The 'To Do' list ID or None if not found.
    """
    board_id = str(board_id)  # Ensure board_id is a string

    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute("SELECT list_id FROM list_status_mappings WHERE linked_user_id = %s AND status = 'To Do' AND board_id = %s", (linked_user_id, board_id))

    result = cursor.fetchone()
    cursor.close()
    conn.close()

    return result[0] if result else None


def get_backlog_list(linked_user_id, board_id):
    """
    Getting the 'Backlog' list ID for a given board based on the linked user ID.

    :param linked_user_id: The ID of the linked user.
    :param board: The board ID.
    :return: The 'Backlog' list ID or None if not found.
    """
    board_id = str(board_id)  # Ensure board_id is a string

    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute("SELECT list_id FROM list_status_mappings WHERE linked_user_id = %s AND status = 'Backlog' AND board_id = %s", (linked_user_id, board_id))

    result = cursor.fetchone()
    cursor.close()
    conn.close()

    return result[0] if result else None


def get_in_progress_list(linked_user_id, board_id):
    """
    Getting the 'In Progress' list ID for a given board based on the linked user ID.

    :param linked_user_id: The ID of the linked user.
    :param board_id: The board ID.
    :return: The 'In Progress' list ID or None if not found.
    """
    board_id = str(board_id)  # Ensure board_id is a string

    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute("SELECT list_id FROM list_status_mappings WHERE linked_user_id = %s AND status = 'Doing' AND board_id = %s", (linked_user_id, board_id))

    result = cursor.fetchone()
    cursor.close()
    conn.close()

    return result[0] if result else None


def get_in_review_list(linked_user_id, board_id):
    """
    Getting the 'In Review' list ID for a given board based on the linked user ID.

    :param linked_user_id: The ID of the linked user.
    :param board_id: The board ID.
    :return: The 'In Review' list ID or None if not found.
    """
    board_id = str(board_id)  # Ensure board_id is a string

    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute("SELECT list_id FROM list_status_mappings WHERE linked_user_id = %s AND status = 'In Review' AND board_id = %s", (linked_user_id, board_id))

    result = cursor.fetchone()
    cursor.close()
    conn.close()

    return result[0] if result else None


def save_platform_comments(platform, comment_id, comment_text, comment_url=None, issue_id=None, card_id=None):
    """
    Saving and updating a comment to the database for a given platform.

    :param platform: The platform for which the comment is being added.
    :param comment_id: The comment ID.
    :param comment_text: The text of the comment.
    :param comment_url: The URL of the comment (if applicable [GitHub only]).
    :param issue_id: The GitHub issue ID (if applicable).
    :param card_id: The Trello card ID (if applicable).
    :return: The result message indicating success or failure.
    """
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        comment_id = str(comment_id)  # Ensure comment_id is a string
        comment_text = str(comment_text)  # Ensure comment_text is a string
        if comment_url:
            comment_url = str(comment_url)  # Ensure comment_url is a string

        # Check if the comment already exists
        if platform == "github":
            cursor.execute("SELECT comment_id FROM github_comments WHERE comment_id = %s", (comment_id,))
        elif platform == "trello":
            cursor.execute("SELECT comment_id FROM trello_comments WHERE comment_id = %s", (comment_id,))

        existing_comment = cursor.fetchone()

        if existing_comment:
            # Update the existing comment's text
            if platform == "github":
                cursor.execute(
                    "UPDATE github_comments SET comment_text = %s, updated_at = CURRENT_TIMESTAMP WHERE comment_id = %s",
                    (comment_text, comment_id)
                )
                result = "GitHub comment updated successfully."
            elif platform == "trello":
                cursor.execute(
                    "UPDATE trello_comments SET comment_text = %s, updated_at = CURRENT_TIMESTAMP WHERE comment_id = %s",
                    (comment_text, comment_id)
                )
                result = "Trello comment updated successfully."
        
        else:
            # Insert new comment information
            if platform == "github":
                cursor.execute(
                    "INSERT INTO github_comments (comment_id, comment_text, comment_url, issue_id) VALUES (%s, %s, %s, %s)",
                    (comment_id, comment_text, comment_url, issue_id)
                )
                result = "GitHub comment added successfully."
            elif platform == "trello":
                cursor.execute(
                    "INSERT INTO trello_comments (comment_id, comment_text, card_id) VALUES (%s, %s, %s)",
                    (comment_id, comment_text, card_id)
                )
                result = "Trello comment added successfully."

        conn.commit()
        return result

    except Exception as e:
        error_msg = f"Error adding platform comment: {e}"
        logger.error(error_msg)
        return "Database error occurred while adding platform comment."
    
    finally:
        cursor.close()
        conn.close()


def get_platform_comments(platform, comment_id):
    """
    Getting a comment from the database for a given platform.

    :param platform: The platform for which the comment is being retrieved.
    :param comment_id: The comment ID.
    :return: The comment text or None if not found.
    """
    conn = get_db_connection()
    cursor = conn.cursor()
    comment_id = str(comment_id)  # Ensure comment_id is a string

    if platform == "github":
        cursor.execute("SELECT comment_text FROM github_comments WHERE comment_id = %s", (comment_id,))
    elif platform == "trello":
        cursor.execute("SELECT comment_text FROM trello_comments WHERE comment_id = %s", (comment_id,))
    else:
        raise ValueError("Invalid platform specified. Use 'github' or 'trello'.")

    result = cursor.fetchone()
    cursor.close()
    conn.close()

    return result[0] if result else None


def save_comments_link(github_comment_id, trello_comment_id):
    """
    Saving a link between a GitHub comment and a Trello comment.

    :param github_comment_id: The GitHub comment ID.
    :param trello_comment_id: The Trello comment ID.
    :return: The result message indicating success or failure.
    """
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        github_comment_id = str(github_comment_id)  # Ensure github_comment_id is a string
        trello_comment_id = str(trello_comment_id)  # Ensure trello_comment_id is a string

        # Check if the link already exists
        cursor.execute(
            "SELECT id FROM comments_links WHERE github_comment_id = %s AND trello_comment_id = %s",
            (github_comment_id, trello_comment_id)
        )
        existing_link = cursor.fetchone()

        if existing_link:
            result = "Comment link already exists."
        else:
            # Insert new link information
            cursor.execute(
                "INSERT INTO comments_links (github_comment_id, trello_comment_id) VALUES (%s, %s)",
                (github_comment_id, trello_comment_id)
            )
            result = "Comment link added successfully."

        conn.commit()
        return result

    except Exception as e:
        error_msg = f"Error saving comments link: {e}"
        logger.error(error_msg)
        return f"Database error occurred while saving comments link. {error_msg}"

    finally:
        cursor.close()
        conn.close()


def get_comments_link(github_comment_id=None, trello_comment_id=None):
    """
    Getting the linked comment ID between a GitHub comment and a Trello comment.
    Either github_comment_id or trello_comment_id must be provided. 
    This function will return the linked comment ID  of the other platform if found.

    :param github_comment_id: The GitHub comment ID.
    :param trello_comment_id: The Trello comment ID.
    :return: The linked comment ID or None if not found.
    """
    conn = get_db_connection()
    cursor = conn.cursor()
    github_comment_id = str(github_comment_id)  # Ensure github_comment_id is a string
    trello_comment_id = str(trello_comment_id)  # Ensure trello_comment_id is a string

    if github_comment_id:
        cursor.execute("SELECT trello_comment_id FROM comments_links WHERE github_comment_id = %s", (github_comment_id,))
    elif trello_comment_id:
        cursor.execute("SELECT github_comment_id FROM comments_links WHERE trello_comment_id = %s", (trello_comment_id,))
    else:
        raise ValueError("Either github_comment_id or trello_comment_id must be provided.")

    result = cursor.fetchone()
    cursor.close()
    conn.close()

    return result[0] if result else None


init_db()