from collections import defaultdict
from datetime import datetime
from requests_oauthlib import OAuth1Session
from flask import Blueprint, jsonify, request, current_app as app, url_for
from urllib.parse import urlencode
import os
from dotenv import load_dotenv
from database.database import add_platform_webhook, check_if_webhook_exists, delete_trel_card, delete_trel_webhook, get_token, add_or_update_issue_card_link, get_trello_board_name, get_user_info, save_comments_link, save_platform_comments, save_trello_board_info, save_trello_card_info, save_trello_list_info
from api.logger_config import get_logger
from api.cache import skip_cache


trello_api = Blueprint("trello_api", __name__)
TRELLO_API_BASE_URL="https://api.trello.com/1"
# BACKEND_URL = ""  # Local development URL (MUST BE HTTPS)
BACKEND_URL = "https://fyp-h2cs.onrender.com"  # Production URL

# Loading environment variables from .env file
load_dotenv()

# Trello API Key + Secret from environment variables
TRELLO_API_KEY=os.getenv("TRELLO_CLIENT_ID")
TRELLO_API_SECRET=os.getenv("TRELLO_CLIENT_SECRET")

# Trello template board IDs from environment variables
TRELLO_KANBAN_BOARD_TEMPLATE_ID=os.getenv("TRELLO_KANBAN_BOARD_TEMPLATE_ID")
TRELLO_SCRUM_BOARD_TEMPLATE_ID=os.getenv("TRELLO_SCRUM_BOARD_TEMPLATE_ID")

# Logging configuration
logger = get_logger("trello.api", "trello_api.log")
# TODO: Logging for all API requests

def get_trello_access_token(user_id):
    """
    HELPER FUNCTION 
      - Getting Trello Token from the database.

    :param user_id: The user ID of the user.
    :return: The Trello OAuth token for the user.
    """
    try:
        trello_tokens = get_token("trello", user_id)

        if not trello_tokens:
            logger.error(f"No Trello OAuth token found for user {user_id}. Please log in again.")
            raise LookupError({"error": "No Trello OAuth token found. Please log in."})
        
        return trello_tokens["access_token"], trello_tokens["access_token_secret"]
    
    except Exception as e:
        error_msg = f"Error retrieving Trello OAuth access tokens: {str(e)}"
        logger.error(error_msg)
        return jsonify({"error": error_msg}), 500


def make_trello_request(user_id, method, endpoint, params=None, data=None, files=None):
    """
    HELPER FUNCTION 
      - Makes a request to the Trello API.

    :param user_id: The user ID of the user.
    :param method: The HTTP method to use (GET, POST, PUT, DELETE).
    :param endpoint: The endpoint to hit on the Trello API.
    :param params: The query parameters to send with the request.
    :param data: JSON-serializable body (for POST/PUT without files).
    :param files: multipart files dict (for attachments).
    :return: (parsed_json, status_code)
    """
    try:
        access_token, access_token_secret = get_trello_access_token(user_id)
        
        url = f"{TRELLO_API_BASE_URL}/{endpoint}"

        # OAuth1Session to ensure proper authentication
        oauth = OAuth1Session(
            TRELLO_API_KEY,
            client_secret=TRELLO_API_SECRET,
            resource_owner_key=access_token,
            resource_owner_secret=access_token_secret,
        )

        # Making the API request with the specified HTTP method
        if method == "GET":
            response = oauth.get(url, params=params)
        elif method in ("POST", "PUT"):
            if files:
                # multipart upload
                response = getattr(oauth, method.lower())(url, params=params, files=files)
            else:
                # JSON payload
                response = getattr(oauth, method.lower())(url, params=params, json=data)
        elif method == "DELETE":
            response = oauth.delete(url, params=params)
        else:
            logger.error(f"Invalid HTTP method: {method}")
            raise RuntimeError({"error": "Invalid HTTP method"})

        # TODO: Handle rate limiting and other errors
        if 200 <= response.status_code < 300: 
            # Successful response
            return response.json()
        else:
            logger.error(f"Trello {method} {endpoint} failed with status code {response.status_code}: {response.text}")
            return jsonify({
            "error": f"Trello {method} {endpoint} failed",
            "status_code": response.status_code,
            "trello_response": response.text
        }), response.status_code              
    
    except Exception as e:
        error_msg = f"Error making Trello API request: {str(e)}"
        logger.error(error_msg)
        return jsonify({"error": error_msg}), 500


# Retrieving Trello user information
@trello_api.route("/trello/user", methods=["GET"])
def get_trello_user():
    """
    Gets the authenticated Trello user's information.

    :return: A JSON response with the Trello user's information.
    """
    try:
        trello_user_id = request.headers.get("user-id")
        if not trello_user_id:
            logger.error("GET - /trello/user: No user ID provided in the headers.")
            raise ValueError({"error": "No user ID provided in the headers."})

        user_info = get_user_info("trello", trello_user_id)

        if not user_info:
            logger.error("GET - /trello/user: Failed to retrieve Trello user information.")
            raise LookupError({"error": "Failed to retrieve Trello user information."})
        
        return jsonify(user_info), 200
    
    except Exception as e:
        error_msg = f"Error retrieving Trello user information: {str(e)}"
        logger.error(error_msg)
        return jsonify({"error": error_msg}), 500


# Basic Trello API routes
@trello_api.route('/trello/boards', methods=['GET'])
def get_trello_boards():
    """
    Gets the last 7 modified Trello boards for the authenticated user.
    
    :return: A JSON response with the Trello boards.
    """
    # TODO: Add more logging below
    try:
        trello_user_id = request.headers.get("user-id") 
        if not trello_user_id:
            logger.error("GET - /trello/boards: Missing required field in headers: user-id")
            raise ValueError({"error": "Missing required field in headers: user-id"})

        boards_response = make_trello_request(trello_user_id, "GET", "members/me/boards")

        response_data = boards_response[0] if isinstance(boards_response, tuple) else boards_response or []

        if not isinstance(response_data, list):
            if isinstance(boards_response, tuple):
                return jsonify(response_data), boards_response[1]
            else:
                logger.error("GET - /trello/boards: Invalid response from Trello API.")
                raise ValueError({"error": "Invalid response from Trello API."})

        # Building board information from Trello API response
        board_info = [
            {
                "id": board["id"],   
                "name": board["name"], 
                "idOrganization": board.get("idOrganization"),
                "lastModified": board.get("dateLastActivity"),
                "url": board.get("url"),
            }
            for board in response_data
            if isinstance(board, dict)
        ]

        # unique_org_ids = {entry["idOrganization"] for entry in board_info}
        # org_id_to_name = {
        #     org_id: _get_org_name_by_id(trello_user_id, org_id)
        #     for org_id in unique_org_ids
        # }

        # # Attaching workspace names to the boards
        # for board in board_info:
        #     board["organizationName"] = org_id_to_name.get(board["idOrganization"])

        # Sorting by last activity date
        board_info.sort(
            key=lambda board: datetime.fromisoformat(board["lastModified"].replace("Z", "+00:00")) if board["lastModified"] else datetime.min,
            reverse=True
        )

        # Limiting the number of boards to 7
        board_info = board_info[:7]

        # # Grouping boards by workspace name
        # grouped_boards = defaultdict(list)
        # for board in board_info:
        #     grouped_boards[board["organizationName"]].append(board)
            
        # If no need to group, return board_info directly.
        # If group needed, return grouped_boards
        return jsonify(board_info), 200
    
    except Exception as e:
        error_msg = f"Error retrieving Trello boards: {str(e)}"
        logger.error(error_msg)
        return jsonify({"error": error_msg}), 500


def get_board_details(trello_user_id, board_id):
    """
    HELPER FUNCTION
      - Gets the details of a Trello board by its ID.

    :param trello_user_id: The Trello user ID.
    :param board_id: The ID of the Trello board.
    :return: The details of the Trello board.
    """
    try: 
        params = {
            "lists": "all",
            "list_fields": "name",
            "cards": "all",
            "card_fields": "name,shortUrl,idList",
        }

        board_response = make_trello_request(trello_user_id, "GET", f"boards/{board_id}", params=params)

        # Extracting board details from the response
        response_data = board_response[0] if isinstance(board_response, tuple) else board_response or {}
        
        return response_data
    
    except Exception as e:
        error_msg = f"Error retrieving Trello board details: {str(e)}"
        logger.error(error_msg)
        return jsonify({"error": error_msg}), 500


def parse_and_save_board_structure(trello_user_id, board_id):
    """
    HELPER FUNCTION
      - Parses the Trello board structure and saves it to the database.

    :param trello_user_id: The Trello user ID.
    :param board_id: The ID of the Trello board.
    :return: A JSON response with the result of the operation.
    """
    try: 
        board_data = get_board_details(trello_user_id, board_id)

        lists = board_data.get("lists", [])
        cards = board_data.get("cards", [])

        logger.info(f"Saving {len(lists)} lists and {len(cards)} cards for board '{board_id}'")
        logger.info(f"Board data: {board_data}")

        # Saving each list in the database
        for trello_list in lists:
            list_id = trello_list.get("id")
            list_name = trello_list.get("name")

            if list_id and list_name:
                save_trello_list_info(list_id, board_id, list_name)

        # Saving each card in the database
        for card in cards:
            card_id = card.get("id")
            card_name = card.get("name")
            card_url = card.get("shortUrl")
            list_id = card.get("idList")

            if card_id and card_name and list_id:
                save_trello_card_info(card_id, card_url, list_id, card_name)
        
        logger.info(f"Trello board structure for board '{board_id}' saved to database successfully")
        return jsonify({"message": "Trello board structure saved successfully"}), 200

    except Exception as e:
        error_msg = f"Error parsing and saving Trello board structure: {str(e)}"
        logger.error(error_msg)
        return jsonify({"error": error_msg}), 500
    

@trello_api.route('/trello/lists', methods=['GET'])
def get_trello_lists(trello_user_id=None, data=None):
    """
    Gets all lists within a specified Trello board.
    \nThis function supports both:
        - External API calls (using Flask `request`)
        - Internal calls (passing `trello_user_id` & `data` directly)

    :param trello_user_id: The Trello user ID.
    :param data: The JSON data for the lists retrieval.

    :return: A JSON response with the Trello lists.
    """
    try: 
        # If called via API (external request)
        if request.is_json and not data:
            data = request.json # Get JSON data from the request
            trello_user_id = request.headers.get("user-id") # Get user ID from the headers

        # Validating required fields
        if not trello_user_id:
            logger.error("GET - /trello/lists: Missing required field in headers: user-id")
            raise ValueError({"error": "Missing required field in headers: user-id"})

        if not data or not isinstance(data, dict):
            logger.error("GET - /trello/lists: Missing request data")
            raise ValueError({"error": "Missing request data"})
        
        logger.info(f"GET - /trello/lists: Received request data: {data}")

        board_id = data.get("board-id")
        if not board_id:
            logger.error("GET - /trello/lists: Missing required field in URL: board-id")
            raise ValueError({"error": "Missing required field in URL: board-id"})

        return make_trello_request(trello_user_id, "GET", f"boards/{board_id}/lists")
    
    except Exception as e:
        error_msg = f"Error retrieving Trello lists: {str(e)}"
        logger.error(error_msg)
        return jsonify({"error": error_msg}), 500


@trello_api.route('/trello/lists/cards', methods=['GET'])
def get_trello_cards():
    """
    Gets all cards within a specified Trello list.

    :return: A JSON response with the Trello cards.
    """
    try:
        trello_user_id = request.headers.get("user-id")
        if not trello_user_id:
            logger.error("GET - /trello/lists/cards: Missing required field in headers: user-id")
            raise ValueError({"error": "Missing required field in headers: user-id"})
        
        list_id = request.args.get("list-id")
        if not list_id:
            logger.error("GET - /trello/lists/cards: Missing required field in URL: list-id")
            raise ValueError({"error": "Missing required field in URL: list-id"})

        return make_trello_request(trello_user_id, "GET", f"lists/{list_id}/cards")
    
    except Exception as e:
        error_msg = f"Error retrieving Trello cards: {str(e)}"
        logger.error(error_msg)
        return jsonify({"error": error_msg}), 500


@trello_api.route("/trello/card", methods=["GET"])
def get_trello_card(trello_user_id=None, data=None):
    """
    Get details of a specific Trello card.
    \nThis function supports both:
        - External API calls (using Flask `request`)
        - Internal calls (passing `trello_user_id` & `data` directly)

    :param trello_user_id: The Trello user ID.
    :param data: The JSON data for the card retrieval.
    :return: A JSON response with the Trello card details.
    """
    try:
        if not request.is_json:
            logger.error("GET - /trello/card: Request must be a JSON object")
            raise ValueError({"error": "Request must be a JSON object"})
        
        # If called via API (external request)
        if request.is_json and not data:
            data = request.json # Get JSON data from the request
            trello_user_id = request.headers.get("user-id") # Get user ID from the headers

        # Validating required fields
        if not trello_user_id:
            logger.error("GET - /trello/card: Missing required field in headers: user-id")
            raise ValueError({"error": "Missing required field in headers: user-id"})
        
        card_id = data.get("card_id")
        if not card_id:
            logger.error("GET - /trello/card: Missing required field in URL: card-id")
            raise ValueError({"error": "Missing required field in URL: card-id"})

        return make_trello_request(trello_user_id, "GET", f"cards/{card_id}")
    
    except Exception as e:
        error_msg = f"Error retrieving Trello card: {str(e)}"
        logger.error(error_msg)
        return jsonify({"error": error_msg}), 500


@trello_api.route("/trello/organisation", methods=["GET"])
def get_organisation_name(trello_user_id=None, data=None):
    """
    Get the name of a Trello organization.
    This function supports both:
      - External API calls (using Flask `request`)
      - Internal calls (passing `trello_user_id` & `data` directly)

    :param org_id: The ID of the Trello organization.
    :return: A JSON response with the Trello organization name.
    """
    try:
        # If called via API (external request)
        if request.is_json and not data:
            data = request.json # Get JSON data from the request
            trello_user_id = request.headers.get("user-id") # Get user ID from the headers
        
        # Validating required fields
        if not trello_user_id:
            logger.error("GET - /trello/organisation: Missing required field in headers: user-id")
            raise ValueError({"error": "Missing required field in headers: user-id"})

        if not data or not isinstance(data, dict):
            logger.error("GET - /trello/organisation: Missing request data")
            raise ValueError({"error": "Missing request data"})
        
        logger.info(f"GET - /trello/organisation: Received request data: {data}")

        org_id = data.get("org_id")
        if not org_id:
            logger.error("GET - /trello/organisation: Missing required field: org_id")
            raise ValueError({"error": "Missing required field: org_id"})
    
        # Step 1: Getting Trello organization name
        logger.info(f"GET - /trello/organisation: Getting Trello organization name for org_id '{org_id}'")
        org_name = _get_org_name_by_id(trello_user_id, org_id)
        
        if not org_name:
            logger.error(f"GET - /trello/organisation: Failed to find Trello organization name")
            raise ValueError({"error": "Failed to get Trello organization name"})
        
        return jsonify({
            "Workspace": org_name,
        }), 200

    except Exception as e:
        error_msg = f"Error getting Trello organization name: {str(e)}"
        logger.error(error_msg)
        return jsonify({"error": error_msg}), 500
    

def _get_org_name_by_id(trello_user_id, org_id):
    """
    HELPER FUNCTION
      - Gets the name of a Trello organization by its ID.
    
    :param trello_user_id: The Trello user ID.
    :param org_id: The ID of the Trello organization.
    :return: The name of the Trello organization.
    """
    org_response = make_trello_request(trello_user_id, "GET", f"organizations/{org_id}")
        
    # Extracting organization name from the response
    response_data = org_response[0] if isinstance(org_response, tuple) else org_response or {}
    org_name = response_data.get("displayName") if isinstance(response_data, dict) else None

    return org_name
    

# Trello API routes for creating, updating, moving, attaching to, commenting on and deleting cards
@trello_api.route("/trello/card", methods=["POST"])
def create_trello_card(trello_user_id=None, data=None):
    """
    Create a new Trello card in a specified list and adds GitHub issue URL as an attachment. 
    The Trello card is added to the database, and a link between the card and the issue is created and saved in the database.
    \nThis function supports both:
      - External API calls (using Flask `request`)
      - Internal calls (passing `trello_user_id` & `data` directly)

    :param trello_user_id: The Trello user ID to create the card for.
    :param data: The JSON data for the card creation.
    :return: A JSON response with the Trello card details, id and message.
    """
    try: 
        # If called via API (external request)
        if request.is_json and not data:
            data = request.json # Get JSON data from the request
            trello_user_id = request.headers.get("user-id") # Get user ID from the headers
        
        # Validating required fields
        if not trello_user_id:
            logger.error("POST - /trello/card: Missing required field in headers: user-id")
            raise ValueError({"error": "Missing required field in header: user-id"})

        if not data or not isinstance(data, dict):
            logger.error("POST - /trello/card: Missing request data")
            raise ValueError({"error": "Missing request data"})
        
        logger.info(f"POST - /trello/card: Received request data: {data}")

        list_id = data.get("list_id")
        card_name = data.get("name")
        card_desc = data.get("description", "")
        github_issue_url = data.get("github_issue_url")
        github_issue_id = data.get("github_issue_id")
        github_user = data.get("github_user")
        # labels = data.get("labels", [])  # List of label IDs
        # members = data.get("members", [])  # List of member IDs to assign the card to

        # Validating required fields
        if not card_name or not list_id:
            logger.error("POST - /trello/card: Missing required fields: list_id or name")
            raise ValueError({"error": "Missing required fields: list_id or name"})

        # Step 1: Creating Trello Card
        payload = {
            "name": card_name,
            "desc": card_desc,
            "idList": list_id,
            # "idLabels": ",".join(labels) if labels else None,
            # "idMembers": ",".join(members) if members else None,
        }
        issue_card_link_response = None
    
        card_response = make_trello_request(trello_user_id, "POST", "cards", data=payload)
        logger.info(f"POST - /trello/card: Trello card creation response: {card_response}")

        # Extracting card ID from the response
        response_data = card_response[0] if isinstance(card_response, tuple) else card_response or {}
        card_id = response_data.get("id") if isinstance(response_data, dict) else None
        card_url = response_data.get("shortUrl") if isinstance(response_data, dict) else None

        if not card_id:
            logger.error(f"POST - /trello/card: Failed to find Trello card after creation. Response: {response_data}")
            raise TypeError({"error": "Failed to find Trello card after creation"})
        
        skip_cache[f"skip:trello:create:{card_id}"] = True  # Skip cache for this card creation

        cards_response = save_trello_card_info(card_id, card_url, list_id, card_name)

        message = "Trello card created successfully and saved to database"
        logger.info(f"POST - /trello/card: Trello card '{card_id}' created successfully and saved to database")

        issue_card_link_response = add_or_update_issue_card_link(github_issue_id, card_id)
        logger.info(f"POST - /trello/card: Issue-Card link created/updated successfully: {issue_card_link_response}")
            
        # Step 2: Attaching GitHub issue URL (if provided)
        if github_issue_url:
            logger.info(f"POST - /trello/card: Attaching GitHub issue URL '{github_issue_url}' to card '{card_id}'")

            attachment_payload = {
                "url": github_issue_url,
                "name": "GitHub Issue",
            }
            skip_cache[f"skip:trello:comment:{card_id}"] = True  # Skip cache for this card comment
            skip_cache[f"skip:trello:attachment:{card_id}"] = True  # Skip cache for this card attachment

            attach_to_trello_card(card_id, trello_user_id, attachment_payload)
            
            message = "Trello card created and GitHub issue URL attached successfully"
            logger.info(f"POST - /trello/card: Trello card '{card_id}' created, saved, and GitHub issue URL attached successfully")
            
            # Step 3: Adding a comment to the Trello card
            if github_user:
                logger.info(f"POST - /trello/card: Adding comment to Trello card '{card_id}' for GitHub issue creation")
                comment_text = f"🚀 **Card created in GitHub**\n'GitHub user '{github_user}'' created a new issue on GitHub. It has been linked to this Trello card." 

                comment_on_trello_card(card_id, trello_user_id, {"text": comment_text})
                message = f"Trello card created, GitHub issue URL attached, and comment added successfully for card '{card_id}'"
                logger.info(f"POST - /trello/card: Trello card '{card_id}' created, GitHub issue URL attached, and comment added successfully")

        # Returning successful response with card details
        return jsonify({
            "card_id": card_id,
            "card_url": card_url,
            "message": message,
            "card_response": cards_response,
            "Issue-Card Link": issue_card_link_response,
        }), 201
    
    except Exception as e:
        error_msg = f"Error creating Trello card: {str(e)}"
        logger.error(error_msg)
        return jsonify({"error": error_msg}), 500


@trello_api.route("/trello/card/update", methods=["PUT"])
def update_trello_card(trello_user_id=None, data=None):
    """
    Update an existing Trello card with new details. 
    The name is also updated in the database.
    \nThis function supports both:
      - External API calls (using Flask `request`)
      - Internal calls (passing `trello_user_id` and `data` directly)

    :param trello_user_id: The Trello user ID to update the card for.
    :param data: The JSON data for the card updating.
    :return: A JSON response with the updated Trello card details.
    """
    try: 
        # If called via API (external request)
        if not request.is_json and not data:
            data = request.json # Get JSON data from the request
            trello_user_id = request.headers.get("user-id") # Get user ID from the headers
        
        # Validating required fields
        if not trello_user_id:
            logger.error("PUT - /trello/card/update: Missing required field in headers: user-id")
            raise ValueError({"error": "Missing required field in headers: user-id"})
        
        if not data or not isinstance(data, dict):
            logger.error("PUT - /trello/card/update: Missing request data")
            raise ValueError({"error": "Missing request data"})
        
        logger.info(f"PUT - /trello/card/update: Received request data: {data}")

        # Extracting card details from the request data
        card_id = data.get("card_id")
        card_name = data.get("name")
        card_description = data.get("description")
        card_labels = data.get("labels", [])  # List of label IDs
        card_members = data.get("members", [])  # List of member IDs to assign the card to
        action = data.get("action")
        github_user = data.get("github_user")

        # For issue comments
        comment = data.get("comment") # For GitHub comment (True/False)
        comment_body = data.get("comment_body")
        github_comment_id = data.get("github_comment_id") # The ID of the GitHub comment
        
        if not card_id:
            logger.error("PUT - /trello/card/update: Missing required field: card_id")
            raise ValueError({"error": "Missing required field: card_id"})
    
        # For updating the Trello card details
        if action == "edited" and github_user and not comment:
            logger.info(f"PUT - /trello/card/update: Updating Trello card '{card_id}' with new details")

            payload = {
                "name": card_name,
                "desc": card_description, 
                "idLabels": ",".join(card_labels) if card_labels else None,
                "idMembers": ",".join(card_members) if card_members else None
            }

            update_response = make_trello_request(trello_user_id, "PUT", f"cards/{card_id}", data=payload)

            # Marking to skip the next Trello webhook for this card
            skip_cache[f"skip:trello:update:{card_id}"] = True  # Skip cache for this card update

            if not card_id:
                logger.error(f"PUT - /trello/card/update: Failed to find Trello card after update. Response: {update_response}")
                raise TypeError({"error": "Failed to update Trello card"})
            
            # Updating the Trello card info in the database
            card_update_response = save_trello_card_info(card_id, None, name=card_name)
        
            logger.info(f"PUT - /trello/card/update: Attaching Trello comment to card '{card_id}' for '{action}' action")
            title_from = data.get("title_from")
            if title_from is not None:
                logger.info(f"PUT - /trello/card/update: Title changed")
                comment_text = f"🚀 **Issue updated in GitHub**\nGitHub user '{github_user}' changed the title from ~~{title_from}~~ to **'{card_name}'**"
            else:
                logger.info(f"PUT - /trello/card/update: Title not changed")
                comment_text = f"🚀 **Issue updated in GitHub**\nGitHub user '{github_user}' updated the card description"

            # Skip cache for this comment
            skip_cache[f"skip:trello:comment:{card_id}"] = True 

            # Adding a comment to the Trello card
            comment_on_trello_card(card_id, trello_user_id, {"text": comment_text})
            
            message = f"Trello card updated successfully and change in title comment added to the card"

        # For adding a comment to the Trello card for a GitHub comment
        elif action == "created" and github_user and comment and comment_body:
            logger.info(f"PUT - /trello/card/update: Adding comment to Trello card '{card_id}' for GitHub comment for trello user '{trello_user_id}'")
            
            comment_text = f"💬 **Comment added in Github**\nGitHub user '{github_user}' commented:\n'{comment_body}'"
            
            # Skip cache for this comment
            skip_cache[f"skip:trello:comment:{card_id}"] = True  

            # Adding a comment to the Trello card
            update_response = comment_on_trello_card(card_id, trello_user_id, {"text": comment_text})

            trello_comment_id = update_response.get("id")  if isinstance(update_response, dict) else None
            if not trello_comment_id:
                logger.error(f"PUT - /trello/card/update: Failed to find Trello comment after adding. Response: {update_response}")
                raise TypeError({"error": "Failed to add comment to Trello card"})
        
            logger.info(f"PUT - /trello/card/update: Comment of comment id '{trello_comment_id}' added to Trello card '{card_id}' successfully")
            
            # Saving the comment in the database
            card_update_response = save_platform_comments("trello", trello_comment_id, comment_body, card_id=card_id)

            # Saving the link between GitHub comment and Trello comment in the database
            result = save_comments_link(github_comment_id, trello_comment_id)

            message = f"Trello card updated successfully, comment added to the card and database tables update and {result}"

        elif action == "edited" and github_user and comment:
            logger.info(f"PUT - /trello/card/update: Editing comment on Trello card '{card_id}' for GitHub comment for trello user '{trello_user_id}'")

            if not comment_body:
                logger.error("PUT - /trello/card/update: Missing required field: comment_body")
                raise ValueError({"error": "Missing required field: comment_body"})
            
            trello_comment_id = data.get("trello_comment_id") # The ID of the Trello comment (if editing a comment)

            # Saving the updated comment in the database
            card_update_response = save_platform_comments("trello", trello_comment_id, comment_body, card_id=card_id)
            
            # Editing an existing comment on the Trello card
            # body_from = data.get("body_from")
            comment_text = f"{comment_body}"

            update_response = edit_trello_comment(trello_comment_id, trello_user_id, {"text": comment_text})
            message = f"GitHub comment edited on the Trello card"

        return jsonify({
            "card id": card_id,
            "details": update_response,
            "message": message,
            "card_update_response": card_update_response,
        }), 200
    
    except Exception as e:
        error_msg = f"Error updating Trello card: {str(e)}"
        logger.error(error_msg)
        return jsonify({"error": error_msg}), 500


@trello_api.route("/trello/card/move", methods=["PUT"])
def move_trello_card(trello_user_id=None, data=None):
    """
    Move a Trello card to a different list.
    The new list ID is updated in the database.
    \nThis function supports both:
      - External API calls (using Flask `request`)
      - Internal calls (passing `trello_user_id` and `data` directly)
      
    :param trello_user_id: The Trello user ID.
    :param data: The JSON data for the moving card.
    :return: A JSON response with the updated Trello card details.
    """
    try: 
        if not request.is_json:
            logger.error("PUT - /trello/card/move: Request must be a JSON object")
            raise TypeError({"error": "Request must be a JSON object"})
        
        # If called via API (external request)
        if request.is_json and not data:
            data = request.json # Get JSON data from the request
            trello_user_id = request.headers.get("user-id") # Get user ID from the headers

        # Validating required fields
        if not trello_user_id:
            logger.error("PUT - /trello/card/move: Missing required field in header: user-id")
            raise ValueError({"error": "Missing required field in header: user-id"})

        card_id = data.get("card_id")
        list_id = data.get("list_id") # The ID of the list to move the card to

        action = data.get("action")
        github_user = data.get("github_user")

        if not card_id or not list_id:
            logger.error("PUT - /trello/card/move: Missing required fields in request body: card_id or list_id")
            raise ValueError({"error": "Missing required fields in request body: card_id or list_id"})
    
        # Step 1: Moving the Trello card to the specified list
        logger.info(f"PUT - /trello/card/move: Moving Trello card '{card_id}' to list '{list_id}'")
        card_move_response = make_trello_request(trello_user_id, "PUT", f"cards/{card_id}", {"idList": list_id})
        message = "Trello card moved successfully to the specified list"

        # Marking to skip the next Trello webhook for this card
        skip_cache[f"skip:trello:update:move:{card_id}"] = True  # Skip cache for this card update
        
        card_update_response = save_trello_card_info(card_id, None, list_id=list_id)

        # Step 2: Adding a comment to the Trello card depending on action
        if action == "closed" and github_user:
            logger.info(f"PUT - /trello/card/move: Attaching Trello comment to card '{card_id}' for '{action}' action")
            state_reason = data.get("state_reason")
            comment_text = f"🚀 **Issue updated in GitHub**\nGitHub user '{github_user}' {action} this issue as **{state_reason}** in GitHub"

            comment_on_trello_card(card_id, trello_user_id, {"text": comment_text})

            skip_cache[f"skip:trello:comment:{card_id}"] = True  # Skip cache for this card close
           
            message = f"Trello card moved successfully to the specified list and '{action}' comment added to the card"
            
        elif action == "reopened":
            logger.info(f"PUT - /trello/card/move: Attaching Trello comment to card '{card_id}' for '{action}' action")
            comment_text = f"🚀 **Issue updated in GitHub**\nGitHub user '{github_user}' {action} this issue"

            comment_on_trello_card(card_id, trello_user_id, {"text": comment_text})

            skip_cache[f"skip:trello:comment:{card_id}"] = True  # Skip cache for this card reopen

            message = f"Trello card moved successfully to the specified list and '{action}' comment added to the card"

        # For moving the Trello card to 'Backlog' list (internally on Trello itself)
        elif action == "moved":
            logger.info(f"PUT - /trello/card/move: Attaching Trello comment to card '{card_id}' for '{action}' action in Trello")
            list_name = data.get("list_name")
            to_do_list_name = data.get("to_do_list_name")
            comment_text = f"🚀 **Card Updated in Trello**\nMoved this card to the '{list_name}' list. To add it as an issue, move the card to '{to_do_list_name}' list."

            comment_on_trello_card(card_id, trello_user_id, {"text": comment_text})
            skip_cache[f"skip:trello:comment:{card_id}"] = True  # Skip cache for this card reopen

            message = f"Trello card moved successfully to the specified list and '{action}' comment added to the card"

        # For moving the Trello card to previous list after receiving an error from GitHub, especially when a PR cannot be merged
        elif action == "pr_merged_move_back":
            logger.info(f"PUT - /trello/card/move: Attaching Trello comment to card '{card_id}' for '{action}' action")
            list_name = data.get("list_name")
            comment_text = f"🚀 **Card updated in Trello**\nMoved this card back to the '{list_name}' list. Pull request cannot be merged. Kindly check Pull Request."

            comment_on_trello_card(card_id, trello_user_id, {"text": comment_text})
            skip_cache[f"skip:trello:comment:{card_id}"] = True

            message = f"Trello card moved successfully to the specified list and '{action}' comment added to the card"

        elif action == "pr_create_move_back":
            logger.info(f"PUT - /trello/card/move: Attaching Trello comment to card '{card_id}' for '{action}' action")
            list_name = data.get("list_name")
            message = data.get("message", "Unidentified")
            comment_text = f"🚀 **Card updated in Trello**\nMoved this card back to the '{list_name}' list. Pull request cannot be created. Reason: {message}."

            comment_on_trello_card(card_id, trello_user_id, {"text": comment_text})
            skip_cache[f"skip:trello:comment:{card_id}"] = True

            message = f"Trello card moved successfully to the specified list and '{action}' comment added to the card"

        # For moving the Trello card to 'In Progress' list after creating a branch in GitHub
        elif action == "branch_created":
            logger.info(f"PUT - /trello/card/move: Attaching Trello comment to card '{card_id}' for '{action}' action")
            list_name = data.get("list_name")
            branch_name = data.get("branch_name")
            branch_url = data.get("branch_url")
            comment_text = f"🚀 **Branch created in GitHub**\n'GitHub user '{github_user}'' created a branch '{branch_name}' for this issue.\nMoved this card to '{list_name}' list"

            comment_on_trello_card(card_id, trello_user_id, {"text": comment_text})
            skip_cache[f"skip:trello:comment:{card_id}"] = True  # Skip cache for this card reopen

            # Attach branch URL to the Trello card
            attachment_payload = {
                "url": branch_url,
                "name": "GitHub Branch",
            }

            logger.info(f"PUT - /trello/card/move: Attaching branch URL '{branch_url}' to Trello card '{card_id}'")
            attach_to_trello_card(card_id, trello_user_id, attachment_payload)
            skip_cache[f"skip:trello:attachment:{card_id}"] = True  # Skip cache for this card branch creation

            message = f"Trello card moved successfully to the specified list, '{action}' comment added and branch URL attached to the card"

        elif action == "pull_request_created":
            logger.info(f"PUT - /trello/card/move: Attaching Trello comment to card '{card_id}' for '{action}' action")
            list_name = data.get("list_name")
            pr_title = data.get("pull_request_title")
            pr_url = data.get("pull_request_url")
            comment_text = f"🚀 **Pull Request created in GitHub**\n'GitHub user '{github_user}' created a pull request '{pr_title}'.\nMoved this card to '{list_name}' list"

            comment_on_trello_card(card_id, trello_user_id, {"text": comment_text})
            skip_cache[f"skip:trello:comment:{card_id}"] = True  # Skip cache for this card comment

            # Attach pull request URL to the Trello card
            attachment_payload = {
                "url": pr_url,
                "name": "GitHub Pull Request",
            }

            logger.info(f"PUT - /trello/card/move: Attaching pull request URL '{pr_url}' to Trello card '{card_id}'")
            attach_to_trello_card(card_id, trello_user_id, attachment_payload)
            skip_cache[f"skip:trello:attachment:{card_id}"] = True  # Skip cache for this card attachment

            message = f"Trello card moved successfully to the specified list, '{action}' comment added and pull request URL attached to the card"

        elif action == "pull_request_merged":
            logger.info(f"PUT - /trello/card/move: Handling pull_request_merged action for card '{card_id}'")
            list_name = data.get("list_name")
            comment_text = f"🚀 **Pull Request Merged in GitHub**\nGitHub user '{github_user}' successfully merged the Pull Request. This card has been automatically moved to the '{list_name}' list."

            skip_cache[f"skip:trello:comment:{card_id}"] = True
            comment_on_trello_card(card_id, trello_user_id, {"text": comment_text})

            message = f"Trello card moved successfully to the Done list and '{action}' comment added to the card"

        elif action == "no_action":
            logger.info(f"PUT - /trello/card/move: No corresponding action to be done on GitHub for card '{card_id}'")
            list_name = data.get("list_name")
            comment_text = f"🚀 **Card updated in Trello**\nMoved this card back to the '{list_name}' list. No possible GitHub action for move."

            comment_on_trello_card(card_id, trello_user_id, {"text": comment_text})
            skip_cache[f"skip:trello:comment:{card_id}"] = True

            message = "Trello card moved successfully to the specified list and no action taken on GitHub"

        # Returning successful response with card details
        return jsonify({
            "card id": card_id,
            "details": card_move_response,
            "message": message,            
            "card_update_response": card_update_response,
        }), 200
    
    except Exception as e:
        error_msg = f"Error moving Trello card: {str(e)}"
        logger.error(error_msg)
        return jsonify({"error": error_msg}), 500
    

@trello_api.route("/trello/card/<card_id>/attachments", methods=["POST"])
def attach_to_trello_card(card_id, trello_user_id=None, data=None):
    """
    Attach a URL (GitHub Issue) to a Trello card as an attachment.
    Supports both:
      - External API calls (using Flask `request`)
      - Internal calls (passing `card_id`, `trello_user_id` and `data` directly)

    :param trello_user_id: The Trello user ID.
    :param data: The JSON data for the attachment.
    :return: A JSON response with the result of the attachment.
    """
    try: 
        # If called via API (external request)
        if request.is_json and not data:
            data = request.json # Get JSON data from the request
            trello_user_id = request.headers.get("user-id") # Get user ID from the headers
        
        # Validating required fields
        if not card_id or not trello_user_id:
            logger.error("POST - /trello/card/<card_id>/attachments: Missing required fields: card_id or user-id")
            raise ValueError({"error": "Missing required fields: card_id or user-id"})

        if not data or not isinstance(data, dict):
            logger.error("POST - /trello/card/<card_id>/attachments: Missing request data")
            raise ValueError({"error": "Missing request data"})

        attachment_url = data.get("url")
        attachment_name = data.get("name")

        if not attachment_url or not attachment_name:
            logger.error("POST - /trello/card/<card_id>/attachments: Missing required fields: url or name")
            raise ValueError({"error": "Missing required fields: url or name"})

        payload = {
            "url": attachment_url,
            "name": attachment_name,
        }

        attachment_response = make_trello_request(trello_user_id, "POST", f"cards/{card_id}/attachments", data=payload)

        # Extracting response details
        response_data = attachment_response[0] if isinstance(attachment_response, tuple) else attachment_response or {}
        attachment_id = response_data.get("id") if isinstance(response_data, dict) else None

        if not attachment_id:
            logger.error(f"POST - /trello/card/{card_id}/attachments: Failed to attach to Trello card. Response: {response_data}")
            raise TypeError({"error": "Failed to attach GitHub issue URL to Trello card"})

        # Returning successful response with attachment details
        return jsonify({
            "attachment id": attachment_id,
            "details": response_data,
            "message": "Attachment added to Trello card successfully",
        }), 200

    except Exception as e:
        error_msg = f"Error attaching to Trello card: {str(e)}"
        logger.error(error_msg)
        return jsonify({"error": error_msg}), 500
    

@trello_api.route("/trello/card/<card_id>/comments", methods=["POST"])
def comment_on_trello_card(card_id, trello_user_id=None, data=None):
    """
    Adding a comment on a Trello card with the specified ID.
    This function supports both:
      - External API calls (using Flask `request`)
      - Internal calls (passing `card_id`, `trello_user_id` and `data` directly)

    :param card_id: The Trello card ID to comment on.
    :param trello_user_id: The Trello user ID.
    :param data: The JSON data for the comment.
    :return: A JSON response with the result of the comment.
    """
    try:
        # If called via API (external request)
        if request.is_json and not data:
            data = request.json # Get JSON data from the request
            trello_user_id = request.headers.get("user-id") # Get user ID from the headers

        # Validating required fields
        if not card_id or not trello_user_id:
            logger.error("POST - /trello/card/<card_id>/comments: Missing required fields: card_id or user-id")
            raise ValueError({"error": "Missing required fields: card_id or user-id"})
        
        if not data or not isinstance(data, dict):
            logger.error("POST - /trello/card/<card_id>/comments: Missing request data")
            raise ValueError({"error": "Missing request data"})
        
        comment_text = data.get("text")
        if not comment_text:
            logger.error("POST - /trello/card/<card_id>/comments: Missing required field: text")
            raise ValueError({"error": "Missing required field: text"})
    
        payload = {
            "text": comment_text,
        }

        return make_trello_request(trello_user_id, "POST", f"cards/{card_id}/actions/comments", data=payload)
    
    except Exception as e:
        error_msg = f"Error commenting on Trello card: {str(e)}"
        logger.error(error_msg)
        return jsonify({"error": error_msg}), 500
    

@trello_api.route("/trello/comment/<comment_id>/text", methods=["PUT"])
def edit_trello_comment(comment_id, trello_user_id=None, data=None):
    """
    Edit a comment on a Trello card with the specified comment ID.
    This function supports both:
      - External API calls (using Flask `request`)
      - Internal calls (passing `trello_user_id` and `data` directly)

    :param comment_id: The Trello comment ID to edit.
    :param trello_user_id: The Trello user ID.
    :param data: The JSON data for the comment update.
    :return: A JSON response with the result of the comment update.
    """
    try:
        # If called via API (external request)
        if request.is_json and not data:
            data = request.json # Get JSON data from the request
            trello_user_id = request.headers.get("user-id") # Get user ID from the headers
        
        # Validating required fields
        if not comment_id or not trello_user_id:
            logger.error("PUT - /trello/comment/<comment_id>/edit: Missing required fields: comment_id or user-id")
            raise ValueError({"error": "Missing required fields: comment_id or user-id"})
        
        if not data or not isinstance(data, dict):
            logger.error("PUT - /trello/comment/<comment_id>/edit: Missing request data")
            raise ValueError({"error": "Missing request data"})
        
        comment_text = data.get("text")
        if not comment_text:
            logger.error("PUT - /trello/comment/<comment_id>/edit: Missing required field: text")
            raise ValueError({"error": "Missing required field: text"})

        payload = {
            "value": comment_text,
        }

        return make_trello_request(trello_user_id, "PUT", f"actions/{comment_id}/text", params=payload)
    
    except Exception as e:
        error_msg = f"Error editing Trello comment: {str(e)}"
        logger.error(error_msg)
        return jsonify({"error": error_msg}), 500


@trello_api.route("/trello/comment/<card_id>/<comment_id>", methods=["DELETE"])
def delete_trello_comment(card_id, comment_id, trello_user_id=None):
    """
    Delete a comment on a Trello card with the specified comment ID.
    This function supports both:
      - External API calls (using Flask `request`)
      - Internal calls (passing `trello_user_id` and `data` directly)
    
    :param card_id: The Trello card ID.
    :param comment_id: The Trello comment ID to delete.
    :param trello_user_id: The Trello user ID.
    :return: A JSON response with the result of the deletion.
    """
    try: 
        if not trello_user_id:  # Only get user ID from headers if not provided
            trello_user_id = request.headers.get("user-id")

        # Validating required fields
        if not card_id:
            logger.error("DELETE - /trello/comment/<card_id>/<comment_id>: Missing required field in URL: card_id")
            raise ValueError({"error": "Missing required field in URL: card_id"})
        
        if not comment_id:
            logger.error("DELETE - /trello/comment/<card_id>/<comment_id>: Missing required field in URL: comment_id")
            raise ValueError({"error": "Missing required field in URL: comment_id"})
        
        logger.info(f"DELETE - /trello/comment/{card_id}/{comment_id}: Deleting Trello comment {comment_id} on card {card_id}")
        return make_trello_request(trello_user_id, "DELETE", f"cards/{card_id}/actions/{comment_id}/comments")
    
    except Exception as e:
        error_msg = f"Error deleting Trello comment: {str(e)}"
        logger.error(error_msg)
        return jsonify({"error": error_msg}), 500


@trello_api.route("/trello/card/<card_id>", methods=["DELETE"])
def delete_trello_card(card_id, trello_user_id=None):
    """
    Delete a Trello card with the specified ID.
    This function supports both:
      - External API calls (using Flask `request`)
      - Internal calls (passing `trello_user_id` and `data` directly)

    :param card_id: The Trello card ID to delete.
    :param trello_user_id: The Trello user ID.
    :return: A JSON response with the result of the deletion.
    """
    try:
        if not trello_user_id:  # Only get user ID from headers if not provided
            trello_user_id = request.headers.get("user-id")
        
        # Validating required fields
        if not card_id:
            logger.error("DELETE - /trello/card/<card_id>: Missing required field in URL: card_id")
            raise ValueError({"error": "Missing required field in URL: card_id"})
        
        if not trello_user_id:
            logger.error("DELETE - /trello/card/<card_id>: Missing required field in headers: user-id")
            raise ValueError({"error": "Missing required field in headers: user-id"})
    
        logger.info(f"DELETE - /trello/card/{card_id}: Deleting Trello card {card_id}")
        make_trello_request(trello_user_id, "DELETE", f"cards/{card_id}")

        logger.info(f"DELETE - /trello/card/{card_id}: Trello card {card_id} deleted successfully")
        # TODO: Before deleting the card from trello_cards, delete any comments and card links associated with it
        result = delete_trel_card(card_id)
        logger.info(f"DELETE - /trello/card/{card_id}: Message: {result}")

        return jsonify({"message": result}), 200
       
        
    except Exception as e:
        error_msg = f"Error deleting Trello card: {str(e)}"
        logger.error(error_msg)
        return jsonify({"error": error_msg}), 500


# Trello API routes for boards
@trello_api.route("/trello/board", methods=["POST"])
def create_trello_board(trello_user_id=None, data=None):
    """
    Create a new Trello board.
    This function supports both:
      - External API calls (using Flask `request`)
      - Internal calls (passing `trello_user_id` and `data` directly)

    :param trello_user_id: The Trello user ID to create the board for.
    :param data: The JSON data for the board creation.

    :return: A JSON response with the Trello board details.
    """
    try:
        # If called via API (external request)
        if request.is_json and not data:
            data = request.json # Get JSON data from the request
            trello_user_id = request.headers.get("user-id") # Get user ID from the headers

        # Validating required fields
        if not trello_user_id:
            logger.error("POST - /trello/board: Missing required field in headers: user-id")
            raise ValueError({"error": "Missing required field in headers: user-id"})
        
        if not data or not isinstance(data, dict):
            logger.error("POST - /trello/board: Missing request data")
            raise ValueError({"error": "Missing request data"})
        
        logger.info(f"POST - /trello/board: Received request data: {data}")

        # Extracting board details from the request data
        board_name = data.get("name")
        visibility = data.get("visibility")
        method = data.get("method")
        template = data.get("template")

        if not board_name and not visibility:
            logger.error("POST - /trello/board: Missing required fields in request body: name and visibility")
            raise ValueError({"error": "Missing required fields in request body: name and visibility"})
    
        # Creating a new Trello board
        payload = {
            "name": board_name,
            "prefs_permissionLevel": visibility,
        }

        if (method == "kanban" and template == "default") or (method == "scrum" and template == "default"):
            logger.info("Creating Trello board from default Trello template")
            board_response = make_trello_request(trello_user_id, "POST", "boards", data=payload)

        elif (method == "kanban" and template == "kanban"):
            logger.info("Creating Kanban board from premade public template")

            params = {
                "name": board_name,
                "idBoardSource": TRELLO_KANBAN_BOARD_TEMPLATE_ID,
                "keepFromSource": "all",
                "prefs_permissionLevel": visibility,
            }
            board_response = make_trello_request(trello_user_id, "POST", "boards", params=params)

        elif (method == "scrum" and template == "scrum"):
            logger.info("Creating Scrum board from premade public template")

            params = {
                "name": board_name,
                "idBoardSource": TRELLO_SCRUM_BOARD_TEMPLATE_ID,
                "keepFromSource": "all",
                "prefs_permissionLevel": visibility,
            }
            board_response = make_trello_request(trello_user_id, "POST", "boards", params=params)
            
        else:
            logger.error(f"POST - /trello/board: Invalid method '{method}' or template '{template}' provided")
            raise ValueError({"error": f"Invalid method '{method}' or template '{template}' provided"})
            
        # Extracting board ID from the response
        response_data = board_response[0] if isinstance(board_response, tuple) else board_response or {}
        board_id = response_data.get("id") if isinstance(response_data, dict) else None
        board_url = response_data.get("shortUrl") if isinstance(response_data, dict) else None

        if not board_id:
            logger.error(f"POST - /trello/board: Failed to find Trello board after creation. Response: {response_data}")
            raise TypeError({"error": "Failed to create Trello board"})
        
        db_message = save_trello_board_info(trello_user_id, board_id, board_name, board_url)
        logger.info(f"POST - /trello/board: Trello '{db_message}' with ID '{board_id}' in database")
        message = f"Trello board created successfully"

        parse_and_save_board_structure(trello_user_id, board_id)

        # Returning successful response with board details
        return jsonify({
            "board id": board_id,
            "details": response_data,
            "message": message,
            "Database message": db_message,
        }), 200
    
    except Exception as e:
        error_msg = f"Error creating Trello board: {str(e)}"
        logger.error(error_msg)
        return jsonify({"error": error_msg}), 500


@trello_api.route("/trello/list", methods=["POST"])
def create_trello_list():
    """
    Create a new Trello list in a specified board.

    :return: A JSON response with the Trello list details.
    """
    try:
        if not request.is_json:
            logger.error("POST - /trello/list: Request must be a JSON object")
            raise TypeError({"error": "Request must be a JSON object"})
        
        trello_user_id = request.headers.get("user-id")
        if not trello_user_id:
            logger.error("POST - /trello/list: Missing required field in headers: user-id")
            raise ValueError({"error": "Missing required field in headers: user-id"})
        
        data = request.json

        # Validate required fields
        board_id = data.get("board_id")
        list_name = data.get("name")
        pos = data.get("pos", "bottom")  # Position of the list (top, bottom, or a positive number)

        if not board_id or not list_name:
            logger.error("POST - /trello/list: Missing required fields in request body: board_id or name")
            raise ValueError({"error": "Missing required fields in request body: board_id or name"})

        payload = {
            "name": list_name,
            "idBoard": board_id,
            "pos": pos, 
        }

        list_response = make_trello_request(trello_user_id, "POST", "lists", data=payload)
    
        response_data = list_response[0] if isinstance(list_response, tuple) else list_response or {}
        list_id = response_data.get("id") if isinstance(response_data, dict) else None

        if not list_id:
            logger.error(f"POST - /trello/list: Failed to find Trello list after creation. Response: {response_data}")
            raise TypeError({"error": "Failed to create Trello list"})
        
        db_message = save_trello_list_info(list_id, board_id, list_name)
        logger.info(f"POST - /trello/list: Trello '{db_message}' with ID '{list_id}' in database")
        message = "Trello list created successfully\nand added to the database"

        # Returning successful response with list details
        return jsonify({
            "list id": list_id,
            "details": response_data,
            "message": message,
            "Database message": db_message,
        }), 200


    except Exception as e:
        error_msg = f"Error creating Trello list: {str(e)}"
        logger.error(error_msg)
        return jsonify({"error": error_msg}), 500


@trello_api.route("/trello/list/<list_id>/archive", methods=["PUT"])
def archive_trello_list(list_id):
    """
    Archive a Trello list with the specified ID. (Trello does not allow list deletion).

    :param id: The ID of the Trello list to archive.
    :return: A JSON response with the result of the archiving.
    """
    try: 
        if not list_id:
            logger.error("PUT - /trello/list/<list_id>/archive: Missing required field in URL: list_id")
            raise ValueError({"error": "Missing required field in URL: list_id"})

        trello_user_id = request.headers.get("user-id")
        if not trello_user_id:
            logger.error("PUT - /trello/list/<list_id>/archive: Missing required field in headers: user-id")
            raise ValueError({"error": "Missing required field in headers: user-id"})
        
        payload = {"closed": "true"} # To unarchive, set "closed": "false"
        
        return make_trello_request(trello_user_id, "PUT", f"lists/{list_id}", data=payload)
    
    except Exception as e:
        error_msg = f"Error archiving Trello list: {str(e)}"
        logger.error(error_msg)
        return jsonify({"error": error_msg}), 500
    

@trello_api.route("/trello/webhooks", methods=["GET"])
def get_trello_webhooks():
    """
    Get all Trello webhooks for the authenticated user.

    :return: A JSON response with the list of Trello webhooks.
    """
    try:
        trello_user_id = request.headers.get("user-id")
        if not trello_user_id:
            logger.error("GET - /trello/webhooks: Missing required field in headers: user-id")
            raise ValueError({"error": "Missing required field in headers: user-id"})
        
        access_token, _ = get_trello_access_token(trello_user_id)
        endpoint = f"tokens/{access_token}/webhooks"

        return make_trello_request(trello_user_id, "GET", endpoint)
    
    except Exception as e:
        error_msg = f"Error retrieving Trello webhooks: {str(e)}"
        logger.error(error_msg)
        return jsonify({"error": error_msg}), 500


@trello_api.route("/trello/webhook", methods=["POST"])
def create_trello_webhook():
    """
    Create a Trello webhook for a specified board.
    Stores the generated webhook secret in the database, for later validation. 

    :return: A JSON success response with the Trello webhook details.
    """
    try:
        trello_user_id = request.headers.get("user-id")
        if not trello_user_id:
            logger.error("POST - /trello/webhook: Missing required field in headers: user-id")
            raise ValueError({"error": "Missing required field in headers: user-id"})

        data = request.json
        board_id = data.get("board_id")

        if not board_id:
            logger.error("POST - /trello/webhook: Missing required field in request body: board_id")
            raise ValueError({"error": "Missing required field in request body: board_id"})
        
        webhook_exists = check_if_webhook_exists("trello", board_id=board_id)
        logger.info(f"check_if_webhook_exists: Webhook for board '{board_id}' exists: {webhook_exists}")

        if webhook_exists:
            logger.warning(f"Webhook already exists for board '{board_id}'. Skipping creation.")
            return jsonify({"message": "Webhook already exists for this board"}), 200
        
        board_name = get_trello_board_name(trello_user_id, board_id)

        webhook_secret = os.urandom(32).hex()  # Generating a random secret for the webhook
        callback_url = f"{BACKEND_URL}/trello-webhook?secret={webhook_secret}"
        logger.info(f"POST - /trello/webhook: Creating Trello webhook for board '{board_id}' with callback URL '{callback_url}'")

        payload = {
            "idModel": board_id,
            "callbackURL": callback_url,
            "description": f"Webhook for Board '{board_name}'",
        }

        response = make_trello_request(trello_user_id, "POST", "webhooks", data=payload)
        logger.info(f"POST - /trello/webhook: Trello webhook creation response: {response}")

        # Extracting webhook details from the response
        data_response = response[0] if isinstance(response, tuple) else response or {}
        
        if not data_response:
            logger.error(f"POST - /trello/webhook: Failed to create Trello webhook. Response: {response}")
            return data_response.json(), data_response.status_code   
        
        webhook_id = data_response.get("id")
        if not webhook_id:
            logger.error(f"POST - /trello/webhook: Failed to find Trello webhook after creation. Response: {data_response}")
            raise TypeError({"error": "Failed to create Trello webhook. No webhook ID not returned from Trello API."})

        webhook_response = add_platform_webhook("trello", webhook_id, webhook_secret, board_id=board_id)
        logger.info(f"POST - /trello/webhook: '{webhook_response}' with ID '{webhook_id}'")

        return jsonify({
            "message": "Trello webhook created successfully",
            "webhook": {
                "id": webhook_id,
                "board_id": board_id,
                "url": callback_url,
                "message": webhook_response,
            }
        }), 201
         
    except Exception as e:
        error_msg = f"Error creating Trello webhook: {str(e)}"
        logger.error(error_msg)
        return jsonify({"error": error_msg}), 500


@trello_api.route("/trello/webhooks/<webhook_id>", methods=["DELETE"])
def delete_trello_webhook(webhook_id):
    try:
        trello_user_id = request.headers.get("user-id")
        if not trello_user_id:
            return jsonify({"error": "Missing user-id in headers"}), 400
        
        data = request.json
        board_id = data.get("board_id")

        response = make_trello_request(trello_user_id, "DELETE", f"webhooks/{webhook_id}")
        if isinstance(response, tuple):
            return response
        
        db_response = delete_trel_webhook(board_id)
        
        return jsonify({"message": f"Webhook '{webhook_id}' {db_response}."}), 200
    
    except Exception as e:
        error_msg = f"Failed to delete webhook {webhook_id}: {str(e)}"
        logger.error(error_msg)
        return jsonify({"error": error_msg}), 500
    
