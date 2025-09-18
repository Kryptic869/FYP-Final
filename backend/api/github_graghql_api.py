import os
from dotenv import load_dotenv
import requests
from flask import Blueprint, g, jsonify, request, session
from api.logger_config import get_logger
from api.trello_api import attach_to_trello_card, comment_on_trello_card
from database.database import add_or_update_issue_card_link, get_token, get_user_info, save_github_issue_info, save_github_repo_info
from api.cache import skip_cache


github_graphql_api = Blueprint("github_graphql_api", __name__)
GITHUB_GRAPHQL_API_URL="https://api.github.com/graphql"

# Loading environment variables from .env file
load_dotenv()

# Backend URL
BACKEND_URL = os.getenv("BACKEND_URL")

# Logging configuration
logger = get_logger("github.graphql", "github_graphql_api.log")
# TODO: ADD LOGGING TO .LOG FILE


def get_github_access_token(user_id):
    """
    HELPER FUNCTION - Getting GitHub Token from the database.
    
    :param user_id: The user ID of the user.
    :return: The GitHub OAuth token for the user.
    """
    try:
        access_token = get_token("github", user_id)

        if not access_token:
            logger.error(f"No GitHub OAuth token found for user {user_id}. Please log in again.")
            raise LookupError({"error": "No GitHub OAuth token found. Please log in."})
        
        return access_token
    
    except Exception as e:
        error_msg = f"Error retrieving the GitHub access token: {str(e)}"
        logger.error(error_msg)
        return jsonify({"error": error_msg}), 500


def make_github_graphql_request(user_id, query, variables=None):
    """
    HELPER FUNCTION - Make a request to the GitHub GraphQL API.
    
    :param user_id: The user ID of the user.
    :param query: The GraphQL query to execute.
    :param variables: The variables for the GraphQL query.
    :return: The response from the GitHub GraphQL API.
    """
    try:
        access_token = get_github_access_token(user_id)
    
        headers = {
            "Authorization": f"Bearer {access_token}",
            "Content-Type": "application/json",
        }

        payload = {
            "query": query,
            "variables": variables or {}
        }

        response = requests.post(GITHUB_GRAPHQL_API_URL, headers=headers, json=payload)
        if response.status_code == 200:
            result = response.json()

            if "errors" in result:
                error_messages = [e.get("message") for e in result["errors"]]
                error_msg = f"GitHub GraphQL API returned errors: {error_messages}"
                logger.error(error_msg)
                raise ValueError(error_msg)
            
            return result
        
        else:
            error_msg = f"GitHub GraphQL API request failed with status code {response.status_code}: {response.text}"
            logger.error(error_msg)
            raise ValueError(error_msg)
    
    except Exception as e:
        error_msg = f"Error making GitHub GraphQL request: {str(e)}"
        logger.error(error_msg)
        return {"error": error_msg}, 500


# Retrieving GitHub user information from database
@github_graphql_api.route("/github/user", methods=["GET"])
def get_github_user():
    """
    Get the authenticated GitHub user's information.

    :return: The user's information.
    """
    try:
        github_user_id = request.headers.get("user-id")
        if not github_user_id:
            logger.error("GET - /github/user: No user ID provided in the headers.")
            raise ValueError({"error": "Missing required field in headers: user-id"})
    
        user_info = get_user_info("github", github_user_id)

        if not user_info:
            logger.error("GET - /github/user: Failed to retrieve GitHub user information.")
            raise LookupError({"error": "Failed to retrieve GitHub user information."})

        return jsonify(user_info), 200

    except Exception as e:
        error_msg = f"An error occurred while retrieving GitHub user information: {str(e)}"
        logger.error(error_msg)
        return jsonify({"error": error_msg}), 500   


@github_graphql_api.route("/github/repos", methods=["GET"])
def get_github_repos():
    """
    Gets the last 7 modified GitHub repositories for the authenticated user.
    
    :return: A list of repositories.
    """
    try: 
        github_user_id = request.headers.get("user-id")
        if not github_user_id:
            raise ValueError({"error": "Missing user ID in request headers"})
        
        query = """
        query {
            viewer {
            login
            repositories(first: 7, orderBy: {field: UPDATED_AT, direction: DESC}) {
                nodes {
                    name
                    id
                    description
                    url
                    createdAt
                    updatedAt
                    }
                }
            }
        }
        """

        return make_github_graphql_request(github_user_id, query)
    
    except Exception as e:
        error_msg = f"Error fetching GitHub repositories: {str(e)}"
        logger.error(error_msg)
        return jsonify({"error": error_msg}), 500


@github_graphql_api.route("/github/prs", methods=["GET"])
def get_github_pull_requests():
    """
    Fetching 10 pull requests from the authenticated user's repositories.
    
    :return: A list of pull requests.
    """
    try:
        github_user_id = request.headers.get("user-id")
        if not github_user_id:
            raise ValueError({"error": "Missing required field in headers: user-id"})
        
        query = """
        query {
            viewer {
                login
                pullRequests(first: 10, states: OPEN, orderBy: {field: UPDATED_AT, direction: DESC}) {
                    nodes {
                        id
                        title
                        url
                        createdAt
                        updatedAt
                        state
                        author {
                            login
                        }
                    }
                }
            }
        }
        """

        return make_github_graphql_request(github_user_id, query)
    
    except Exception as e:
        error_msg = f"Error fetching GitHub pull requests: {str(e)}"
        logger.error(error_msg)
        return jsonify({"error": error_msg}), 500
    

@github_graphql_api.route("/github/repos/details", methods=["GET"])
def get_github_repo_details():
    """
    Fetching 10 repositories along with their details such as branches, issues etc...
    
    :return: A list of 10 repositories with their details.
    """
    try:
        github_user_id = request.headers.get("user-id")
        if not github_user_id:
            raise ValueError({"error": "Missing required field in headers: user-id"})
        
        query = """
        query {
            viewer {
                login
                repositories(first: 10, orderBy: {field: UPDATED_AT, direction: DESC}) {
                    nodes {
                        name
                        url
                        id
                        createdAt
                        updatedAt
                        owner {
                            login
                        }
                        defaultBranchRef {
                            name
                        }
                        issues(first: 5, states: OPEN) {
                            nodes {
                                id
                                title
                                url
                                createdAt
                            }
                        }
                    }
                }
            }
        }
        """

        return make_github_graphql_request(github_user_id, query)
    
    except Exception as e:
        error_msg = f"Error fetching GitHub repository details: {str(e)}"
        logger.error(error_msg)
        return jsonify({"error": error_msg}), 500


@github_graphql_api.route("/github/issues", methods=["GET"])
def get_github_issues():
    """
    Fetching 5 issues from a specific GitHub repository.

    :return: A list of 5 issues.
    """
    try:
        github_user_id = request.headers.get("user-id")
        if not github_user_id:
            raise ValueError({"error": "Missing required field in headers: user-id"})
        
        repo_owner = request.args.get("repo_owner")
        repo_name = request.args.get("repo_name")

        if not repo_owner or not repo_name:
            raise ValueError({"error": "Missing required query parameters: repo_owner, repo_name"})

        query = """
        query ($repo_owner: String!, $repo_name: String!) {
            repository(owner: $repo_owner, name: $repo_name) {
                issues(first: 15, states: OPEN) {
                    nodes {
                        title
                        number
                        id
                        body
                        url
                        createdAt
                        author {
                            login
                        }
                    }
                }
            }
        }
        """

        variables = {
            "repo_owner": repo_owner,
            "repo_name": repo_name
        }

        return make_github_graphql_request(github_user_id, query, variables)
    
    except Exception as e:
        error_msg = f"Error fetching GitHub issues: {str(e)}"
        logger.error(error_msg)
        return jsonify({"error": error_msg}), 500
    

@github_graphql_api.route("/github/issues/<id>", methods=["GET"])
def get_github_issue_title(id, github_user_id=None):
    """
    Fetching a specific GitHub issue title by its ID.
    \nThis function supports both:
      - External API calls (using Flask `request`)
      - Internal calls (passing `id` and `github_user_id` directly)

    :param id: The ID of the issue.
    :param github_user_id: The user ID of the GitHub user (optional, used for internal calls).
    :return: The details of the issue.
    """
    try:
        # If called via API (externally)
        if not request.is_json:
            github_user_id = request.headers.get("user-id")  # Get user ID from the headers

        # Validating required fields
        if not github_user_id:
            logger.error("GET - /github/issues/<id>: Missing required field in headers: user-id")
            raise ValueError({"error": "Missing required field in headers: user-id"})
        
        query = """
        query ($issueId: ID!) {
            node(id: $issueId) {
                ... on Issue {
                    title
                }
            }
        }
        """

        variables = {"issueId": id}

        response = make_github_graphql_request(github_user_id, query, variables)

        title = response["data"]["node"]["title"]
        return title

    except Exception as e:
        error_msg = f"Error fetching GitHub issue by ID: {str(e)}"
        logger.error(error_msg)
        return jsonify({"error": error_msg}), 500

@github_graphql_api.route("/github/issues/number/<id>", methods=["GET"])
def get_github_issue_number(id, github_user_id=None):
    """
    Fetching a specific GitHub issue by its ID.
    \nThis function supports both:
      - External API calls (using Flask `request`)
      - Internal calls (passing `id` and `github_user_id` directly)

    :param id: The ID of the issue.
    :param github_user_id: The user ID of the GitHub user (optional, used for internal calls).
    :return: The details of the issue.
    """
    try:
        # If called via API (externally)
        if not request.is_json:
            github_user_id = request.headers.get("user-id") # Get user ID from the headers

        # Validating required fields
        if not github_user_id:
            logger.error("GET - /github/issues/number/<id>: Missing required field in headers: user-id")
            raise ValueError({"error": "Missing required field in headers: user-id"})
        
        query = """
        query ($issueId: ID!) {
            node(id: $issueId) {
                ... on Issue {
                    number
                }
            }
        }
        """

        variables = {"issueId": id}

        response = make_github_graphql_request(github_user_id, query, variables)

        number = response["data"]["node"]["number"]
        return number
    
    except Exception as e:
        error_msg = f"Error fetching GitHub issue by ID: {str(e)}"
        logger.error(error_msg)
        return jsonify({"error": error_msg}), 500


@github_graphql_api.route("/github/repos/id", methods=["GET"])
def get_github_repo_id():
    """
    Fetching the ID of a specific GitHub repository.

    :return: The ID of the repository.
    """
    try:
        github_user_id = request.headers.get("user-id")
        if not github_user_id:
            raise ValueError({"error": "Missing required field in headers: user-id"})
        
        repo_owner = request.args.get("repo_owner")
        repo_name = request.args.get("repo_name")

        if not repo_owner or not repo_name:
            raise ValueError({"error": "Missing required query parameters: repo_owner, repo_name"})

        query = """
        query ($repo_owner: String!, $repo_name: String!) {
            repository(owner: $repo_owner, name: $repo_name) {
                id
            }
        }
        """

        variables = {
            "repo_owner": repo_owner,
            "repo_name": repo_name
        }

        return make_github_graphql_request(github_user_id, query, variables)

    except Exception as e:
        error_msg = f"Error fetching GitHub repository ID: {str(e)}"
        logger.error(error_msg)
        return jsonify({"error": error_msg}), 500 
    

@github_graphql_api.route("/github/branches/<ref>", methods=["GET"])
def get_github_branch_url(ref, github_user_id=None, repo_owner=None, repo_name=None):
    """
    Fetch the URL of a specific branch in a GitHub repository.
    Supports both external API calls (via Flask request) and internal calls (passing arguments directly).

    Query parameters (for external call):
        repo_owner: The owner of the repository.
        repo_name: The name of the repository.

    :param ref: The branch name (from the URL path).
    :param github_user_id: The user ID of the GitHub user (optional, used for internal calls).
    :param repo_owner: The owner of the repository (optional, used for internal calls).
    :param repo_name: The name of the repository (optional, used for internal calls).
    :return: The URL of the branch.
    """
    try:
        # If called via API (externally)
        header_user = request.headers.get("user-id")  # Get user ID from the headers
        external_call = bool(header_user)  # Check if called via API

        if external_call:
            github_user_id = header_user
            repo_owner = request.args.get("repo_owner")
            repo_name = request.args.get("repo_name")

        # Validating required fields
        if not github_user_id:
            msg = "Missing required field in headers: user-id"
            logger.error("GET - /github/branches/<ref>: " + msg)
            if external_call:
                return jsonify({"error": msg}), 400
            raise ValueError(msg)
        
        if not repo_owner or not repo_name:
            msg = "Missing required query params: repo_owner, repo_name"
            logger.error(msg)
            if external_call:
                return jsonify({"error": msg}), 400
            raise ValueError(msg)

        # Constructing the GraphQL query to fetch the branch URL
        query = """
        query ($repo_owner: String!, $repo_name: String!, $refExpr: String!) {
            repository(owner: $repo_owner, name: $repo_name) {
                object(expression: $refExpr) {
                    ... on Commit {
                        url
                    }
                }
            }
        }
        """

        variables = {
            "repo_owner": repo_owner,
            "repo_name": repo_name,
            "refExpr": f"refs/heads/{ref}"
        }

        try:

            response = make_github_graphql_request(github_user_id, query, variables)
            logger.info(f"GET - /github/branches/{ref}: Response from GitHub API: {response}")

            branch = (response.get("data") or {}).get("repository", {}).get("ref")

        except Exception as e:
            error_msg = f"Error fetching branch URL: {str(e)}"
            logger.error(error_msg)
            if external_call:
                return jsonify({"error": error_msg}), 500
            raise RuntimeError(error_msg)

        if not branch or not branch.get("target"):
            msg = f"Branch '{ref}' not found in repository '{repo_owner}/{repo_name}'."
            logger.error("GET - /github/branches/<ref>: " + msg)
            if external_call:
                return jsonify({"error": msg}), 404
            raise LookupError(msg)

        branch_url = branch["target"]["url"]
        
        if external_call:
            return jsonify({"branch_url": branch_url}), 200
        return branch_url

    except Exception as e:
        error_msg = f"Error fetching branch URL: {str(e)}"
        logger.error(error_msg)
        if 'external_call' in locals() and external_call:
            return jsonify({"error": error_msg}), 500
        return {"error": error_msg}, 500


@github_graphql_api.route("/github/issues", methods=["POST"])
def create_github_issue(github_user_id=None, data=None):
    """
    Create a new GitHub issue in a specific repository and saves it to the database.
    \nThis function supports both:
      - External API calls (using Flask `request`)
      - Internal calls (passing `github_user_id` and `data` directly)

    :param github_user_id: The user ID of the GitHub user (optional, used for internal calls).
    :param data: The data for the issue (optional, used for internal calls).

    :return: The details of the created issue.
    """
    try: 
        # If called via API (externally)
        if request.is_json and not data:
            data = request.json # Get JSON data from the request
            github_user_id = request.headers.get("user-id") # Get user ID from the headers
        
        # Validating required fields
        if not github_user_id:
            logger.error("POST - /github/issues: Missing required header: user-id")
            raise ValueError({"error": "Missing required header: user-id"})
        
        if not data or not isinstance(data, dict):
            logger.error("POST - /github/issues: Missing request data")
            raise ValueError({"error": "Missing request data"})
        
        logger.info(f"POST - /github/issues: Received request to create issue with data: {data}")

        repository_id = data.get("repository_id")
        issue_title = data.get("title")
        issue_body = data.get("body")
        trello_card_url = data.get("trello_card_url")
        trello_card_id = data.get("trello_card_id")
        trello_user = data.get("trello_user")

        if not repository_id or not issue_title:
            logger.error("POST - /github/issues: Missing required fields in request body: repository_id, title")
            raise ValueError({"error": "Missing required fields in request body: repository_id, title"})
        
        mutation = """
        mutation ($repository_id: ID!, $title: String!, $body: String!) {
            createIssue(input: {
                repositoryId: $repository_id, 
                title: $title, 
                body: $body
            }) {
                issue {
                    id
                    title
                    url
                    state
                    number
                }
            }
        }
        """

        variables = {
            "repository_id": repository_id,
            "title": issue_title,
            "body": issue_body or ""
        }

        gql_payload = make_github_graphql_request(github_user_id, mutation, variables)
        
        logger.info(f"POST - /github/issues: Response from GitHub API: {gql_payload}")

        # Extracting issue details from the response
        issue_payload = gql_payload["data"]["createIssue"]["issue"]

        # if not issue_payload or "id" not in issue_payload:
        #     error_msg = "POST - /github/issues: Failed to create issue. Response does not contain issue ID."
        #     logger.error(error_msg)
        #     raise LookupError({"error": error_msg})

        issue_id = issue_payload["id"]
        issue_url = issue_payload["url"]
        issue_state = issue_payload["state"]
        issue_number = issue_payload["number"]

        skip_cache[f"skip:github:create:{issue_id}"] = True  # Skip cache for this issue creation

        logger.info(f"POST - /github/issues: Issue created with ID: {issue_id}")

        # Saving the issue to the database
        db_response = save_github_issue_info(issue_id, repository_id, issue_title, issue_url, issue_state)
        logger.info(f"POST - /github/issues: Database response for issue creation: {db_response}")
        message = f"GitHub issue created successfully with ID: '{issue_id}' and saved to the database."

        # Saving issue-card link if Trello card ID is provided
        if trello_card_id:
            logger.info(f"POST - /github/issues: Trello card ID provided: {trello_card_id}. Adding link to issue.")
            card_link_response = add_or_update_issue_card_link(issue_id, trello_card_id)

            repo_details = get_github_repo_by_id(repository_id, github_user_id)
            repo_owner = repo_details["data"]["node"]["owner"]["login"]
            repo_name = repo_details["data"]["node"]["name"]

            comment_text = f"🚀 **Issue Created by Trello Action**\n{trello_user} created a new card in Trello. It has been linked to this GitHub issue\nLinked Trello card: [{issue_title}]({trello_card_url})"

            comment_payload = {
                "repo_name": repo_name,
                "repo_owner": repo_owner,
                "issue_number": issue_number,
                "body": comment_text
            }

            # Skip cache for this comment
            skip_cache[f"skip:github:comment:{issue_id}"] = True  

            create_github_issue_comment(github_user_id, comment_payload)

            message = "GitHub issue created, saved to the database, and linked to Trello card successfully." 
            logger.info(f"POST - /github/issues: Database response for issue-card link creation: {card_link_response}")

        return jsonify({
            "issue_id": issue_id,
            "issue_url": issue_url,
            "details": gql_payload,
            "message": message
        }), 201
    
    except Exception as e:
        error_msg = f"Error creating GitHub issue: {str(e)}"
        logger.error(error_msg)
        return jsonify({"error": error_msg}), 500


@github_graphql_api.route("/github/issues/create", methods=["POST"])
def create_github_issue_with_repo_lookup():
    """
    Create a new GitHub issue in a specific repository by looking up the repository ID.

    :return: The details of the created issue.
    """
    try: 
        if not request.is_json:
            raise TypeError({"error": "Request must be in JSON format"})
        
        github_user_id = request.headers.get("user-id")
        if not github_user_id:
            raise ValueError({"error": "Missing required field in headers: user-id"})
        

        data = request.get_json(force=True)
        repo_owner = data.get("repo_owner")
        repo_name = data.get("repo_name")
        issue_title = data.get("title")
        issue_body = data.get("body")

        if not repo_owner or not repo_name or not issue_title:
            logger.error("POST - /github/issues/create: Missing required fields in request body: repo_owner, repo_name, title")
            raise ValueError({"error": "Missing required fields in request body: repo_owner, repo_name, title"})

        # Step 1 - Get Repository ID
        query = """
        query ($repo_owner: String!, $repo_name: String!) {
            repository(owner: $repo_owner, name: $repo_name) {
                id
            }
        }
        """
        repo_variables = {"repo_owner": repo_owner, "repo_name": repo_name}
        repo_response = make_github_graphql_request(github_user_id, query, repo_variables)

        repo_data = repo_response.get_json()

        # Error handling if repository ID is not found
        if "data" not in repo_data or "repository" not in repo_data["data"] or not repo_data["data"]["repository"]:
            raise ValueError({"error": "Failed to fetch repository ID"})
    
        repository_id = repo_data["data"]["repository"]["id"]

        # Step 2 - Create GitHub Issue using Repository ID
        issue_mutation = """
        mutation ($repository_id: ID!, $title: String!, $body: String!) {
            createIssue(input: {
                repositoryId: $repository_id, 
                title: $title, 
                body: $body
            }) {
                issue {
                    id
                    title
                    url
                    createdAt
                }
            }
        }
        """

        issue_variables = {
            "repository_id": repository_id,
            "title": issue_title,
            "body": issue_body or ""
        }

        return make_github_graphql_request(github_user_id, issue_mutation, issue_variables)

    except Exception as e:
        error_msg = f"Error creating GitHub issue with repository lookup: {str(e)}"
        logger.error(error_msg)
        return jsonify({"error": error_msg}), 500
    

@github_graphql_api.route("/github/comment", methods=["POST"])
def create_github_issue_comment(github_user_id=None, data=None):
    """
    Create a comment on a GitHub issue or pull request.
    \nThis function supports both:
      - External API calls (using Flask `request`)
      - Internal calls (passing `github_user_id` and `data` directly)

    :param github_user_id: The user ID of the GitHub user (optional, used for internal calls).
    :param data: The data for the issue (optional, used for internal calls).

    :return: A success message with the GitHub comment details.
    """
    try:
        # If called via API (externally)
        if request.is_json and not data:
            data = request.json # Get JSON data from the request
            github_user_id = request.headers.get("user-id") # Get user ID from the headers

        # Validating required fields
        if not github_user_id:
            logger.error("POST - /github/rest/comment: Missing required field in headers: user-id")
            return jsonify({"error": "Missing required field in headers: user-id"}), 400
        
        if not data or not isinstance(data, dict):
            logger.error("POST - /github/issues: Missing request data")
            raise ValueError({"error": "Missing request data"})
        
        issue_number = data.get("issue_number")
        repo_name = data.get("repo_name")
        repo_owner = data.get("repo_owner")
        comment_body = data.get("body")

        if not all([issue_number, repo_name, repo_owner, comment_body]):
            logger.error("POST - /github/rest/comment: Missing required fields in request body")
            return jsonify({"error": "Missing required fields in request body: issue_number, repo_name, repo_owner, body"}), 400

        id_query = """
        query ($repo_owner: String!, $repo_name: String!, $issue_number: Int!) {
            repository(owner: $repo_owner, name: $repo_name) {
                issue(number: $issue_number) { id }
            }
        }
        """

        id_variables = {
            "repo_owner": repo_owner,
            "repo_name": repo_name,
            "issue_number": issue_number
        }

        result = make_github_graphql_request(github_user_id, id_query, id_variables)
        issue_id = result["data"]["repository"]["issue"]["id"]

        comment_mutation = """
        mutation ($subjectID: ID!, $body: String!) {
            addComment(input: {
                subjectId: $subjectID,
                body: $body,
            }) {
                commentEdge {
                    node { 
                        id
                        url
                    }
                }
            }
        }
        """

        comment_variables = {
            "subjectID": issue_id,
            "body": comment_body
        }

        response = make_github_graphql_request(github_user_id, comment_mutation, comment_variables)

        logger.info(f"POST - /github/rest/comment: Response from GitHub API: {response}")

        comment_node = response["data"]["addComment"]["commentEdge"]["node"]

        return jsonify({
            "message": "GitHub comment created successfully",
            "comment_details": comment_node,
        }), 201
    
    except Exception as e:
        error_msg = f"Error creating GitHub comment: {str(e)}"
        logger.error(error_msg)
        return jsonify({"error": error_msg}), 500
    

@github_graphql_api.route("/github/repos/<repo_id>", methods=["GET"])
def get_github_repo_by_id(repo_id, github_user_id=None):
    """
    Fetching a specific GitHub repository by its ID.
    \nThis function supports both:
      - External API calls (using Flask `request`)
        - Internal calls (passing `repo_id` directly)

    :param repo_id: The ID of the repository.
    :param github_user_id: The user ID of the GitHub user (optional, used for internal calls).

    :return: The details of the repository.
    """
    try:
        header_user = request.headers.get("user-id") # Get user ID from the headers
        if header_user:
            github_user_id = header_user # Use the header user ID if provided

        # Validating required fields
        if not github_user_id:
            logger.error("GET - /github/repos/<repo_id>: Missing required field in headers: user-id")
            return jsonify({"error": "Missing required field in headers: user-id"}), 400
        
        query = """
        query ($repoId: ID!) {
            node(id: $repoId) {
                ... on Repository {
                    name
                    owner { login }
                }
            }
        }
        """

        variables = {"repoId": repo_id}

        return make_github_graphql_request(github_user_id, query, variables)
    
    except Exception as e:
        error_msg = f"Error fetching GitHub repository by ID: {str(e)}"
        logger.error(error_msg)
        return jsonify({"error": error_msg}), 500
    

@github_graphql_api.route("/github/issues/update", methods=["GET"])
def update_github_issue():
    try: 
        if not request.is_json:
            raise ValueError({"error": "Request must be a JSON object"})
        
        github_user_id = request.headers.get("user-id")
        if not github_user_id:
            raise ValueError({"error": "Missing required field in headers: user-id"})
        
        data = request.json
        issue_id = data.get("issue_id")
        trello_card_url = data.get("trello_card_url")

        if not issue_id or not trello_card_url:
            raise ValueError({"error": "Missing required field: issue_id or trello_card_url"})

        mutation = """
        mutation ($issueId: ID!, $body: String!) {
            updateIssue(input: {id: $issueId, body: $body}) {
                issue {
                    id
                    url
                }
            }

        """

        # Fetching existing issue details first 
        query = """
        query ($issueId: ID!) {
            node(id: $issueId) {
                ... on Issue {
                    body
                }
            }
        }
        """

        issue_response = make_github_graphql_request(github_user_id, query, {"issueId": issue_id})
        issue_body = issue_response.get_json()["data"]["node"]["body"]

        updated_body = f"{issue_body}\n\nLinked Trello Card: {trello_card_url}"

        return make_github_graphql_request(github_user_id, mutation, {"issueId": issue_id, "body": updated_body})
    
    except Exception as e:
        error_msg = f"Error updating GitHub issue: {str(e)}"
        logger.error(error_msg)
        return jsonify({"error": error_msg}), 500


@github_graphql_api.route("/github/repo", methods=["POST"])
def create_github_repository():
    """
    Create a new GitHub repository (without .gitignore and licenses)

    :return: The details of the created repository.
    """
    try:
        github_user_id = request.headers.get("user-id")
        if not github_user_id:
            logger.error("POST - /github/repo: Missing required field in headers: user-id")
            raise ValueError({"error": "Missing required field in headers: user-id"})
        
        if not request.is_json:
            logger.error("POST - /github/repo: Expected JSON request body")
            raise TypeError({"error": "Request must be in JSON format"})
        
        data = request.json
        repo_name = data.get("name")
        visibility = data.get("visibility")
        repo_description = data.get("description", "")

        if not repo_name and not visibility:
            logger.error("POST - /github/repo: Missing required fields in request body: name or visibility")
            raise ValueError({"error": "Missing required fields in request body: name or visibility"})

        mutation = """
        mutation ($name: String!, $description: String, $visibility: RepositoryVisibility!) {
            createRepository(input: {
                name: $name, 
                visibility: $visibility, 
                description: $description, 
            }) {
                repository {
                    id
                    name
                    url
                }
            }
        }
        """

        variables = {
            "name": repo_name,
            "description": repo_description,
            "visibility": visibility
        }

        response = make_github_graphql_request(github_user_id, mutation, variables)

        logger.info(f"POST - /github/repo: Repository created successfully: {response}")

        repo_id = response["data"]["createRepository"]["repository"]["id"]
        repo_name = response["data"]["createRepository"]["repository"]["name"]
        repo_url = response["data"]["createRepository"]["repository"]["url"]

        db_message = save_github_repo_info(github_user_id, repo_id, repo_name, repo_url)
        logger.info(f"POST - /github/repo: GitHub repository info saved to database: {db_message}")

        return jsonify({
            "message": "GitHub repository created successfully",
            "db_message": db_message,
            "repository": {
                "id": repo_id,
                "name": repo_name,
                "url": repo_url
            }
        }), 201
    
    except Exception as e:
        error_msg = f"Error creating GitHub repository: {str(e)}"
        logger.error(error_msg)
        return jsonify({"error": error_msg}), 500


@github_graphql_api.route("/github/pull-requests", methods=["POST"])
def create_pull_request(github_user_id=None, data=None):
    """
    Create a new GitHub pull request in a specific repository.
    \nThis function supports both:
      - External API calls (using Flask `request`)
      - Internal calls (passing `github_user_id` and `data` directly)

    :param github_user_id: The user ID of the GitHub user (optional, used for internal calls).
    :param data: The data for the pull request (optional, used for internal calls).

    :return: The details of the created pull request.
    """
    try:
        # If called via API (externally)
        if request.is_json and not data:
            data = request.json # Get JSON data from the request
            github_user_id = request.headers.get("user-id") # Get user ID from the headers
        
        # Validating required fields
        if not github_user_id:
            logger.error("POST - /github/pull-requests: Missing required field in headers: user-id")
            return jsonify({"error": "Missing required field in headers: user-id"}), 400
        
        if not data or not isinstance(data, dict):
            logger.error("POST - /github/pull-requests: Missing request data")
            raise ValueError({"error": "Missing request data"})
        
        logger.info(f"POST - /github/pull-requests: Received request to create PR with data: {data}")
        
        repo_id = data.get("repository_id")
        repo_owner = data.get("repo_owner")
        repo_name = data.get("repo_name")
        head_branch = data.get("head_branch")
        base_branch = data.get("base_branch", "main")  # Default to 'main' if not provided
        pr_title = data.get("title")
        pr_body = data.get("body", "")

        if not all([repo_id, repo_name, repo_owner, head_branch, pr_title]):
            logger.error("POST - /github/pull-requests: Missing required fields in request body: repo_owner, repo_name, head_branch, title")
            return jsonify({"error": "Missing required fields in request body: repo_owner, repo_name, head_branch, title"}), 400

        mutation = """
        mutation ($input: CreatePullRequestInput!) {
            createPullRequest(input: $input) {
                pullRequest {
                    id
                    url
                    title
                    number
                    state
                    headRefName
                    baseRefName
                }
            }
        }
        """

        variables = {
            "input": {
                "repositoryId": repo_id,
                "title": pr_title,
                "body": pr_body,
                "headRefName": head_branch,
                "baseRefName": base_branch
            }
        }

        gql_payload, status = make_github_graphql_request(github_user_id, mutation, variables)
        logger.info(f"POST - /github/pull-requests: Response from GitHub API: {gql_payload}")

        if "error" in gql_payload:
            logger.error(f"POST - /github/pull-requests: Error in response from GitHub API: {gql_payload['error']}")
            return jsonify(gql_payload), status

        pr_data = gql_payload["data"]["createPullRequest"]["pullRequest"]
        pr_id = pr_data["id"]
        pr_url = pr_data["url"]
        pr_number = pr_data["number"]
        pr_state = pr_data["state"]
        pr_name = pr_data["title"]

        skip_cache[f"skip:github:create:pr:{pr_id}"] = True  # Skip cache for this PR creation

        message = f"GitHub pull request created successfully with ID: '{pr_id}'."

        return jsonify({
            "pull_request_id": pr_id,
            "pull_request_url": pr_url,
            "pull_request_number": pr_number,
            "pull_request_state": pr_state,
            "pull_request_title": pr_name,
            "message": message
        }), 201
    
    except Exception as e:
        error_msg = f"Error creating GitHub pull request: {str(e)}"
        logger.error(error_msg)
        return jsonify({"error": error_msg}), 500
    
