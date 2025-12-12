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
@click.option('--released-by', help='Who is releasing (optional, defaults to release PR author)')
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

    discord_webhook = discord_webhook or os.getenv('DISCORD_WEBHOOK_URL')

    client = BitbucketClient(username, token, workspace, repo)

    current_release_pr, previous_release_pr = client.get_release_info()
    if not current_release_pr:
        click.echo("ERROR: No release PR found in the most recent merged PRs.", err=True)
        click.echo("Possible causes:", err=True)
        click.echo("  1. No PR with 'release' in the title merged to master branch", err=True)
        click.echo("  2. Release PR title doesn't contain 'release' (case-insensitive)", err=True)
        click.echo("  3. Release PR was merged to a different branch (not master)", err=True)
        click.echo("  4. The most recent merged PR is not a release PR", err=True)
        return

    # Extract author from release PR
    if not released_by:
        try:
            released_by = current_release_pr['author']['display_name']
        except (KeyError, TypeError):
            # Fall back to git config if author not available
            try:
                released_by = subprocess.check_output(['git', 'config', 'user.name']).decode().strip()
            except subprocess.CalledProcessError:
                click.echo("Error getting release author. Please provide --released-by")
                return

    # Get release date from the release PR
    release_date = current_release_pr['updated_on'][:10]  # YYYY-MM-DD
    click.echo(f"Found release PR: #{current_release_pr['id']} - {current_release_pr['title']}")
    click.echo(f"Release date: {release_date}")
    if previous_release_pr:
        click.echo(f"Previous release PR: #{previous_release_pr['id']} - {previous_release_pr['title']}")

    try:
        prs = get_all_merged_prs(client, current_release_pr, previous_release_pr)
    except Exception as e:
        click.echo(f"Error fetching PRs: {e}", err=True)
        return
    
    if not prs:
        click.echo("WARNING: No PRs found to include in release notes.", err=True)
        click.echo("This could mean:", err=True)
        click.echo("  1. The release PR doesn't contain any merge commits with PR IDs", err=True)
        click.echo("  2. All commits in the release PR are release PRs (excluded by default)", err=True)
        click.echo("  3. Unable to extract PR IDs from merge commit messages", err=True)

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