import os
import time
import hmac
import hashlib
import secrets
import json
from urllib.parse import urlsplit, urlencode
from urllib.request import Request, urlopen
from urllib.error import HTTPError


def get_games():
    base = os.environ["GAME_INTEGRATION_BASE_URL"].rstrip("/")
    token = os.environ["GAME_INTEGRATION_TOKEN"]
    secret = os.environ["GAME_INTEGRATION_SECRET"]

    url = base + "/games?" + urlencode({"per_page": 200})
    parts = urlsplit(url)
    uri = parts.path + "?" + parts.query

    timestamp = str(int(time.time()))
    nonce = secrets.token_hex(16)

    message = "\n".join([
        timestamp, nonce, "GET", uri, ""
    ])

    signature = hmac.new(
        secret.encode(),
        message.encode(),
        hashlib.sha256
    ).hexdigest()

    request = Request(url, headers={
        "Content-Type": "application/json",
        "X-API-Token": token,
        "X-Timestamp": timestamp,
        "X-Nonce": nonce,
        "X-Signature": signature
    }, method="GET")

    with urlopen(request, timeout=15) as response:
        return json.loads(response.read())


def test_connection():
    try:
        result = get_games()
        print("GAME API CODE:", result.get("code"))
        if result.get("code") == 200:
            print("GAME API CONNECTED")
            games = result.get("data", {}).get("games", [])
            print("GAME COUNT:", len(games))
        else:
            print("GAME API REJECTED")
    except HTTPError as error:
        print("GAME API HTTP ERROR:", error.code)
    except Exception as error:
        print("GAME API ERROR:", type(error).__name__)
