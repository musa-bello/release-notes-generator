import requests

def post_to_discord(webhook_url: str, content: str):
    """Post content to Discord webhook."""
    data = {"content": content}
    response = requests.post(webhook_url, json=data)
    response.raise_for_status()