from os import link
from flask import Blueprint, jsonify, request
from database.database import add_linked_project, add_linked_user, add_list_status_mapping, fetch_linked_projects, get_board_id_by_id, get_linked_user_id_github, get_linked_user_id_trello, get_list_status_mapping, get_trello_list_by_board_id, save_github_repo_info, save_trello_board_info
from api.logger_config import get_logger

linkloop_api = Blueprint("linkloop_api", __name__)

# Logging configuration
logger = get_logger("linkloop_api", "linkloop_api.log")


@linkloop_api.route("/linkloop/board/<board_id>/guess-mappings", methods=["POST"])
def generate_initial_mappings(board_id):
    """
    Generate initial mappings for a specific board.
    
    :param board_id: The board ID.
    :return: A JSON response containing the initial mappings for the specified board.
    """
    try:
        github_user_id = request.headers.get("github-user-id")
        trello_user_id = request.headers.get("trello-user-id")

        if not github_user_id or not trello_user_id:
            raise ValueError("POST - /linkloop/board/<board_id>/guess-mappings: Missing required headers: github-user-id, trello-user-id")
        
        linked_user_id = get_linked_user_id_trello(github_user_id)

        # Step 1: Get all lists for the board
        lists = get_trello_list_by_board_id(board_id)

        # Step 2: Build the initial mappings with guesses
        guessed_mappings = {
            trello_list["list_id"]: guess_status_from_list_name(trello_list["list_name"]) 
            for trello_list in lists
            if trello_list.get("list_name") and trello_list.get("list_id")
        }

        # Step 3: Save the guessed mappings to the database
        db_response = add_list_status_mapping(linked_user_id, board_id, guessed_mappings)

        logger.info(f"POST - /linkloop/board/<board_id>/guess-mappings: Guessed mappings: {guessed_mappings}")
        logger.info(f"POST - /linkloop/board/<board_id>/guess-mappings: Database response: {db_response}")

        return jsonify({
            "message": "Guessed mappings saved successfully", 
            "mappings": guessed_mappings,
            "database message": db_response,
            }), 200

    except Exception as e:
        error_msg = f"Error generating initial mappings: {str(e)}"
        logger.error(error_msg)
        return jsonify({"error": error_msg}), 400


def guess_status_from_list_name(list_name):
    """
    HELPER FUNCTION
      - Guesses the status of a Trello list based on its name.
      
    :param list_name: The name of the Trello list.
    :return: The guessed status of the list.
    """
    name = list_name.lower()

    if any (keyword in name for keyword in ["done", "completed", "finished", "resolved", "closed"]):
        return "Done"
    elif any (keyword in name for keyword in ["testing", "test", "qa", "in qa"]):
        return "Testing"
    elif any (keyword in name for keyword in ["in review", "review", "reviewing"]):
        return "In Review"
    elif any (keyword in name for keyword in ["in progress", "doing", "working", "active", "in development"]):
        return "Doing"
    elif any (keyword in name for keyword in ["to do", "to-do", "sprint backlog", "pending", "waiting"]):
        return "To Do"
    elif any (keyword in name for keyword in ["backlog", "future", "later", "not started"]):
        return "Backlog"

    return None
    

@linkloop_api.route("/linkloop/board/<board_id>/lists", methods=["GET"])
def fetch_lists(board_id):
    """
    Get all lists for a specific board.

    :param board_id: The board ID.
    :return: A JSON response containing the lists for the specified board.
    """
    try: 
        logger.info(f"GET - /linkloop/board/<board_id>/lists: Received request to get lists for board ID: {board_id}")
        lists = get_trello_list_by_board_id(board_id)

        if not lists:
            logger.warning(f"GET - /linkloop/board/<board_id>/lists: No lists found for board ID: {board_id}")
            raise LookupError(f"No lists found for board ID: {board_id}")
        
        return jsonify(lists), 200
    
    except Exception as e:
        error_msg = f"Error retrieving lists from the database: {str(e)}"
        logger.error(error_msg)
        return jsonify({"error": error_msg}), 404
    

@linkloop_api.route("/linkloop/board/<board_id>/mappings", methods=["GET"])
def get_board_mappings(board_id):
    """
    Get all mappings for a specific board.

    :param board_id: The board ID.
    :return: A JSON response containing the mappings for the specified board.
    """
    try:
        github_user_id = request.headers.get("github-user-id")
        trello_user_id = request.headers.get("trello-user-id")

        logger.info(f"GET - /linkloop/board/<board_id>/mappings: Received request to get mappings for board ID: {board_id}")
        logger.info(f"GET - /linkloop/board/<board_id>/mappings: GitHub User ID: {github_user_id}, Trello User ID: {trello_user_id}")

        if not github_user_id or not trello_user_id:
            raise ValueError("GET - /linkloop/board/<board_id>/mappings: Missing required headers: github-user-id, trello-user-id")
        
        linked_user_id = get_linked_user_id_trello(github_user_id)
        mappings = get_list_status_mapping(linked_user_id, board_id)

        return jsonify(mappings), 200

    except Exception as e:
        error_msg = f"Error retrieving list mappings from the database: {str(e)}"
        logger.error(error_msg)
        return jsonify({"error": error_msg}), 404


@linkloop_api.route("/linkloop/mappings", methods=["POST"])
def save_list_mappings():
    try:
        github_user_id = request.headers.get("github-user-id")
        trello_user_id = request.headers.get("trello-user-id")
        board_id = request.headers.get("board-id")
        
        if not github_user_id or not trello_user_id:
            logger.error("POST - /linkloop/mappings: Missing required headers")
            raise ValueError("POST - /linkloop/mappings: Missing required headers: github-user-id, trello-user-id")

        data = request.get_json()
        logger.info(f"Received request to save list mappings: {data}")
        mappings = data.get("mappings") # {list_id: status}
        
        if not mappings:
            raise ValueError("POST - /linkloop/mappings: Missing required field: mappings")

        linked_user_id = get_linked_user_id_trello(github_user_id)
        if not linked_user_id:
            raise LookupError("POST - /linkloop/mappings: No linked user found for the provided GitHub and Trello user IDs")
        
        db_response = add_list_status_mapping(linked_user_id, board_id, mappings)
        return jsonify({"message": db_response}), 200
    
    except Exception as e:
        error_msg = f"Error saving list mappings: {str(e)}"
        logger.error(error_msg)
        return jsonify({"error": error_msg}), 400


@linkloop_api.route("/linkloop/repo", methods=["POST"])
def save_repo():
    """
    Save the repository information to the database.
    
    :return: A JSON response indicating success or failure.
    """
    try:
        github_user_id = request.headers.get("user-id")

        data = request.get_json()
        logger.info(f"Received request to save repository: {data}")
        
        repo_id = data.get("repo_id")
        repo_name = data.get("repo_name")
        repo_url = data.get("repo_url")
        
        if not github_user_id or not repo_id or not repo_name or not repo_url:
            logger.error("POST - /linkloop/repo: Missing required fields")
            raise ValueError("POST - /linkloop/repo: Missing required fields: github_user_id, repo_id, repo_name, repo_url")

        # Save the repository information to the database
        db_response = save_github_repo_info(github_user_id, repo_id, repo_name, repo_url)
        logger.info(f"POST - /linkloop/repo: Database response: {db_response}")

        return jsonify({"message": db_response}), 200
    
    except Exception as e:
        error_msg = f"Error saving repository information: {str(e)}"
        logger.error(error_msg)
        return jsonify({"error": error_msg}), 400


@linkloop_api.route("/linkloop/board", methods=["POST"])
def save_board():
    """
    Save the board information to the database.
    
    :return: A JSON response indicating success or failure.
    """
    try:
        trello_user_id = request.headers.get("user-id")
        
        data = request.get_json()
        logger.info(f"Received request to save board: {data}")

        board_id = data.get("board_id")
        board_name = data.get("board_name")
        board_url = data.get("board_url")
        
        if not trello_user_id or not board_id or not board_name or not board_url:
            logger.error("POST - /linkloop/board: Missing required fields")
            raise ValueError("POST - /linkloop/board: Missing required fields: trello_user_id, board_id, board_name, board_url")

        # Save the board information to the database
        db_response = save_trello_board_info(trello_user_id, board_id, board_name, board_url)
        logger.info(f"POST - /linkloop/board: Database response: {db_response}")

        return jsonify({"message": db_response}), 200
    
    except Exception as e:
        error_msg = f"Error saving board information: {str(e)}"
        logger.error(error_msg)
        return jsonify({"error": error_msg}), 400
    

@linkloop_api.route("/linkloop/link", methods=["POST"])
def link_repo_and_board():
    """
    Link a GitHub repository and a Trello board.

    :return: A JSON response indicating success or failure.
    """
    try:
        github_user_id = request.headers.get("github-user-id")
        trello_user_id = request.headers.get("trello-user-id")

        if not github_user_id or not trello_user_id:
            raise ValueError("POST - /linkloop/link: Missing required headers: github-user-id, trello-user-id")

        data = request.get_json()
        logger.info(f"Received request to link GitHub repository and Trello board: {data}")

        repo_id = data.get("repo_id")
        board_id = data.get("board_id")

        linked_user_id = get_linked_user_id_trello(github_user_id)
        if not linked_user_id:
            linked_user_id = get_linked_user_id_github(trello_user_id)
            if not linked_user_id:
                raise LookupError("GET - /linkloop/link: No linked user found for the provided GitHub and Trello user IDs")

        logger.info(f"Linking GitHub repository '{repo_id}' with Trello board '{board_id}'")
        db_response = add_linked_project(repo_id, board_id, linked_user_id)
        logger.info(f"POST - /linkloop/link: Database response: {db_response}")

        return jsonify({"message": db_response}), 200

    except Exception as e:
        error_msg = f"Error linking repository and board: {str(e)}"
        logger.error(error_msg)
        return jsonify({"error": error_msg}), 400
    

@linkloop_api.route("/linkloop/linked-projects", methods=["GET"])
def get_linked_projects():
    """
    Get all linked projects for the user.

    :return: A JSON response containing the linked projects.
    """
    try:
        github_user_id = request.headers.get("github-user-id")
        trello_user_id = request.headers.get("trello-user-id")

        if not github_user_id and not trello_user_id:
            raise ValueError("GET - /linkloop/linked-projects: Missing required header: github-user-id or trello-user-id")
        
        linked_user_id = get_linked_user_id_trello(github_user_id)
        if not linked_user_id:
            linked_user_id = get_linked_user_id_github(trello_user_id)
            if not linked_user_id:
                raise LookupError("GET - /linkloop/linked-projects: No linked user found for the provided GitHub and Trello user IDs")

        linked_projects = fetch_linked_projects(linked_user_id)
        logger.info(f"GET - /linkloop/linked-projects: Found linked projects: {linked_projects}")

        return jsonify(linked_projects), 200

    except Exception as e:
        error_msg = f"Error fetching linked projects: {str(e)}"
        logger.error(error_msg)
        return jsonify({"error": error_msg}), 400
    

@linkloop_api.route("/linkloop/projects/<project_id>", methods=["GET"])
def get_board_id(project_id):
    """
    Get the board ID of a linked project by its ID.

    :param project_id: The ID of the linked project.
    :return: A JSON response containing the project details.
    """
    try:
        logger.info(f"GET - /linkloop/projects/{project_id}: Received request to get project details for project ID: {project_id}")
        board_id = get_board_id_by_id(project_id)
        if not board_id:
            raise LookupError(f"GET - /linkloop/projects/{project_id}: No board found for project ID: {project_id}")

        logger.info(f"GET - /linkloop/projects/{project_id}: Found board ID: {board_id}")
        return jsonify({ "board_id": board_id }), 200

    except Exception as e:
        error_msg = f"Error fetching project details: {str(e)}"
        logger.error(error_msg)
        return jsonify({"error": error_msg}), 400


# Adding linked users to the database
@linkloop_api.route("/linkloop/link_users", methods=["POST"])
def link_users():
    """
    Saving users from different platforms (GitHub and Trello) to the same table in the database.
    :return: JSON response indicating success or failure.
    """
    try:
        data = request.json
        github_user_id = data.get("github_user_id")
        trello_user_id = data.get("trello_user_id")

        if not github_user_id or not trello_user_id:
            logger.error("POST - /linkloop/link_users: Missing required fields in request body: github_user_id and/or trello_user_id")
            raise ValueError("Missing required fields in request body: github_user_id and/or trello_user_id")

        result = add_linked_user(github_user_id, trello_user_id)

        if result == "Linked user information saved successfully.":
            logger.info("POST - /linkloop/link_users: Linked user information saved successfully")
            return jsonify({"message": result}), 201
        
        elif result == "Linked user already exists.":
            logger.info("POST - /linkloop/link_users: Linked user already exists")
            return jsonify({"message": result}), 200
        
        else:
            logger.error("POST - /linkloop/link_users: Failed to save linked user information")
            raise ValueError("Failed to save linked user information")

    except Exception as e:
        return jsonify({"error": str(e)}), 500
