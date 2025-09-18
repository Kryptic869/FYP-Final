import os
import requests
from flask import Blueprint, jsonify, request
from api.github_graghql_api import create_github_issue_comment, get_github_access_token
from api.logger_config import get_logger
from database.database import add_platform_webhook, check_if_webhook_exists, save_github_repo_info
from api.cache import skip_cache


github_rest_api = Blueprint("github_rest_api", __name__)
GITHUB_REST_API_URL="https://api.github.com"

# Logging configuration
logger = get_logger("github.rest", "github_rest_api.log")


def make_github_rest_request(user_id, method, endpoint, params=None, data=None):
    """
    HELPER FUNCTION
      - Makes a GitHub REST API request using the user's access token.
      - Handles authentication and error management.

    :param user_id: The ID of the user making the request.
    :param method: HTTP method (GET, POST, PUT, DELETE, etc.).
    :param endpoint: GitHub API endpoint.
    :param params: Query parameters for the request (optional).
    :param data: JSON payload for the request (optional).
    :return: JSON response from the GitHub API.
    """
    try: 
        # Retrieve the user's GitHub access token
        access_token = get_github_access_token(user_id)
        if not access_token:
            raise ValueError("Access token not found for the user.")
        
        # Construct the full URL and headers
        url = f"{GITHUB_REST_API_URL}/{endpoint}"
        headers = {
            "Authorization": f"Bearer {access_token}",
            "Accept": "application/vnd.github.v3+json"
        }

        response = requests.request(method, url, params=params, json=data, headers=headers)
        
        if response.status_code == 204:
            return {"message": "No content", "status": 204}
        
        elif 200 <= response.status_code < 300:
            try:
                return response.json()
            except ValueError:
                logger.error(f"Success however no JSON body returned")
                return {"message": "Success however no JSON body returned", "status": response.status_code}

    except Exception as e:
        error_msg = f"Error making GitHub REST API request: {str(e)}"
        logger.error(error_msg)
        return {"error": error_msg, "status": 500}
    

@github_rest_api.route("/github/rest/gitignore", methods=["GET"])
def get_github_gitignore():
    """
    GET GITIGNORE TEMPLATES
      - Retrieves gitignore templates from GitHub using the REST API.

    :return: JSON response containing user data.
    """
    try:
        github_user_id = request.headers.get("user-id")
        if not github_user_id:
            logger.error("GET - /github/rest/gitignore: Missing required field in headers: user-id")
            raise ValueError({"error": "Missing required field in headers: user-id"})

        response = make_github_rest_request(github_user_id, "GET", "gitignore/templates")
        if "error" in response:
            logger.error(f"GET - /github/rest/gitignore: {response['error']}")
            raise Exception({"error": response["error"]})
        
        return jsonify(response), 200
    
    except Exception as e:
        error_msg = f"Error retrieving gitignore data: {str(e)}"
        logger.error(error_msg)
        return jsonify({"error": error_msg}), 500
    

@github_rest_api.route("/github/rest/licenses", methods=["GET"])
def get_licenses():
    """
    GET LICENSES
      - Retrieves licenses from GitHub using the REST API.

    :return: JSON response containing licenses.
    """
    try:
        github_user_id = request.headers.get("user-id")
        if not github_user_id:
            logger.error("GET - /github/rest/licenses: Missing required field in headers: user-id")
            raise ValueError({"error": "Missing required field in headers: user-id"})

        response = make_github_rest_request(github_user_id, "GET", "licenses")
        if "error" in response:
            logger.error(f"GET - /github/rest/licenses: {response['error']}")
            raise Exception({"error": response["error"]})
        
        return jsonify(response), 200
    
    except Exception as e:
        error_msg = f"Error retrieving licenses data: {str(e)}"
        logger.error(error_msg)
        return jsonify({"error": error_msg}), 500
    

@github_rest_api.route("/github/rest/repo", methods=["POST"])
def create_github_repository():
    """
    Create a GitHub repository using the REST API (with .gitignore, license, and readme options).

    :return: A success message with the GitHub repository details.
    """
    try:
        github_user_id = request.headers.get("user-id")
        if not github_user_id:
            logger.error("POST - /github/rest/repo: Missing required field in headers: user-id")
            raise ValueError({"error": "Missing required field in headers: user-id"})

        if not request.is_json:
            logger.error("POST - /github/rest/repo: Expected JSON request body")
            raise TypeError({"error": "Request must be a JSON object"})

        data = request.json
        repo_name = data.get("name")
        visibility = data.get("visibility", "private").lower()
        repo_desc = data.get("description", "")
        readme = data.get("readme", False)
        gitignore = data.get("gitignore", None)
        license_template = data.get("license", None)

        if not repo_name or not visibility:
            logger.error("POST - /github/rest/repo: Missing required fields in request body: name and/or visibility")
            raise ValueError({"error": "Missing required fields in request body: name and/or visibility"})
        
        payload = {
            "name": repo_name,
            "description": repo_desc,
            "private": visibility != "public",
            "auto_init": bool(readme or gitignore or license_template) # GitHub requires auto_init for any of these files
        }

        if gitignore:
            payload["gitignore_template"] = gitignore
        if license_template:
            payload["license_template"] = license_template

        response = make_github_rest_request(github_user_id, "POST", "user/repos", data=payload)
        
        if "error" in response:
            logger.error(f"POST - /github/rest/repo: {response['error']}")
            raise Exception({"error": response["error"]})

        repo_data = response # make_github_rest_request returns a parsed dict
        logger.info(f"POST - /github/rest/repo: GitHub repository created successfully: {repo_data}")

        repo_id = repo_data.get("node_id")
        repo_name = repo_data.get("name")
        repo_url = repo_data.get("html_url")

        db_message = save_github_repo_info(github_user_id, repo_id, repo_name, repo_url)
        logger.info(f"GitHub repository info saved to database: {db_message}")

        return jsonify({
            "message": "GitHub repository created successfully",
            "db_message": db_message,
            "repository": {
                "id": repo_id,
                "name": repo_name,
                "url": repo_url,
            }
        }), 201

    except Exception as e:
        error_msg = f"Error creating GitHub repository: {str(e)}"
        logger.error(error_msg)
        return jsonify({"error": error_msg}), 500


@github_rest_api.route("/github/rest/webhook", methods=["POST"])
def create_github_webhook():
    """
    Create a webhook on a specific GitHub repository.
    
    :return: A success message with the GitHub webhook details.
    """
    try:
        github_user_id = request.headers.get("user-id")
        if not github_user_id:
            logger.error("POST - /github/rest/webhook: Missing required field in headers: user-id")
            return jsonify({"error": "Missing required field in headers: user-id"}), 400
        
        data = request.json
        repo_name = data.get("repo_name")
        repo_owner = data.get("repo_owner")
        repo_id = data.get("repo_id")

        if not repo_name or not repo_owner or not repo_id:
            logger.error("POST - /github/rest/webhook: Missing required fields in request body")
            return jsonify({"error": "Missing required fields in request body: repo_name, repo_owner, repo_id"}), 400
        
        logger.info(f"POST - /github/rest/webhook: Creating webhook for repository '{repo_owner}/{repo_name}' with ID '{repo_id}'")

        webhook_exists = check_if_webhook_exists("github", repo_id=repo_id)
        logger.info(f"POST - /github/rest/webhook: webhook check for repo '{repo_id}': {webhook_exists}")

        if webhook_exists:
            logger.warning(f"Webhook already exists for repository '{repo_id}'. Skipping creation.")
            return jsonify({"message": "Webhook already exists for this repository"}), 200
        
        webhook_secret = os.urandom(32).hex()

        webhook_payload = {
            "name": "web",
            "active": True,
            "events": ["*"],
            "config": {
                "url": "https://fyp-h2cs.onrender.com/github-webhook",
                "content_type": "json",
                "secret": webhook_secret,
                "insecure_ssl": "0"
            }
        }
        logger.info(f"POST - /github/rest/webhook: Webhook payload: {webhook_payload}")
        endpoint = f"repos/{repo_owner}/{repo_name}/hooks"

        response = make_github_rest_request(github_user_id, "POST", endpoint, data=webhook_payload)
        logger.info(f"GitHub returned {response}")

        # Extracting the webhook ID from the response
        data_response = response

        if "error" in data_response:
            logger.error(f"POST - /github/rest/webhook: {data_response['error']}")
            return jsonify({"error": data_response["error"]}), data_response.get("status", 500)

        webhook_id = data_response.get("id")
        if not webhook_id:
            logger.error(f"POST - /github/rest/webhook: Failed to find GitHub webhook ID after creation. Response: {data_response}")
            return TypeError({"error": "Failed to create GitHub webhook. No webhook ID found in the response"}), 500

        webhook_response = add_platform_webhook("github", webhook_id, webhook_secret, repo_id=repo_id)
        logger.info(f"POST - /github/rest/webhook: '{webhook_response}' with ID '{webhook_id}'")

        return jsonify({
            "message": "GitHub webhook created successfully",
            "webhook": {
                "id": webhook_id,
                "url": data_response.get("url"),
                "events": data_response.get("events"),
                "message": webhook_response,
            }
        }), 201

    except Exception as e:
        error_msg = f"Error creating GitHub webhook: {str(e)}"
        logger.error(error_msg)
        return jsonify({"error": error_msg}), 500

    
@github_rest_api.route("/github/rest/create-branch", methods=["POST"])
def create_github_branch(github_user_id=None, data=None):
    """
    Create a new branch in a GitHub repository.

    :param github_user_id: The user ID of the GitHub user (optional, used for internal calls).
    :param data: The data for the issue (optional, used for internal calls).
    :return: JSON response containing the created branch information or an error message.
    """
    try:
        # If called via API (externally)
        if request.is_json and not data:
            data = request.json # Get JSON data from the request
            github_user_id = request.headers.get("user-id") # Get user ID from the headers
        
        # Validating the user ID
        if not github_user_id:
            logger.error("POST - /github/rest/create-branch: Missing required field in headers: user-id")
            return jsonify({"error": "Missing required field in headers: user-id"}), 400

        if not data or not isinstance(data, dict):
            logger.error("POST - /github/issues: Missing request data")
            raise ValueError({"error": "Missing request data"})

        repo_name = data.get("repo_name")
        repo_owner = data.get("repo_owner")
        new_branch_name = data.get("branch_name")
        base_branch = data.get("base_branch", "main")  # Default to 'main'
        issue_id = data.get("issue_id")
        issue_number = data.get("issue_number")
        trello_user = data.get("trello_user")
        trello_list = data.get("trello_list", "In Progress")  # Default to 'In Progress'

        # Validating required fields
        if not all([repo_name, repo_owner, new_branch_name]):
            logger.error("POST - /github/rest/create-branch: Missing required fields in request body")
            return jsonify({"error": "Missing fields: repo_name, repo_owner, new_branch_name"}), 400
        
        # Step 1: Get the latest commit SHA from the base branch
        ref_endpoint = f"repos/{repo_owner}/{repo_name}/git/refs/heads/{base_branch}"
        ref_response = make_github_rest_request(github_user_id, "GET", ref_endpoint)
        
        if "error" in ref_response:
            logger.error(f"POST - /github/rest/create-branch: {ref_response['error']}")
            return jsonify({"error": ref_response["error"]}), ref_response.get("status", 500)

        base_commit_sha = ref_response.get("object", {}).get("sha")
        
        if not base_commit_sha:
            logger.error(f"POST - /github/rest/create-branch: Base branch '{base_branch}' not found.")
            return jsonify({"error": f"Base branch '{base_branch}' not found."}), 404

        # Step 2: Create the new branch
        create_branch_endpoint = f"repos/{repo_owner}/{repo_name}/git/refs"
        new_branch_payload = {
            "ref": f"refs/heads/{new_branch_name}",
            "sha": base_commit_sha
        }

        skip_cache[f"skip:github:create:branch:{new_branch_name}"] = True  # Skip echo create for this branch

        logger.info(f"POST - /github/rest/create-branch: Creating branch '{new_branch_name}' from base branch '{base_branch}' with SHA '{base_commit_sha}'")
        create_response = make_github_rest_request(github_user_id, "POST", create_branch_endpoint, data=new_branch_payload)
        logger.info(f"POST - /github/rest/create-branch: Response: {create_response}")
        
        if "error" in create_response:
            logger.error(f"POST - /github/rest/create-branch: {create_response['error']}")
            return jsonify({"error": create_response["error"]}), create_response.get("status", 500)
        
        # Successfully created the branch
        branch_data = create_response
        logger.info(f"POST - /github/rest/create-branch: Branch '{new_branch_name}' created successfully.")

        # Building the GitHub web URL for the branch
        branch_url = f"https://github.com/{repo_owner}/{repo_name}/tree/{new_branch_name}"
        commit_sha = branch_data.get("object", {}).get("sha")

        comment_text = f"🚀 **Branch Created by Trello Action**\n'{trello_user}' moved the linked Trello card to '{trello_list}' list resulting in a new branch '{new_branch_name}' being created.\nBranch URL: {branch_url}"

        comment_payload = {
            "repo_name": repo_name,
            "repo_owner": repo_owner,
            "issue_number": issue_number,
            "body": comment_text
        }

        # Add GitHub comment to the issue
        skip_cache[f"skip:github:comment:{issue_id}"] = True
        create_github_issue_comment(github_user_id, comment_payload)

        return jsonify({
            "message": f"Branch '{new_branch_name}' created successfully.",
            "branch": {
                "name": new_branch_name,
                "commit_sha": commit_sha,
                "url": branch_url,
            }
        }), 201
        
    except Exception as e:
        error_msg = f"Error creating GitHub branch: {str(e)}"
        logger.error(error_msg)
        return jsonify({"error": error_msg}), 500


@github_rest_api.route("/github/rest/<repo_owner>/<repo_name>/issue/<issue_number>/close", methods=["PATCH"])
def close_github_issue(repo_owner, repo_name, issue_number, github_user_id=None):
    """
    Close a specific issue in a GitHub repository.
    The new list ID is updated in the database.
    \nThis function supports both:
      - External API calls (using Flask `request`)
      - Internal calls (passing `github_user_id` directly)

    :param repo_owner: The owner of the GitHub repository.
    :param repo_name: The name of the GitHub repository.
    :param issue_number: The number of the issue to close.
    :param github_user_id: The user ID of the GitHub user (optional, used for internal calls).
    :return: JSON response indicating the success or failure of the issue closure.
    """
    try:
        # If called via API (externally)
        header_user = request.headers.get("user-id")  # Get user ID from the headers
        external_call = bool(header_user)  # Check if called via API

        if external_call:
            github_user_id = header_user

        if not github_user_id:
            logger.error("PATCH - /github/rest/<repo_owner>/<repo_name>/issue/<issue_number>/close: Missing required field in headers: user-id")
            return jsonify({"error": "Missing required field in headers: user-id"}), 400

        # Make the API request to close the issue
        close_issue_endpoint = f"repos/{repo_owner}/{repo_name}/issues/{issue_number}"
        close_issue_payload = {
            "state": "closed"
        }

        response = make_github_rest_request(github_user_id, "PATCH", close_issue_endpoint, data=close_issue_payload)
        logger.info(f"PATCH - /github/rest/{repo_owner}/{repo_name}/issue/{issue_number}/close: Response: {response}")

        if "error" in response:
            logger.error(f"PATCH - /github/rest/{repo_owner}/{repo_name}/issue/{issue_number}/close: {response['error']}")
            return jsonify(response), response.get("status", 500)

        return jsonify({"message": f"Issue #{issue_number} closed successfully."}), 200

    except Exception as e:
        error_msg = f"Error closing GitHub issue: {str(e)}"
        logger.error(error_msg)
        return jsonify({"error": error_msg}), 500


@github_rest_api.route("/github/rest/delete-branch/<repo_owner>/<repo_name>/<branch>", methods=["DELETE"])
def delete_github_branch(repo_owner, repo_name, branch, github_user_id=None):
    """
    Delete a specific branch in a GitHub repository.
    \nThis function supports both:
        - External API calls (using Flask `request`)
        - Internal calls (passing `github_user_id` directly)

    :param repo_owner: The owner of the GitHub repository.
    :param repo_name: The name of the GitHub repository.
    :param branch: The name of the branch to delete.
    :param github_user_id: The user ID of the GitHub user (optional, used for internal calls).
    :return: JSON response indicating the success or failure of the branch deletion.
    """
    branch = branch.strip()  # Ensure branch name is stripped of whitespace

    try:
        # If called via API (externally)
        header_user = request.headers.get("user-id")  # Get user ID from the headers
        external_call = bool(header_user)  # Check if called via API

        if external_call:
            github_user_id = header_user

        if not github_user_id:
            logger.error("DELETE - /github/rest/delete-branch/<branch>: Missing required field in headers: user-id")
            return jsonify({"error": "Missing required field in headers: user-id"}), 400

        response = make_github_rest_request(github_user_id, "DELETE", f"repos/{repo_owner}/{repo_name}/git/refs/heads/{branch}")
        logger.info(f"DELETE - /github/rest/delete-branch/{repo_owner}/{repo_name}/{branch}: Response: {response}")

        if "error" in response:
            logger.error(f"DELETE - /github/rest/delete-branch/{repo_owner}/{repo_name}/{branch}: {response['error']}")
            return jsonify(response), response.get("status", 500)

        return jsonify({"message": f"Branch '{branch}' deleted successfully."}), 200

    except Exception as e:
        error_msg = f"Error deleting GitHub branch: {str(e)}"
        logger.error(error_msg)
        return jsonify({"error": error_msg}), 500


@github_rest_api.route("/github/rest/repos/<repo_owner>/<repo_name>/<branch>", methods=["GET"])
def rest_get_github_branch_url(repo_owner, repo_name, branch, github_user_id=None):
    """
    Get the URL of a specific branch in a GitHub repository.
    The new list ID is updated in the database.
    \nThis function supports both:
      - External API calls (using Flask `request`)
      - Internal calls (passing `github_user_id` directly)

    :param repo_owner: The owner of the GitHub repository.
    :param repo_name: The name of the GitHub repository.
    :param branch: The name of the branch to retrieve the URL for.
    :param github_user_id: The user ID of the GitHub user (optional, used for internal calls).
    :return: JSON response containing the branch URL or an error message.
    """
    branch = branch.strip()  # Ensure branch name is stripped of whitespace

    try:
        # If called via API (externally)
        header_user = request.headers.get("user-id")  # Get user ID from the headers
        external_call = bool(header_user)  # Check if called via API

        if external_call:
            github_user_id = header_user

        if not github_user_id:
            logger.error("GET - /github/rest/repos/<repo_owner>/<repo_name>/<branch>: Missing required field in headers: user-id")
            return jsonify({"error": "Missing required field in headers: user-id"}), 400

        response = make_github_rest_request(github_user_id, "GET", f"repos/{repo_owner}/{repo_name}/branches/{branch}")
        logger.info(f"GET - /github/rest/repos/{repo_owner}/{repo_name}/{branch}: Response: {response}")
        
        if "error" in response:
            logger.error(f"GET - /github/rest/repos/<repo_owner>/<repo_name>/<branch>: {response['error']}")
            return jsonify(response), response.get("status", 500)

        branch_page_url = response.get("_links", {}).get("html")

        if external_call:
            # If called via API, return the branch URL
            return jsonify({"branch_url": branch_page_url}), 200
        return branch_page_url  # If called internally, return the URL directly

    except Exception as e:
        error_msg = f"Error retrieving GitHub branch URL: {str(e)}"
        logger.error(error_msg)
        return jsonify({"error": error_msg}), 500


@github_rest_api.route("/github/rest/merge-pr", methods=["POST"])
def merge_github_pull_request(github_user_id=None, data=None):
    """
    Merge an open GitHub pull request using the REST API.

    :param github_user_id: The user ID of the GitHub user (optional, used for internal calls).
    :param data: The data for the pull request (optional, used for internal calls).
    :return: JSON response containing the merge status or an error message.
    """
    try:
        # If called via API (externally)
        if request.is_json and not data:
            data = request.json # Get JSON data from the request
            github_user_id = request.headers.get("user-id")

        # Validating the user ID
        if not github_user_id:
            logger.error("POST - /github/rest/merge-pr: Missing required field in headers: user-id")
            return jsonify({"error": "Missing required field in headers: user-id"}), 400

        if not data or not isinstance(data, dict):
            logger.error("POST - /github/rest/merge-pr: Missing request data")
            return jsonify({"error": "Missing request data"}), 400

        # Extracting required fields from the data
        repo_name = data.get("repo_name")
        repo_owner = data.get("repo_owner")
        pr_id = data.get("pr_id")
        pr_number = data.get("pr_number")
        trello_user = data.get("trello_user")
        trello_list = data.get("trello_list")
        issue_id = data.get("issue_id")
        issue_number = data.get("issue_number")

        skip_cache[f"skip:github:merge:{pr_id}"] = True  # Skip echo merge for this PR

        if not repo_name or not repo_owner or not pr_number: 
            logger.error("POST - /github/rest/merge-pr: Missing required fields in request body")
            return jsonify({"error": "Missing fields: repo_name, repo_owner, pr_id, pr_number, trello_user, trello_list, issue_id, issue_number"}), 400

        merge_endpoint = f"repos/{repo_owner}/{repo_name}/pulls/{pr_number}/merge"
        merge_payload = {
            "commit_title": f"Merge pull request #{pr_number} from {repo_owner}/{repo_name}",
            "commit_message": f"Pull request #{pr_number} merged by Trello user '{trello_user}' moving the linked Trello card to '{trello_list}' list.",
            "merge_method": "merge"
        }

        logger.info(f"POST - /github/rest/merge-pr: Attempting to merge PR #{pr_number} in {repo_owner}/{repo_name}")
        response = make_github_rest_request(github_user_id, "PUT", merge_endpoint, data=merge_payload)
        
        if "error" in response:
            logger.error(f"POST - /github/rest/merge-pr: {response['error']}")
            return jsonify({"error": response["error"]}), response.get("status")
        
        else:
            logger.info(f"POST - /github/rest/merge-pr: PR #{pr_number} merged successfully.")

        # Successfully merged the pull request
        comment_text = f"🎉 **Pull Request Merged**\nPull request #{pr_number} has been successfully merged by Trello user '{trello_user}' by moving the linked Trello card to '{trello_list}' list."

        comment_data = {
            "repo_name": repo_name,
            "repo_owner": repo_owner,
            "issue_number": issue_number,
            "body": comment_text
        }

        skip_cache[f"skip:github:comment:{issue_id}"] = True

        create_github_issue_comment(github_user_id, comment_data)

        return jsonify({
            "message": f"Pull request #{pr_number} merged successfully.",
            "merge_data": response
        }), 200

    except Exception as e:
        error_msg = f"Error merging GitHub pull request: {str(e)}"
        logger.error(error_msg)
        return jsonify({"error": error_msg}), 500