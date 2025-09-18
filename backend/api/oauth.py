from flask import Blueprint, request, jsonify, redirect, session, url_for
from requests_oauthlib import OAuth1Session
import requests
import os
from dotenv import load_dotenv
from api.logger_config import get_logger
from database.database import add_linked_user, save_token, save_user_info

"""
Flask Helper Functions

request.json: Returns a dictionary containing JSON data from the request body
request.args: Returns a dictionary containing query parameters from the URL

response.json(): Returns a dictionary containing JSON data from the response body
response.status_code: Returns the status code of the response
"""

oauth_app = Blueprint("oauth",__name__)

# Loading environment variables from .env file
load_dotenv()

# Backend URL
BACKEND_URL = os.getenv("BACKEND_URL")

# Frontend URL
FRONTEND_URL = os.getenv("FRONTEND_URL")

# GitHub OAuth credentials from environment variables
GITHUB_CLIENT_ID=os.getenv("GITHUB_CLIENT_ID")
GITHUB_CLIENT_SECRET=os.getenv("GITHUB_CLIENT_SECRET")

# GitHub OAuth URLs
GITHUB_AUTH_URL="https://github.com/login/oauth/authorize"
GITHUB_TOKEN_URL = "https://github.com/login/oauth/access_token"

# GitHub API Base URL
GITHUB_API_BASE_URL="https://api.github.com"


# Loading Trello API credentials from environment variables
TRELLO_API_KEY=os.getenv("TRELLO_CLIENT_ID")
TRELLO_API_SECRET=os.getenv("TRELLO_CLIENT_SECRET")

# Trello OAuth URLs
TRELLO_REQUEST_TOKEN_URL = "https://trello.com/1/OAuthGetRequestToken"
TRELLO_AUTH_URL = "https://trello.com/1/OAuthAuthorizeToken"
TRELLO_ACCESS_TOKEN_URL = "https://trello.com/1/OAuthGetAccessToken"

# Callback URI
TRELLO_CALLBACK_URI = "https://fyp-h2cs.onrender.com/trello/callback"

# Trello API Base URL
TRELLO_API_BASE_URL="https://api.trello.com/1"


logger = get_logger("oauth", "oauth.log")


# GitHub Login
@oauth_app.route("/github/login")
def github_login():
    return redirect(f"{GITHUB_AUTH_URL}?client_id={GITHUB_CLIENT_ID}&scope=repo%20user:email")


# GitHub Callback
@oauth_app.route("/github/callback")
def github_callback():
    try:
        code = request.args.get("code")
        if not code:
            raise ValueError("Missing 'code' parameter in callback request")
        
        token_response = requests.post(GITHUB_TOKEN_URL, headers={"Accept": "application/json"}, data={
            "client_id": GITHUB_CLIENT_ID,
            "client_secret": GITHUB_CLIENT_SECRET,
            "code": code,
            "redirect_uri": f"{BACKEND_URL}/github/callback"
        })

        code = request.args.get("code")
        if not code:
            raise ValueError("Missing 'code' parameter in callback request")

        if token_response.status_code != 200:
            raise ValueError(f"Failed to fetch access token: {token_response.text}")

        access_token = token_response.json().get("access_token")
        if not access_token:
            raise ValueError("No access token found in response")

        headers = {"Authorization": f"Bearer {access_token}"}
        user_info_response = requests.get(f"{GITHUB_API_BASE_URL}/user", headers=headers)

        if user_info_response.status_code != 200:
            raise ValueError(f"Failed to fetch user info: {user_info_response.text}")
        
        user_info = user_info_response.json()
        logger.info(f"GitHub user info: {user_info}")
        github_user_id = user_info.get("id")
        github_username = user_info.get("login")
        github_full_name = user_info.get("name")
        github_email = user_info.get("email")

        if not github_user_id:
            raise ValueError("GitHub user ID missing in response")
        
        # If email is not available, fetch it
        if not github_email:
            emails_response = requests.get(f"{GITHUB_API_BASE_URL}/user/emails", headers=headers)
            if emails_response.status_code == 200:
                emails = emails_response.json()
                primary_email = next((e["email"] for e in emails if e["primary"] and e["verified"]), None)
                github_email = primary_email or emails[0]["email"]  # fallback to first email
            else:
                raise ValueError(f"Failed to fetch user email: {emails_response.text}")

        # If name is not available, fetch it
        if not github_full_name:
            github_full_name = github_username

        # Saving user info and token
        save_user_info("github", github_user_id, github_full_name, github_username, github_email)

        github_user_id = save_token("github", github_user_id, access_token)
        
        return redirect(f"{FRONTEND_URL}/login?provider=github&status=success&user_id={github_user_id}")
    
    except Exception as e:
        return redirect(f"{FRONTEND_URL}/login?provider=github&status=failed&error={str(e)}")


# GitHub Logout TODO error handling and redirect to frontend
@oauth_app.route("/github/logout")
def github_logout():
    """
    Revokes GitHub OAuth token and clears session data.
    :return: Redirects to the home page.
    """
    access_token = session.get("github_access_token")

    if access_token:
        revoke_url = f"{GITHUB_API_BASE_URL}/applications/{GITHUB_CLIENT_ID}/token"
        headers = {
            "Accept": "application/vnd.github.v3+json",
            "Authorization": f"Basic {GITHUB_CLIENT_ID}:{GITHUB_CLIENT_SECRET}"
        }
        payload = {"access_token": access_token}

        try:
            response = requests.delete(revoke_url, headers=headers, json=payload)
            if response.status_code == 204:
                return jsonify({"message": "GitHub OAuth token revoked successfully!"})
            else:
                return jsonify({"error": "Failed to revoke GitHub OAuth token", "response": response.text}), 400
        except Exception as e:
            return jsonify({"error": "Error revoking GitHub OAuth token", "details": str(e)}), 400

    # Removing GitHub session data
    session.pop("github_user_id", None)
    session.pop("user-id", None)
    session.pop("github_access_token", None)

    return redirect(url_for("home"))


# Trello Login
@oauth_app.route("/trello/login")
def trello_login():
    """
    Get Request Token and Redirect User to Trello for Authorization.
    return: Redirect to Trello Authorization (Callback) URL.
    """
    try:
        oauth = OAuth1Session(
        TRELLO_API_KEY, 
        client_secret=TRELLO_API_SECRET, 
        callback_uri=TRELLO_CALLBACK_URI
        )
    
        # Request a temporary OAuth token from Trello
        request_token_response = oauth.fetch_request_token(TRELLO_REQUEST_TOKEN_URL)
        oauth_token = request_token_response.get("oauth_token")
        oauth_token_secret = request_token_response.get("oauth_token_secret")

        # Store token secret in session for later use
        session["trello_oauth_token_secret"] = oauth_token_secret

        # Redirect user to Trello's authorisation page with expiration set to never
        authorisation_url = f"{TRELLO_AUTH_URL}?oauth_token={oauth_token}&scope=read,write,account&expiration=never"

        return redirect(authorisation_url)
    
    except Exception as e:
        return jsonify({"error": "Failed to get request token", "details": str(e)}), 400
    

# Trello Callback
@oauth_app.route("/trello/callback")
def trello_callback():
    """
    Handles Trello OAuth callback and stores the access token.

    return: Redirect to the frontend with the status of the operation.
    """
    try:
        oauth_token = request.args.get("oauth_token")
        oauth_verifier = request.args.get("oauth_verifier")

        if not oauth_token or not oauth_verifier:
            raise ValueError("Missing OAuth token or verifier")

        # Retrieve stored request token secret
        oauth_token_secret = session.get("trello_oauth_token_secret")
        if not oauth_token_secret:
            raise ValueError("Missing OAuth token secret in session")

        # Create an OAuth1Session to exchange request token for an access token
        oauth = OAuth1Session(
            TRELLO_API_KEY,
            client_secret=TRELLO_API_SECRET,
            resource_owner_key=oauth_token,
            resource_owner_secret=oauth_token_secret,
            verifier=oauth_verifier,
        )

        # Request access token and access token secret
        access_token_response = oauth.fetch_access_token(TRELLO_ACCESS_TOKEN_URL)
        access_token = access_token_response.get("oauth_token")
        access_token_secret = access_token_response.get("oauth_token_secret")

        if not access_token or not access_token_secret:
            raise ValueError("Access token or secret missing in response from request token to access token exchange")
        
        # Fetching Trello user information
        oauth = OAuth1Session(
            TRELLO_API_KEY, 
            client_secret=TRELLO_API_SECRET, 
            resource_owner_key=access_token, 
            resource_owner_secret=access_token_response.get("oauth_token_secret"),
        )
        response = oauth.get(f"{TRELLO_API_BASE_URL}/members/me?fields=email,fullName,username")

        if response.status_code != 200:
            raise ValueError(f"Failed to fetch Trello user info: {response.text}")

        user_info = response.json()
        trello_user_id = user_info.get("id")
        trello_full_name=user_info.get("fullName")
        trello_username=user_info.get("username")
        trello_email=user_info.get("email") or "Unavailable"

        if not trello_user_id:
            raise ValueError("No Trello user ID found in response from request token to access token exchange")

        # Saving user info and token
        save_user_info("trello", trello_user_id, trello_full_name, trello_username, trello_email)

        trello_user_id = save_token("trello", trello_user_id, access_token, access_token_secret)
        
        return redirect(f"{FRONTEND_URL}/login?provider=trello&status=success&user_id={trello_user_id}")

    except Exception as e:
        return redirect(f"{FRONTEND_URL}/login?provider=trello&status=failed&error={str(e)}")    
    

# Trello Logout TODO error handling and redirect to frontend
@oauth_app.route("/trello/logout")
def trello_logout():
    """
    Revokes Trello OAuth token and clears session data.
    :return: Redirects to the home page.
    """
    access_token = session.get("trello_access_token")

    if access_token:
        revoke_url = f"{TRELLO_API_BASE_URL}/tokens/{access_token}?key={TRELLO_API_KEY}"
        try:
            response = requests.delete(revoke_url)
            if response.status_code == 200:
                return jsonify({"message": "Trello OAuth token revoked successfully!"})
            else:
                return jsonify({"error": "Failed to revoke Trello OAuth token", "response": response.text}), 400
        except Exception as e:
            return jsonify({"error": "Error revoking Trello OAuth token", "details": str(e)}), 400

    # Removing Trello session data
    session.pop("trello_user_id", None)
    session.pop("user-id", None)
    session.pop("trello_access_token", None)

    return redirect(url_for("home"))
