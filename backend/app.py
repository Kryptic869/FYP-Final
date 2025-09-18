import os
from dotenv import load_dotenv
from flask import Flask, redirect, session, url_for
from flask_cors import CORS
from api.oauth import oauth_app
from api.trello_api import trello_api
from api.github_graghql_api import github_graphql_api
from api.github_rest_api import github_rest_api
from api.github_webhook_handler import github_webhook
from api.trello_webhook_handler import trello_webhook
from api.linkloop_api import linkloop_api

load_dotenv()

app = Flask(__name__)
CORS(app, origins=["http://localhost:5173", "https://fyp-frontend-mrr2.onrender.com"])
app.secret_key = os.getenv("FLASK_SECRET_KEY")  # Required for session management

# Registering OAuth, Trello API routes, GitHub API routes, Webhook routes, and database API routes
app.register_blueprint(oauth_app)

app.register_blueprint(trello_api)
app.register_blueprint(trello_webhook)

app.register_blueprint(github_graphql_api)
app.register_blueprint(github_rest_api)
app.register_blueprint(github_webhook)

app.register_blueprint(linkloop_api)

@app.route('/')
def home():
    if "redirected" in session:
        session.pop("redirected")
        return "You were redirected here. Welcome to the OAuth App!"
    
    session_data_github = session.get("github_user_id")
    if session_data_github:
        github_login_status = "Logout from GitHub"
        github_login_url = url_for("oauth.github_logout")
    else:
        github_login_status = "Login to GitHub"
        github_login_url = url_for("oauth.github_login")

    session_data_trello = session.get("trello_user_id")
    if session_data_trello:
        trello_login_status = "Logout from Trello"
        trello_login_url = url_for("oauth.trello_logout")
    else:
        trello_login_status = "Login to Trello"
        trello_login_url = url_for("oauth.trello_login")

    return f"""
        Welcome to the OAuth App!<br>
        <a href="{github_login_url}">{github_login_status}</a> <br>
        <a href="{trello_login_url}">{trello_login_status}</a>
    """

@app.route('/dashboard')
def dashboard():
    user_id = session.get("trello_user_id")
    if not user_id:
        session["redirected"] = True
        return redirect(url_for("home"))
    
    return f"Welcome, Trello User {user_id}! You are now authenticated."

# # For Production via Render
# if __name__ == "__main__":
#     app.run(debug=False, host="0.0.0.0", port=5000)

# For local testing
if __name__ == "__main__":
    app.run(debug=True, host="0.0.0.0", port=5000)
    