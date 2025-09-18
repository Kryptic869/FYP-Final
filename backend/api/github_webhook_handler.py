import hashlib
import hmac
import os
from dotenv import load_dotenv
from flask import Blueprint, abort, request
from api.trello_api import create_trello_card, update_trello_card, move_trello_card, delete_trello_card
from api.github_graghql_api import create_github_issue_comment, get_github_branch_url, get_github_issue_number, get_github_issue_title
from api.github_rest_api import close_github_issue, delete_github_branch, rest_get_github_branch_url
from database.database import get_comments_link, get_github_pull_request_issue, get_in_progress_list, get_in_review_list, get_linked_card_by_issue, get_linked_projects, get_linked_user_trello, get_linked_user_id_trello, get_list_mapping, get_platform_webhook_secret, get_trello_card_list_id, get_trello_list_name, save_github_issue_info, save_github_pull_request_info, save_platform_comments, search_issue_by_name
from api.logger_config import get_logger
from api.cache import skip_cache
import re


# Loading environment variables from .env file
load_dotenv()

github_webhook = Blueprint("github_webhook", __name__)

# Logging configuration
logger = get_logger("github.webhook", "github_webhook.log")
# TODO: Add logging in code 

def verify_signature(payload, signature, secret):
    """
    Verifying the payload with HMAC SHA-256 signature.
    """
    mac = hmac.new(secret.encode(), msg=payload, digestmod=hashlib.sha256)
    return hmac.compare_digest('sha256=' + mac.hexdigest(), signature)


@github_webhook.route("/github-webhook", methods=["POST"])
def git_webhook():
    """
    GitHub Webhook Handler - Validates and processes webhook events.
    """
    # Verifying the request came from GitHub
    signature = request.headers.get("X-Hub-Signature-256")
    if signature is None:
        logger.error("No signature provided")
        abort(400, "No signature provided")

    payload = request.get_data()

    # Extracting repository information from the payload
    repository_data = request.json.get("repository", {})
    repo_full_name = repository_data.get("full_name")
    repo_name = repository_data.get("name")
    repo_id = repository_data.get("node_id")
    repo_owner = repository_data.get("owner", {}).get("login")
    logger.info(f"Received webhook for repository: {repo_full_name}")
    
    webhook_secret = get_platform_webhook_secret("github", repo_id)
    if not webhook_secret:
        logger.error("No webhook secret found for the repository")
        abort(400, f"No webhook secret found for the repository '{repo_full_name}' with ID '{repo_id}'")

    if not verify_signature(payload, signature, webhook_secret):
        logger.error("Invalid signature")
        abort(400, "Invalid signature")

    # Processing the webhook payload
    event = request.headers.get("X-GitHub-Event")
    data = request.json

    # Extracting GitHub user information
    github_user = data.get("sender", {})
    github_username = github_user.get("login")
    github_user_id = github_user.get("id")

    # Retrieving the linked Trello user ID
    trello_user_id = get_linked_user_trello(github_user_id)

    # Extracting changes if any
    changes = data.get("changes", {}) 

    if event == "issues":
        # Handling issues event
        action = data.get("action") # Extracting the action type

        issue = data.get("issue") # Extracting the issue data

        # Extracting issue details
        issue_title = issue.get("title")
        issue_body = issue.get("body")
        issue_url = issue.get("html_url")
        issue_id = issue.get("node_id")
        issue_state = issue.get("state")
        issue_number = issue.get("number")
        
        logger.info(f"Issue '{action}': '{issue_title}' ({issue_url})")
    
        if action == "opened":
            # Skipping if this is the echo of our own update
            if skip_cache.pop(f"skip:github:create:{issue_id}", None):
                msg = f"Skipping echo create for issue '{issue_title}' with ID {issue_id}"
                logger.info(msg)
                return f"{msg}", 200

            # Adding the issue to the database
            db_response = save_github_issue_info(issue_id, repo_id, issue_title, issue_url, issue_state)
            logger.info(f"Database response for adding GitHub issue: '{db_response}'")

            linked_user_id = get_linked_user_id_trello(github_user_id)
            board_id = get_linked_projects(repo_id)
            to_do_list_id = get_list_mapping(linked_user_id, "To Do", board_id)

            trello_move_data = {
                "name": issue_title,
                "description": issue_body or "No description provided.",
                "github_issue_url": issue_url,
                "list_id": to_do_list_id,
                "github_issue_id": issue_id,
                "github_repository": repo_full_name,
                "github_user": github_username
            }     
            
            # Calling create_trello_card internally
            response = create_trello_card(trello_user_id, trello_move_data)
            logger.info(response)

            # Extract card_url from the response
            if isinstance(response, tuple) and len(response) > 0:
                resp_data = response[0]
                if hasattr(resp_data, "json"):
                    try:
                        resp_json = resp_data.json
                        if callable(resp_json):
                            resp_json = resp_json()
                        card_url = resp_json.get("card_url")
                    except Exception as e:
                        logger.error(f"Error extracting card_url: {e}")
                elif isinstance(resp_data, dict):
                    card_url = resp_data.get("card_url")
            else:
                logger.warning("Could not extract card_url from create_trello_card response")

            if not card_url:
                logger.error("No card URL found in the response from create_trello_card")
                return "Failed to find Trello card after creation", 500

            comment_text = f"🚀 **Issue created in GitHub**\nLinked to Trello card: [{issue_title}]({card_url})"
            # Adding comment to the issue
            comment_payload = {
                "repo_name": repo_name,
                "repo_owner": repo_owner,
                "issue_number": issue_number,
                "body": comment_text,
            }

            skip_cache[f"skip:github:comment:{issue_id}"] = True
            create_github_issue_comment(github_user_id, comment_payload)

            return response

        elif action == "edited":
            logger.info(f"Issue '{issue_title}' was edited in '{repo_full_name}'.")

            # Skipping if this is the echo of our own update
            if issue_id and skip_cache.pop(f"skip:github:update:{issue_id}", None):
                logger.info(f"Skipping echo update for issue '{issue_title}' with ID {issue_id}")
                return "", 200

            # Updating the issue in the database
            db_response = save_github_issue_info(issue_id, repo_id, issue_title, issue_url, issue_state)

            # Fetching the user's Trello user ID
            trello_card_id = get_linked_card_by_issue(issue_id)

            title_changed = changes.get("title")
            title_from = title_changed.get("from") if title_changed else None

            if trello_card_id:
                # Updating the Trello card
                trello_move_data = {
                    "card_id": trello_card_id,
                    "name": issue_title,
                    "description": issue_body or "No description provided.",
                    "action": action,
                    "github_user": github_username,
                    "title_from": title_from
                }
                
                # Calling update_trello_card internally
                response = update_trello_card(trello_user_id, trello_move_data)
                logger.info(response)

                # Marking the issue as updated to avoid echo updates
                skip_cache[f"skip:trello:update:{issue_id}"] = True

                return response
            
            else:
                logger.error("No Trello Card found")

        elif action == "closed":
            logger.info(f"Issue '{issue_title}' was closed in '{repo_full_name}'.")

            # Updating the issue in the database
            db_response = save_github_issue_info(issue_id, repo_id, issue_title, issue_url, issue_state)

            if skip_cache.pop(f"skip:github:close:issue:{issue_id}", None):
                msg = f"Skipping echo close for issue '{issue_title}' with ID {issue_id}"
                logger.info(msg)
                return f"{msg}", 200

            # Fetching the user's Trello user ID
            trello_card_id = get_linked_card_by_issue(issue_id)

            state_reason = issue.get("state_reason")
            
            if trello_card_id:
                list_id = get_trello_card_list_id(trello_card_id)

                # Moving the Trello card
                linked_user_id = get_linked_user_id_trello(github_user_id)
                board_id = get_linked_projects(repo_id)
                to_do_list_id = get_list_mapping(linked_user_id, "Done", board_id)

                if list_id == to_do_list_id:
                    logger.info(f"Trello card '{trello_card_id}' is already in the 'Done' list, skipping move.")
                    return "Trello card is already in the 'Done' list", 200

                trello_move_data = {
                    "card_id": trello_card_id,
                    "list_id": to_do_list_id,
                    "action": action,
                    "github_user": github_username,
                    "state_reason": state_reason
                }

                # Calling move_trello_card internally
                response = move_trello_card(trello_user_id, trello_move_data)
                logger.info(response)

                return response
            
        elif action == "reopened":
            logger.info(f"Issue '{issue_title}' was reopened in '{repo_full_name}'.")

            # Fetching the user's Trello user ID
            trello_card_id = get_linked_card_by_issue(issue_id)

            if trello_card_id:
                # Moving the Trello card
                linked_user_id = get_linked_user_id_trello(github_user_id)
                board_id = get_linked_projects(repo_id)
                doing_list_id = get_list_mapping(linked_user_id, "Doing", board_id)

                trello_move_data = {
                    "card_id": trello_card_id,
                    "list_id": doing_list_id,
                    "action": action,
                    "github_user": github_username
                }

                # Calling move_trello_card internally
                response = move_trello_card(trello_user_id, trello_move_data)
                logger.info(response)

                return response

        elif action == "deleted":
            logger.info(f"Issue '{issue_title}' was deleted in '{repo_full_name}'.")

            # Fetching the user's Trello user ID
            trello_card_id = get_linked_card_by_issue(issue_id)

            # TODO: Delete link in DB
            # TODO: Delete issue in DB
            # once the issue is deleted, we can remove the link in the database, then the card can be deleted

            if trello_card_id:
                # Deleting the Trello card
                # Calling delete_trello_card internally
                response = delete_trello_card(trello_card_id, trello_user_id)
                logger.info(response)                
            
                return response

        else: 
            message = f"Unhandled issue action: {action}"
            print(message)
            logger.warning(message)
            return message
        
        return f"Issue {action}: {issue_title} ({issue_url})"
    
    elif event == "issue_comment":
        # Handling issue comment event
        action = data.get("action") # Extracting the action type

        comment = data.get("comment") # Extracting the comment data

        issue = data.get("issue") # Extracting the issue data
        issue_id = issue.get("node_id") # Extracting the issue ID

        # Extracting comment details
        comment_body = comment.get("body")
        comment_url = comment.get("url")
        comment_id = comment.get("id")

        # Skipping if this is the echo of our own update
        if skip_cache.pop(f"skip:github:comment:{issue_id}", None):
            msg = f"Skipping echo comment for comment ID {comment_id} on issue ID {issue_id}"
            logger.info(msg)
            return f"{msg}", 200

        # Fetching the user's Trello card ID
        trello_card_id = get_linked_card_by_issue(issue_id)

        if action == "created":
            logger.info(f"New comment: {comment_body} ({comment_url})")
            print (f"Comment {action}: {comment_body} ({comment_url})\nIssue: {issue}\nIssue ID: {issue_id}")

            # Adding the comment to the database
            db_response = save_platform_comments("github", comment_id, comment_body, issue_id=issue_id)
            logger.info(f"Database response for adding GitHub comment: {db_response}")

            if trello_card_id:
                trello_move_data = {
                    "card_id": trello_card_id,
                    "comment": True, # Indicating this is a comment
                    "comment_body": comment_body,
                    "github_comment_id": comment_id,
                    "action": action,
                    "github_user": github_username
                }

                # Calling update_trello_card internally
                response = update_trello_card(trello_user_id, trello_move_data)
                
                logger.info(response)

                return response

        elif action == "edited":
            logger.info(f"Comment edited: {comment_body} ({comment_url})")
            print (f"Comment {action}: {comment_body} ({comment_url})\nIssue: {issue}\nIssue ID: {issue_id}")

            # Updating the comment in the database
            db_response = save_platform_comments("github", comment_id, comment_body, issue_id=issue_id)
            logger.info(f"Database response for updating GitHub comment: {db_response}")

            body_changed = changes.get("body")
            # body_from = body_changed.get("from") if body_changed else None

            # Fetching the linked Trello comment ID
            trello_comment_id = get_comments_link(comment_id)

            if trello_card_id:
                trello_move_data = {
                    "card_id": trello_card_id,
                    "comment": True,  # Indicating this is a comment
                    "comment_body": comment_body,
                    "github_comment_id": comment_id,
                    "trello_comment_id": trello_comment_id,
                    "action": action,
                    "github_user": github_username,
                    # "body_from": body_from
                }
                logger.info(trello_move_data)

                # Calling update_trello_card internally
                response = update_trello_card(trello_user_id, trello_move_data)
                
                logger.info(response)

                return response

        elif action == "deleted":
            logger.info(f"Comment deleted: {comment_body} ({comment_url})")

            # Fetching the linked Trello comment ID
            trello_comment_id = get_comments_link(comment_id)

            if trello_comment_id:
                # Deleting the Trello comment
                trello_move_data = {
                    "card_id": trello_card_id,
                    "comment": True,  # Indicating this is a comment
                    "github_comment_id": comment_id,
                    "trello_comment_id": trello_comment_id,
                    "action": action,
                    "github_user": github_username
                }

                # Calling update_trello_card internally
                response = update_trello_card(trello_user_id, trello_move_data)
                
                logger.info(response)

                return response

            print (f"Comment {action}: {comment_body} ({comment_url})\nIssue: {issue}\nIssue ID: {issue_id}")

        else:
            print (f"Comment {action}: {comment_body} ({comment_url})\nIssue: {issue}\nIssue ID: {issue_id}")

        return f"Comment {action}: {comment_body} ({comment})"
    
    elif event == "create":
        # Handling create event (branch or tag creation)
        ref_type = data.get("ref_type")
        ref = data.get("ref")
        logger.info(f"Create event: {ref_type} '{ref}' in repository '{repo_full_name}'")

        # Creating a new branch
        if ref_type == "branch":
            branch_name = ref

            if skip_cache.pop(f"skip:github:create:branch:{branch_name}", None):
                msg = f"Skipping echo create for branch '{branch_name}' in repository '{repo_full_name}'"
                logger.info(msg)
                return f"{msg}", 200
            
            # If the create event is for a branch
            print (f"Branch '{ref}' created in repository: '{repo_full_name}'")

            # Replacing hyphens with spaces in branch name
            branch_name_with_spaces = branch_name.replace("-", " ")
            logger.info(f"Branch name with spaces: '{branch_name_with_spaces}'")

            # Checking if branch name includes a number out front
            match = re.match(r"^(\d+)[\s-]+(.*)", branch_name_with_spaces)
            if match:
                branch_issue_number = match.group(1)
                rest_of_name = match.group(2)
                logger.info(f"Branch name starts with number: '{branch_issue_number}', rest: '{rest_of_name}'")

                # Searching for issues that match the rest of the branch name
                issues = search_issue_by_name(rest_of_name, repo_id)
                logger.info(f"Found issues matching branch name '{branch_name_with_spaces}': {issues}")

                for issue_id in issues:
                    issue_number = get_github_issue_number(issue_id, github_user_id)
                    logger.info(f"Found issue '{issue_id}' with number: '{issue_number}'")

                    if str(issue_number) == str(branch_issue_number):
                        logger.info(f"Branch '{branch_name}' matches issue number '{issue_number}'")

                        # Fetching the user's Trello card ID
                        trello_card_id = get_linked_card_by_issue(issue_id)
                        board_id = get_linked_projects(repo_id)

                        linked_user_id = get_linked_user_id_trello(github_user_id)
                        in_progress_list_id = get_in_progress_list(linked_user_id, board_id)
                        in_progress_list_name = get_trello_list_name(in_progress_list_id)
                        logger.info(f"In-progress list ID: '{in_progress_list_id}' and name: '{in_progress_list_name}'")

                        branch_url = rest_get_github_branch_url(repo_owner, repo_name, branch_name, github_user_id)
                        logger.info(f"Branch URL: '{branch_url}'")
                        
                        move_data = {
                            "card_id": trello_card_id,
                            "list_id": in_progress_list_id,
                            "list_name": in_progress_list_name,
                            "action": "branch_created",
                            "github_user": github_username,
                            "branch_name": branch_name,
                            "branch_url": branch_url
                        }

                        # Moving Trello card, adding comment, and attaching branch to the card
                        response = move_trello_card(trello_user_id, move_data)
                        logger.info(response)

                        comment_text = f"🚀 **Branch Created in GitHub**\nBranch Link: [{rest_of_name}]({branch_url})"
                        # Adding comment to the issue
                        comment_payload = {
                            "repo_name": repo_name,
                            "repo_owner": repo_owner,
                            "issue_number": issue_number,
                            "body": comment_text,
                        }

                        skip_cache[f"skip:github:comment:{issue_id}"] = True
                        create_github_issue_comment(github_user_id, comment_payload)

                        return response

            else:
                logger.info("Branch name does not start with a number.")
        else:
            logger.info("Ref type is not a branch, skipping.")

    elif event == "pull_request":
        # Handling pull request event
        action = data.get("action") # Extracting the action type

        pr = data.get("pull_request") # Extracting the pull request data
        merged = pr.get("merged", False)

        # Extracting pull request details
        pr_title = pr.get("title")
        pr_url = pr.get("html_url")
        pr_id = pr.get("node_id")
        pr_state = pr.get("state")
        pr_number = pr.get("number")

        head = pr.get("head")
        branch_name = head.get("ref")

        logger.info(f"Pull Request '{action}' created in repository '{repo_full_name}': '{pr_title}' with ID '{pr_id}'")

        # Replacing hyphens with spaces in pull request name
        branch_name_with_spaces = branch_name.replace("-", " ")
        logger.info(f"Pull Request name with spaces: '{branch_name_with_spaces}'")

        logger.info(f"Pull Request '{action}': '{pr_title}' ({pr_url})")
        
        logger.debug(f"[DEBUG] Pull request action: {action}, merged: {merged}")

        if action == "opened":
            if skip_cache.pop(f"skip:github:create:pr{pr_id}", None):
                msg = f"Skipping echo create for pull request '{pr_title}' with ID {pr_id}"
                logger.info(msg)
                return f"{msg}", 200
            
            logger.info(f"New pull request: {pr_title} ({pr_url})")

            linked_user_id = get_linked_user_id_trello(github_user_id)
            board_id = get_linked_projects(repo_id)

            in_review_list_id = get_in_review_list(linked_user_id, board_id)
            in_review_list_name = get_trello_list_name(in_review_list_id)
            logger.info(f"In-review list ID: '{in_review_list_id}' and name: '{in_review_list_name}'")

            # Checking if pull request name includes a number out front
            match = re.match(r"^(\d+)[\s-]+(.*)", branch_name_with_spaces)
            if match:
                pr_issue_number = match.group(1)
                rest_of_name = match.group(2)
                logger.info(f"Pull Request name starts with number: '{pr_issue_number}', rest: '{rest_of_name}'")

                # Searching for issues that match the rest of the pull request name
                issues = search_issue_by_name(rest_of_name, repo_id)
                logger.info(f"Found issues matching pull request name '{branch_name_with_spaces}': {issues}")

                for issue_id in issues:
                    issue_title = get_github_issue_title(issue_id, github_user_id)
                    issue_number = get_github_issue_number(issue_id, github_user_id)
                    logger.info(f"Found issue '{issue_id}' with title: '{issue_title}'")

                    if str(issue_title.lower()) == str(rest_of_name.lower()):
                        logger.info(f"Pull request '{branch_name}' matches issue title '{issue_title}'")

                        # Saving PR data to the database
                        response = save_github_pull_request_info(pr_id, repo_id, issue_id, branch_name, pr_number, pr_url, pr_state)
                        logger.info(f"Saved pull request info to database response: {response}")

                        # Fetching the user's Trello card ID
                        trello_card_id = get_linked_card_by_issue(issue_id)
                        logger.info(f"Linked Trello card ID: {trello_card_id}")

                        if trello_card_id:
                            # Moving the Trello card
                            trello_move_data = {
                                "card_id": trello_card_id,
                                "list_id": in_review_list_id,
                                "list_name": in_review_list_name,
                                "action": "pull_request_created",
                                "github_user": github_username,
                                "pull_request_title": pr_title,
                                "pull_request_url": pr_url,
                            }

                            # Calling move_trello_card internally
                            response = move_trello_card(trello_user_id, trello_move_data)
                            logger.info(response)

                            comment_text = f"🚀 **Pull Request created in GitHub**\nPull Request Link: [{pr_title}]({pr_url})"
                            # Adding comment to the issue
                            comment_payload = {
                                "repo_name": repo_name,
                                "repo_owner": repo_owner,
                                "issue_number": issue_number,
                                "body": comment_text,
                            }

                            skip_cache[f"skip:github:comment:{issue_id}"] = True
                            create_github_issue_comment(github_user_id, comment_payload)

                            return response

        elif action == "closed":
            if skip_cache.pop(f"skip:github:merge:{pr_id}", None):
                msg = f"Skipping echo merge for pull request '{pr_title}' with ID {pr_id}"
                logger.info(msg)
                return f"{msg}", 200
            
            logger.info(f"Handling PR closed event. Merged: {merged}. State: {pr_state}")
            
            if merged:
                logger.info(f"Pull request '{pr_title}' of ID '{pr_id}' was closed and merged in '{repo_full_name}'.")

                issue_id = get_github_pull_request_issue(pr_id)
                logger.info(f"Linked issue ID for pull request '{pr_id}': {issue_id}")
                if not issue_id:
                    logger.error(f"No linked issue found for pull request ID {pr_id} in database.")
                    return "No linked issue found for the pull request in the database", 404
                
                # Updating the PR in the database
                db_response = save_github_pull_request_info(pr_id, repo_id, issue_id, branch_name, pr_number, pr_url, "merged")
                logger.info(f"Database response for updating GitHub pull request: {db_response}")

                # Fetching the user's Trello card ID
                trello_card_id = get_linked_card_by_issue(issue_id)
                logger.info(f"Linked Trello card ID for issue '{issue_id}': {trello_card_id}")

                if trello_card_id:
                    # Moving the Trello card to Done
                    linked_user_id = get_linked_user_id_trello(github_user_id)
                    board_id = get_linked_projects(repo_id)
                    to_do_list_id = get_list_mapping(linked_user_id, "Done", board_id)
                    done_list_name = get_trello_list_name(to_do_list_id)

                    trello_move_card_data = {
                        "card_id": trello_card_id,
                        "list_id": to_do_list_id,
                        "list_name": done_list_name,
                        "action": "pull_request_merged",
                        "github_user": github_username
                    }

                    # Calling move_trello_card internally
                    response = move_trello_card(trello_user_id, trello_move_card_data)
                    logger.info(response)

                    issue_number = get_github_issue_number(issue_id, github_user_id)

                    # Adding a comment to the issue
                    comment_text = f"🎉 **Pull Request Merged**\nPull request #{pr_number} has been successfully merged by GitHub user '{github_username}'. Corresponding Trello card moved to '{done_list_name}' list."

                    comment_payload = {
                        "repo_name": repo_name,
                        "repo_owner": repo_owner,
                        "issue_number": issue_number,
                        "body": comment_text,
                    }

                    comment_response = create_github_issue_comment(github_user_id, comment_payload)
                    skip_cache[f"skip:github:comment:{issue_id}"] = True  # Skip cache for issue comment

                    branch_deletion = delete_github_branch(repo_owner, repo_name, branch_name, github_user_id)

                    issue_response = close_github_issue(repo_owner, repo_name, issue_number, github_user_id)
                    skip_cache[f"skip:github:close:issue:{issue_id}"] = True  # Skip cache for issue closure

                    logger.info(f"Comment response: {comment_response}\nBranch deletion response: {branch_deletion}\nIssue closure response: {issue_response}")
                    return response

            else:
                logger.info(f"PR '{pr_title}' was closed without merging. Skipping.")
                # TODO: Handle unmerged PRs if needed
            
        else:
            message = f"Unhandled pull request action: {action}.\nPull Request Title: {pr_title} ({pr_url})\nIssue ID: {issue_id}"
            print(message)
            logger.warning(message)
            return message

        return f"Pull Request {action}: {pr_title} ({pr_url})"

    else:
        return "Unhandled event"
    

