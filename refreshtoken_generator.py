import dropbox
import os
from dropbox.oauth import DropboxOAuth2FlowNoRedirect
from dotenv import load_dotenv

load_dotenv()

# This script generates a Dropbox refresh token for long-term API access.
# Add your Dropbox app key and secret to the .env file, then run this script once to get the refresh token.
APP_KEY = os.getenv("DROPBOX_APP_KEY")
APP_SECRET = os.getenv("DROPBOX_APP_SECRET")

auth_flow = DropboxOAuth2FlowNoRedirect(APP_KEY, APP_SECRET, token_access_type='offline')

authorize_url = auth_flow.start()
print("Go to this URL and authorize:", authorize_url)

auth_code = input("Enter the authorization code: ").strip()

oauth_result = auth_flow.finish(auth_code)

# print("ACCESS TOKEN:", oauth_result.access_token)
print("REFRESH TOKEN:", oauth_result.refresh_token)