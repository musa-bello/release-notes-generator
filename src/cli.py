import click
import os
import subprocess
from dotenv import load_dotenv
from .bitbucket_client import BitbucketClient
from .generator import get_all_merged_prs, generate_release_notes
from .discord_poster import post_to_discord
from datetime import datetime

@click.command()
@click.option('--emoji', default='🚀', help='Emoji for the release')
@click.option('--release-version', help='Release version (optional)')
@click.option('--released-by', help='Who is releasing (optional, defaults to git config user.name)')
@click.option('--output', '-o', default='release_notes.md', help='Output file')
@click.option('--discord-webhook', help='Discord webhook URL to post the notes')
def main(emoji, release_version, released_by, output, discord_webhook):
    """Generate release notes from all merged pull requests."""
    load_dotenv()

    username = os.getenv('BITBUCKET_USERNAME')
    token = os.getenv('API_TOKENS')
    workspace = os.getenv('BITBUCKET_WORKSPACE')
    repo = os.getenv('BITBUCKET_REPO')
    template_file = os.getenv('TEMPLATE_FILE', 'templates/release_notes.md')

    if not all([username, token, workspace, repo]):
        click.echo("Missing environment variables. Please set BITBUCKET_USERNAME, API_TOKENS, BITBUCKET_WORKSPACE, BITBUCKET_REPO in .env")
        return

    if not released_by:
        try:
            released_by = subprocess.check_output(['git', 'config', 'user.name']).decode().strip()
        except subprocess.CalledProcessError:
            click.echo("Error getting git user name. Please provide --released-by")
            return

    discord_webhook = discord_webhook or os.getenv('DISCORD_WEBHOOK_URL')

    client = BitbucketClient(username, token, workspace, repo)

    release_date, cutoff_date = client.get_release_info()
    if not release_date:
        click.echo("No release PR found.")
        return

    try:
        prs = get_all_merged_prs(client, cutoff_date)
    except Exception as e:
        click.echo(f"Error fetching PRs: {e}")
        return

    # Use the date of the PR
    if prs:
        release_date = prs[0]['updated_on'][:10]
    else:
        release_date = datetime.now().strftime('%Y-%m-%d')

    context = {
        'emoji': emoji,
        'repo_name': repo,
        'release_version': release_version or '',
        'release_date': release_date,
        'prs': prs,
        'released_by': released_by
    }

    try:
        notes = generate_release_notes(template_file, context)
    except Exception as e:
        click.echo(f"Error generating notes: {e}")
        return

    with open(output, 'w') as f:
        f.write(notes)

    click.echo(f"Release notes generated in {output}")

    if discord_webhook:
        try:
            post_to_discord(discord_webhook, notes)
            click.echo("Posted to Discord")
        except Exception as e:
            click.echo(f"Error posting to Discord: {e}")

if __name__ == '__main__':
    main()