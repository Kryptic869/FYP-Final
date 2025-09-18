import json
import re
from shutil import move
from flask import Blueprint, abort, request
from api.github_graghql_api import create_github_issue, create_pull_request, get_github_issue_number
from api.trello_api import attach_to_trello_card, comment_on_trello_card, delete_trello_card, get_trello_card, move_trello_card
from api.github_rest_api import close_github_issue, create_github_branch, delete_github_branch, merge_github_pull_request
from database.database import get_backlog_list, get_github_issue_name, get_github_pull_request_id, get_github_pull_request_number, get_github_repo_info, get_linked_issue_by_card, get_linked_projects, get_linked_user_github, get_linked_user_id_github, get_list_status, get_platform_webhook, get_platform_webhook_secret, get_to_do_list, get_trello_list_name, save_github_pull_request_info, save_trello_card_info
from api.logger_config import get_logger
from api.cache import skip_cache


trello_webhook = Blueprint("trello_webhook", __name__)

# Logging configuration
logger = get_logger("trello.webhook", "trello_webhook.log")
# TODO: Add logging in code

@trello_webhook.route("/trello-webhook", methods=["HEAD", "POST"])
def trel_webhook():
    """
    Trello Webhook Handler - Validates and processes webhook events.
    """
    if request.method == "HEAD":
        # Trello sends a HEAD request to verify the webhook URL
        logger.info("HEAD request received from Trello for webhook verification")
        return "", 200 # Required for Trello to verify the webhook URL
    
    logger.info("POST request received from Trello for webhook event")
    logger.info(f"Headers received: {dict(request.headers)}")
    
    body_json = request.get_json(force=True)
    # logger.info(f"Body received (JSON): {json.dumps(body_json, indent=2)}")  

    # Processing the incoming webhook payload
    try: 
        data = request.get_json(force=True)
    except Exception as e:
        logger.error(f"Failed to parse JSON payload: {e}")
        abort(400, "Invalid JSON")

    # logger.debug(f"Full Trello payload: {json.dumps(data, indent=2)}")

    # Extracting the model ID from the webhook payload
    board_id = data.get("model", {}).get("id")
    logger.info(f"Received webhook for Board ID: {board_id}")

    if not board_id:
        logger.error("No model ID found in the webhook payload")
        abort(400, "No model ID found in the webhook payload")

    # Webhook received from Trello
    provided_secret = request.args.get("secret") # Query parameter for webhook secret
    if not provided_secret:
        logger.warning("No webhook secret provided in query parameters")
        logger.warning("Missing webhook secret [400]")
        abort(400, "Missing webhook secret")

    expected_secret = get_platform_webhook_secret("trello", board_id=board_id)
    if not expected_secret:
        logger.error(f"No webhook secret found for the model ID: '{board_id}'")
        abort(403, "Unauthorised webhook")

    if provided_secret != expected_secret:
        logger.error(f"Webhook secret mismatch for model ID: '{board_id}'")
        abort(403, "Invalid webhook secret")

    action = data.get("action")
    action_type = action.get("type")

    print(f"Trello Webhook Action: {action_type}")
    logger.info(f"Trello Webhook Action: '{action_type}' on board '{board_id}'")

    handle_trello_action(action, action_type)

    return "", 200


def handle_trello_action(action: dict, action_type):

    match action_type:
        case "createCard":
            return handle_create_card(action)
        case "updateCard": # Change card details
            # This is used to update the card title, description or list
            return handle_update_card(action)
        case "commentCard": # Comment on a card
            return handle_comment_card(action)
        case "updateComment": # Update a comment on a card
            return None  # TODO: Implement updateComment handling
        case "deleteCard": # Delete a card
            return handle_delete_card(action)
        case "action_archived_card": # Archive a card
            return None  # TODO: Implement action_archived_card handling
        case _:
            logger.warning(f"Unhandled Trello action type: {action_type}")
            return f"Unhandled action type: {action_type}", 400
        

def handle_create_card(action):
    # Extracting user and card information from the action
    trello_user_id = action.get("memberCreator", {}).get("id")
    trello_user = action.get("memberCreator", {}).get("username")
    card = action.get("data", {}).get("card", {})
    card_id = card.get("id")
    card_name = card.get("name")
    card_short_link = card.get("shortLink")
    card_url = "https://trello.com/c/" + card_short_link

    # Skipping if this is the echo of our own update
    if skip_cache.pop(f"skip:trello:create:{card_id}", None):
        msg = f"Skipping echo create for card '{card_name}' with ID '{card_id}'"
        logger.info(msg)
        return f"{msg}", 200

    # Getting the linked GitHub user ID from the Trello user ID
    github_user_id = get_linked_user_github(trello_user_id)

    # Extracting list and board information from the action
    list = action.get("data", {}).get("list", {})
    list_id = list.get("id")
    backlog_list_name = list.get("name")

    board = action.get("data", {}).get("board", {})
    board_id = board.get("id")
    board_name = board.get("name")

    logger.info(f"Card created: '{card_name}' in board '{board_name}', in list '{backlog_list_name}'")

    # Saving the card information to the database
    db_response = save_trello_card_info(card_id, list_id=list_id, name=card_name)
    logger.info(f"Database response for card creation: {db_response}")

    logger.info(f"Trello User ID: '{trello_user_id}', GitHub User ID: '{github_user_id}', Card ID: '{card_id}', List ID: '{list_id}', Board ID: '{board_id}'")

    # Getting the linked user ID and status of the list
    linked_user_id = get_linked_user_id_github(trello_user_id)
    status = get_list_status(linked_user_id, list_id)
    backlog_list_id = get_backlog_list(linked_user_id, board_id)
    to_do_list_id = get_to_do_list(linked_user_id, board_id)

    backlog_list_name = get_trello_list_name(backlog_list_id)
    to_do_list_name = get_trello_list_name(to_do_list_id)

    github_repository_id = get_linked_projects(trello_board_id=board_id)

    github_data = {
        "title": card_name,
        "repository_id": github_repository_id,
        "trello_card_url": card_url,
        "trello_card_id": card_id,
        "trello_user": trello_user
    }

    move_data = {
        "card_id": card_id,
        "list_id": backlog_list_id,
        "list_name": backlog_list_name,
        "to_do_list_name": to_do_list_name,
        "action": "moved",
    }

    logger.info(f"List ID: '{list_id}', Linked user ID: '{linked_user_id}', Status: '{status}', Repository ID: '{github_repository_id}'")

    match status:
        case "Backlog":
            logger.info(f"Card '{card_name}' created in 'Backlog' list")
            return save_trello_card_info(card_id, list_id=backlog_list_id, name=card_name)
            
        case "To Do":
            logger.info(f"Calling create_github_issue for card '{card_name}' in 'To Do' list")
            response = create_github_issue(github_user_id, github_data)

            # Extract issue_url from the response returned by create_github_issue
            issue_url = None
            if isinstance(response, tuple) and len(response) > 0:
                resp_data = response[0]
                if hasattr(resp_data, "json"):
                    try:
                        resp_json = resp_data.json
                        if callable(resp_json):
                            resp_json = resp_json()
                        issue_url = resp_json.get("issue_url")
                    except Exception as e:
                        logger.error(f"Error extracting issue_url from response: {e}")
                elif isinstance(resp_data, dict):
                    issue_url = resp_data.get("issue_url")
            else:
                logger.warning("Could not extract issue_url from create_github_issue response")

            # Adding an attachment to the Trello card with the GitHub issue link
            attachment_payload = {
                "url": issue_url,
                "name": "GitHub Issue"
            }

            attach_to_trello_card(card_id, trello_user_id, attachment_payload)
            skip_cache[f"skip:trello:attachment:{card_id}"] = True

            return response
        
        case "Doing":
            logger.info(f"Card {card_name} created in 'Doing' list")
            save_trello_card_info(card_id, list_id=backlog_list_id, name=card_name)
            return move_trello_card(trello_user_id, move_data)
        
        case "In Review":
            logger.info(f"Card {card_name} created in 'In Review' list")
            save_trello_card_info(card_id, list_id=backlog_list_id, name=card_name)
            return move_trello_card(trello_user_id, move_data)
        
        case "Done":
            logger.info(f"Card {card_name} created in 'Done' list")
            save_trello_card_info(card_id, list_id=backlog_list_id, name=card_name)
            return move_trello_card(trello_user_id, move_data)
        
        case _:
            logger.warning(f"Unknown status for list {backlog_list_name}: {status}")
            return f"Card {card_name} created in unknown status list: {backlog_list_name}", 200


def handle_update_card(action):
    action_key = action.get("display", {}).get("translationKey")
    card = action.get("data", {}).get("card", {})

    card_name = card.get("name")
    card_id = card.get("id")

    match action_key:
        case "action_move_card_from_list_to_list":
            # Skipping if this is the echo of our own update
            if skip_cache.pop(f"skip:trello:update:move:{card_id}", None):
                msg = f"Skipping echo update for card '{card_name}' with ID '{card_id}'"
                logger.info(msg)
                return f"{msg}", 200
            else:   
                logger.info(f"Processing move card action for card '{card_name}' with ID '{card_id}'")
                return handle_move_card(action) 
            # TODO: Implement below cases
        # case "action_renamed_card":
        #     return handle_rename_card(action)
        # case "action_changed_description_of_card":
        #     return handle_change_description(action)
        case _:
            logger.warning(f"Unhandled action key: {action_key}")
            return f"Unhandled action key: {action_key}", 200
        

def handle_move_card(action):    
    # Extracting user and card information from the action
    trello_user_id = action.get("memberCreator", {}).get("id")
    trello_username = action.get("memberCreator", {}).get("username")
    card = action.get("data", {}).get("card", {})
    card_name = card.get("name")
    card_id = card.get("id")
    # card_url = card.get("url", "") 
    # # TODO: URL is not available in the action data, need to fetch it separately
    # card_short_link = card.get("shortLink", "")
    # card_url = "https://trello.com/c/" + card_short_link

    trello_board_id = action.get("data", {}).get("board", {}).get("id")

    # Getting the internal linked user ID from the Trello user ID
    linked_user_id = get_linked_user_id_github(trello_user_id)

    # Getting the list before information
    list_before = action.get("data", {}).get("listBefore", {})
    list_before_id = list_before.get("id")
    list_before_name = list_before.get("name")
    list_before_status = get_list_status(linked_user_id, list_before_id)

    # Getting the list after information
    list_after = action.get("data", {}).get("listAfter", {})
    list_after_id = list_after.get("id")
    list_after_name = list_after.get("name")
    list_after_status = get_list_status(linked_user_id, list_after_id)

    if list_before_status == "Backlog" and list_after_status == "To Do":
        # If the card is moved from Backlog to To Do, create a GitHub issue
        logger.info(f"Card '{card_name}' moved from 'Backlog' to 'To Do'. Creating GitHub issue.")

        card_data = {
            "card_id": card_id,
        }

        # Getting card description and other details
        card_response = get_trello_card(trello_user_id, card_data)

        card_description = card_response.get("desc", "")
        card_url = card_response.get("url", "")
        logger.info(f"Fetched card description: {card_description}")

        github_user_id = get_linked_user_github(trello_user_id)
        repo_id = get_linked_projects(trello_board_id=trello_board_id)

        github_data = {
            "title": card_name,
            "repository_id": repo_id,
            "body": card_description,
            "trello_card_id": card_id,
            "trello_user": trello_username,
            "trello_user_id": trello_user_id
        }

        # Save the Trello card information to the database
        logger.info(f"Saving Trello card info for card '{card_name}' with ID '{card_id}' and URL '{card_url}'")
        save_trello_card_info(card_id, card_url, list_id=list_after_id)

        # Create a GitHub issue for the card
        logger.info(f"Creating GitHub issue for card '{card_name}' with data: {github_data}")
        gql_response = create_github_issue(github_user_id, github_data)

        # Extract issue_url from the response returned by create_github_issue
        issue_url = None
        if isinstance(gql_response, tuple) and len(gql_response) > 0:
            resp_data = gql_response[0]
            if hasattr(resp_data, "json"):
                try:
                    resp_json = resp_data.json
                    if callable(resp_json):
                        resp_json = resp_json()
                    issue_url = resp_json.get("issue_url")
                except Exception as e:
                    logger.error(f"Error extracting issue_url from response: {e}")
            elif isinstance(resp_data, dict):
                issue_url = resp_data.get("issue_url")
        else:
            logger.warning("Could not extract issue_url from create_github_issue response")

        # Adding an attachment to the Trello card with the GitHub issue link
        attachment_payload = {
            "url": issue_url,
            "name": "GitHub Issue"
        }

        attach_to_trello_card(card_id, trello_user_id, attachment_payload)
        skip_cache[f"skip:trello:attachment:{card_id}"] = True

        # Adding a comment to the Trello card about the GitHub issue creation
        comment_text = f"🚀 **Card Updated in Trello**\nMoved this card to the {list_after_name} list.\nGitHub issue has been created and attached."

        comment_on_trello_card(card_id, trello_user_id, {"text": comment_text})
        skip_cache[f"skip:trello:comment:{card_id}"] = True  # Skip cache for this card reopen

        return gql_response
    
    elif list_before_status == "To Do" and list_after_status == "Doing":
        # If the card is moved from To Do to Doing, create a GitHub branch
        logger.info(f"Card '{card_name}' moved from To Do to Doing. Updating Trello card and creating GitHub branch.")

        card_data = {
            "card_id": card_id,
        }

        # Getting card description and other details
        card_response = get_trello_card(trello_user_id, card_data)

        card_url = card_response.get("url")
        
        # Save the Trello card information to the database
        logger.info(f"Saving Trello card info for card '{card_name}' with ID '{card_id}' and URL '{card_url}'")
        save_trello_card_info(card_id, card_url, list_id=list_after_id)

        # Step 1: Creating a GitHub branch
        github_user_id = get_linked_user_github(trello_user_id)
        repo_id = get_linked_projects(trello_board_id=trello_board_id)
        repo_info = get_github_repo_info(github_user_id, repo_id)
        repo_name = repo_info.get("repo_full_name")
        logger.info(f"Creating GitHub branch for card '{card_name}' with data: {card_id}, {repo_id}")

        # Extract owner name from the GitHub repo URL
        repo_url = repo_info.get("url")
        repo_owner = None
        if repo_url:
            # Example: https://github.com/OWNER/REPO
            parts = repo_url.rstrip('/').split('/')
            if len(parts) >= 2:
                repo_owner = parts[-2]
        logger.info(f"Extracted owner name: {repo_owner}")

        issue_id = get_linked_issue_by_card(card_id)
        logger.info(f"Linked issue ID for card '{card_name}': {issue_id}")
        issue_name = get_github_issue_name(issue_id)
        logger.info(f"Fetched issue name: {issue_name}")

        # Replace spaces with '-' in issue_name
        if issue_name:
            issue_name = issue_name.replace(" ", "-")

        issue_number = get_github_issue_number(issue_id, github_user_id)
        logger.info(f"Fetched issue number: {issue_number}")

        issue_name = issue_name.lower().replace(" ", "-")  # Lowercase and replace spaces with hyphens for branch name

        branch_name =f"{issue_number}-{issue_name}"
        logger.info(f"Creating GitHub branch with name: {branch_name}")

        github_data = {
            "repo_name": repo_name,
            "repo_owner": repo_owner,
            "base_branch": "main",
            "branch_name": branch_name,
            "issue_id": issue_id,
            "issue_number": issue_number,
            "trello_user": trello_username,
            "trello_list": list_after_name,
        }
        logger.info(f"GitHub data for branch creation: {github_data}")
        
        gql_response = create_github_branch(github_user_id, github_data)
        logger.info(f"Response from create_github_branch: {gql_response}")

        # Extract branch_url from the response returned by create_github_branch
        branch_url = None
        if isinstance(gql_response, tuple) and len(gql_response) > 0:
            resp_obj, status = gql_response
        else: 
            resp_obj, status = gql_response, None

        try: 
            payload = resp_obj.get_json() 
            branch_url = payload["branch"]["url"]
        except Exception as e:
            logger.error(f"Could not extract branch_url: {e}")
            branch_url = None
        
        logger.info(f"Branch URL: {branch_url}")

        # Adding an attachment to the Trello card with the GitHub branch link
        attachment_payload = {
            "url": branch_url,
            "name": "GitHub Branch"
        }

        attach_to_trello_card(card_id, trello_user_id, attachment_payload)
        skip_cache[f"skip:trello:attachment:{card_id}"] = True

        # Adding a comment to the Trello card about the GitHub branch creation
        comment_text = f"🚀 **Card Updated in Trello**\nMoved this card to the {list_after_name} list.\nGitHub branch has been created and attached."

        comment_on_trello_card(card_id, trello_user_id, {"text": comment_text})
        skip_cache[f"skip:trello:comment:{card_id}"] = True  # Skip cache for this card move

        return gql_response
    
    elif list_before_status == "Doing" and list_after_status == "In Review":
        # If the card is moved from Doing to In Review, create a GitHub pull request
        logger.info(f"Card '{card_name}' moved from '{list_before_name}' to '{list_after_name}'. Updating Trello card and creating GitHub pull request.")

        # Step 1: Saving Trello card information (Change in list ID)
        logger.info(f"Saving Trello card info for card '{card_name}' with ID '{card_id}'")
        save_trello_card_info(card_id, list_id=list_after_id)

        # Step 2: Creating a GitHub pull request
        logger.info(f"Creating GitHub pull request for card '{card_name}' with ID '{card_id}'")
        github_user_id = get_linked_user_github(trello_user_id)
        repo_id = get_linked_projects(trello_board_id=trello_board_id)
        repo_info = get_github_repo_info(github_user_id, repo_id)
        repo_name = repo_info.get("repo_full_name")

        # Extract owner name from the GitHub repo URL
        repo_url = repo_info.get("url")
        repo_owner = None
        if repo_url:
            # Example: https://github.com/owner/repo
            parts = repo_url.rstrip('/').split('/')
            if len(parts) >= 2:
                repo_owner = parts[-2]
        logger.info(f"Extracted owner name: {repo_owner}")

        issue_id = get_linked_issue_by_card(card_id)
        logger.info(f"Linked issue ID for card '{card_name}': {issue_id}")
        issue_name = get_github_issue_name(issue_id)
        logger.info(f"Fetched issue name: {issue_name}")

        # Replace spaces with '-' in issue_name
        if issue_name:
            issue_name = issue_name.replace(" ", "-").lower()

        issue_number = get_github_issue_number(issue_id, github_user_id)
        logger.info(f"Fetched issue number: {issue_number}")

        branch_name = f"{issue_number}-{issue_name}"
        logger.info(f"Creating GitHub pull request with branch name: {branch_name}")

        github_data = {
            "repository_id": repo_id,
            "repo_owner": repo_owner,
            "repo_name": repo_name,
            "head_branch": branch_name,
            "base_branch": "main",
            "title": f"{issue_name}",
            "body": f"Automated Pull Request for issue #{issue_number}: '{issue_name}'",
        }
        logger.info(f"GitHub data for pull request creation: {github_data}")

        gql_response = create_pull_request(github_user_id, github_data)
        logger.info(f"Response from create_github_pull_request: {gql_response}")

        # Extract pull_request_url from the response returned by create_github_pull_request
        pr_url = None
        if isinstance(gql_response, tuple) and len(gql_response) > 0:
            resp_obj, status = gql_response
        else: 
            resp_obj, status = gql_response, None

        if hasattr(resp_obj, "get_json"):
            payload = resp_obj.get_json()
        else:
            payload = resp_obj

        logger.info(f"Payload from create_github_pull_request: {payload}")

        pr_id = payload.get("pull_request_id")
        pr_url = payload.get("pull_request_url")
        pr_number = payload.get("pull_request_number")
        pr_title = payload.get("pull_request_title")
        pr_state = payload.get("pull_request_state")

        logger.info(f"Pull Request ID: {pr_id}, Number: {pr_number}, Title: {pr_title}, State: {pr_state}")

        if not all([pr_id, pr_url, pr_number, pr_title, pr_state]):
            # If any required data is missing, move the Trello card back to the previous list
            logger.error("Failed to create GitHub pull request. Missing required data.")
            logger.info(f"Moving Trello Card back to the previous list '{list_before_name}' due to missing PR data.")

            message = payload.get("error")

            match = re.search(r"\[(.*?)\]", message)
            cleaned_message = match.group(1) if match else message

            move_data = {
                "card_id": card_id,
                "list_id": list_before_id,
                "list_name": list_before_name,
                "action": "pr_create_move_back",
                "message": cleaned_message
            }

            return move_trello_card(trello_user_id, move_data)
        
        else:
            logger.info(f"GitHub pull request created successfully for card '{card_name}' with ID '{card_id}'")
            # Saving PR data to the database
            gql_response = save_github_pull_request_info(pr_id, repo_id, issue_id, pr_title, pr_number, pr_url, pr_state)
            logger.info(f"Saved pull request info to database response: {gql_response}")
            
            # Adding an attachment to the Trello card with the GitHub pull request link
            attachment_payload = {
                "url": pr_url,
                "name": "GitHub Pull Request"
            }

            attach_to_trello_card(card_id, trello_user_id, attachment_payload)
            skip_cache[f"skip:trello:attachment:{card_id}"] = True # Skip cache for this card move

            # Adding a comment to the Trello card about the GitHub pull request creation
            comment_text = f"🚀 **Card Updated in Trello**\nMoved this card to the {list_after_name} list.\nGitHub Pull Request created and attached."

            comment_on_trello_card(card_id, trello_user_id, {"text": comment_text})
            skip_cache[f"skip:trello:comment:{card_id}"] = True  # Skip cache for this card move

            return gql_response

    elif list_before_status == "In Review" and list_after_status == "Done":
        # If the card is moved from In Review to Done, merge PR to main branch on GitHub
        logger.info(f"Card '{card_name}' moved from In Review to Done. Updating Trello card and merging GitHub PR to main.")

        # Step 1: Saving Trello card information (Change in list ID)
        logger.info(f"Saving Trello card info for card '{card_name}' with ID '{card_id}'")
        save_trello_card_info(card_id, list_id=list_after_id)

        # Step 2: Merging the GitHub pull request
        logger.info(f"Merging GitHub pull request for card '{card_name}' with ID '{card_id}'")
        github_user_id = get_linked_user_github(trello_user_id)
        repo_id = get_linked_projects(trello_board_id=trello_board_id)
        repo_info = get_github_repo_info(github_user_id, repo_id)
        repo_name = repo_info.get("repo_full_name")

        # Extract owner name from the GitHub repo URL
        repo_url = repo_info.get("url")
        repo_owner = None
        if repo_url:
            # Example: https://github.com/owner/repo
            parts = repo_url.rstrip('/').split('/')
            if len(parts) >= 2:
                repo_owner = parts[-2]
        logger.info(f"Extracted owner name: {repo_owner}")

        # Getting the linked issue ID from the Trello card ID
        issue_id = get_linked_issue_by_card(card_id)
        issue_number = get_github_issue_number(issue_id, github_user_id)

        # Getting the pull request number from the database
        pr_number = get_github_pull_request_number(issue_id)
        pr_id = get_github_pull_request_id(issue_id)

        github_data = {
            "repo_name": repo_name,
            "repo_owner": repo_owner,
            "pr_id": pr_id,
            "pr_number": pr_number,
            "trello_user": trello_username,
            "trello_list": list_after_status,
            "issue_id": issue_id,
            "issue_number": issue_number,
        }
        logger.info(f"GitHub data for merging pull request: {github_data}")
        
        rest_response = merge_github_pull_request(github_user_id, github_data)
        # Unpacking the tuple safely
        if isinstance(rest_response, tuple):
            resp_obj, status = rest_response
        else:
            resp_obj, status = rest_response, None

        try:
            response_data = resp_obj.get_json()
        except Exception as e:
            logger.error(f"Failed to parse response JSON: {e}")
            response_data = {}

        logger.info(f"Response from merge_github_pull_request: {response_data}")

        # If there's an error in the response, move the Trello card back to the previous list and add a comment
        if "error" in response_data:
            logger.error(f"Error merging GitHub pull request: {response_data['error']}")

            move_data = {
                "card_id": card_id,
                "list_id": list_before_id,
                "list_name": list_before_name,
                "action": "pr_merged_move_back"
            }

            return move_trello_card(trello_user_id, move_data)
        else:
            logger.info(f"GitHub pull request merged successfully for card '{card_name}' with ID '{card_id}'")
            # Adding a comment to the Trello card about the GitHub PR merge
            comment_text = f"🚀 **Card Updated in Trello**\nMoved this card to the {list_after_name} list.\nGitHub Pull Request has been merged into main branch successfully."

            comment_on_trello_card(card_id, trello_user_id, {"text": comment_text})
            skip_cache[f"skip:trello:comment:{card_id}"] = True

            # Close the linked GitHub issue
            issue_response = close_github_issue(repo_owner, repo_name, issue_number, github_user_id)
            skip_cache[f"skip:github:close:issue:{issue_id}"] = True  # Skip cache for issue closure

            # Delete the linked GitHub branch
            branch_response = delete_github_branch(repo_owner, repo_name, branch_name, github_user_id)
            skip_cache[f"skip:github:delete:branch:{branch_name}"] = True  # Skip cache for branch deletion
            
            logger.info(f"Closed GitHub issue '{issue_number}' and deleted GitHub branch '{branch_name}' for card '{card_name}': \n{branch_response}\n{issue_response}")
    else:
        logger.info(f"Card '{card_name}' with ID '{card_id}' is not in the expected state for anything on GitHub.")
        # Move card back to where it was before since its an invalid move
        move_data = {
            "card_id": card_id,
            "list_id": list_before_id,
            "list_name": list_before_name,
            "action": "no_action"
        }
        return move_trello_card(trello_user_id, move_data)


def handle_comment_card(action):
    trello_user_id = action.get("memberCreator", {}).get("id")

    # Extracting card information from the action
    card = action.get("data", {}).get("card", {})
    card_name = card.get("name")
    card_id = card.get("id")

    if skip_cache.pop(f"skip:trello:comment:{card_id}", None):
        msg = f"Skipping echo comment for card '{card_name}' with ID '{card_id}'"
        logger.info(msg)
        return f"{msg}", 200   


def handle_delete_card(action):
    trello_user_id = action.get("memberCreator", {}).get("id")

    # Extracting card information from the action
    card = action.get("data", {}).get("card", {})
    card_name = card.get("name")
    card_id = card.get("id")

    logger.info(f"Deleting card: '{card_name}' with ID '{card_id}' in database")

    return delete_trello_card(card_id, trello_user_id)
