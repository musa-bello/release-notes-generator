# Release Notes Generator

A tool to generate release notes from all merged pull requests in a private Bitbucket repository.

## Features

- Fetches all merged PRs (excluding release-related PRs)
- Generates markdown release notes using a customizable template
- Posts release notes to Discord webhook (if configured)
- Automatically determines the release author from git config

## Setup

1. Clone or download this repository.
2. Create a virtual environment and install dependencies:
   ```
   python3 -m venv venv
   source venv/bin/activate
   pip install -r requirements.txt
   ```
3. Copy `.env` and fill in your Bitbucket credentials:
   ```
   BITBUCKET_USERNAME=your_username
   API_TOKENS=your_api_token
   BITBUCKET_WORKSPACE=your_workspace_slug
   BITBUCKET_REPO=your_repo_slug
   DISCORD_WEBHOOK_URL=https://discord.com/api/webhooks/your_webhook_id/your_webhook_token
   TEMPLATE_FILE=templates/release_notes.md
   ```

## Usage

### Generate Release Notes

```
python run.py --release-version "v1.0.0" --emoji "🚀" --output release_notes.md
```

Options:

- `--emoji`: Emoji for the release (default: 🚀)
- `--release-version`: Release version (optional)
- `--released-by`: Who is releasing (optional, defaults to git config user.name)
- `--output`: Output file (default: release_notes.md)
- `--discord-webhook`: Discord webhook URL to post the notes (optional, uses DISCORD_WEBHOOK_URL from env if set)

## Template

The template is in `templates/release_notes.md`. It uses Jinja2 syntax.

Available variables:

- `emoji`
- `repo_name`
- `release_version` (may be empty)
- `release_date`
- `prs` (list of dicts with `description`, `id`, `author`)
- `released_by`

## Automation

You can run this tool anytime to generate release notes from all merged PRs. For CI/CD integration, add it to your deployment pipeline.

## Requirements

- Python 3.7+
- Bitbucket App Password with repository read access
