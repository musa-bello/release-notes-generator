from typing import List, Dict, Tuple
from .bitbucket_client import BitbucketClient
from jinja2 import Template
import os
import click

def get_prs_since_last_commit(client: BitbucketClient, last_commit: str, branch: str = 'master') -> Tuple[List[Dict], str]:
    """Fetch merged PRs since the last commit and return the latest commit hash."""
    commits = client.get_commits_since(branch, last_commit)
    prs = []
    latest_commit = last_commit

    for commit in commits:
        latest_commit = commit['hash']
        if client.is_merge_commit(commit):
            pr_id = client.extract_pr_id_from_merge_commit(commit)
            if pr_id:
                try:
                    pr = client.get_pr(pr_id)
                    title = pr['title'].lower()
                    if title.startswith('release') or title.startswith('realease'):
                        continue
                    pr_data = {
                        'description': pr['title'],
                        'id': pr['id'],
                        'author': pr['author']['display_name']
                    }
                    prs.append(pr_data)
                except Exception as e:
                    print(f"Error fetching PR {pr_id}: {e}")
                    continue

    return prs, latest_commit

def extract_prs_from_commits(client: BitbucketClient, commits: List[Dict]) -> List[Dict]:
    """Extract PRs from a list of commits by finding merge commits and getting PR details.
    
    Args:
        client: BitbucketClient instance
        commits: List of commit dicts
    
    Returns:
        List of PR dicts with description, id, author, and updated_on
    """
    pr_ids = set()
    prs = []
    
    # Extract PR IDs from merge commits
    for commit in commits:
        if client.is_merge_commit(commit):
            pr_id = client.extract_pr_id_from_merge_commit(commit)
            if pr_id:
                pr_ids.add(pr_id)
    
    # Get PR details for each PR ID
    for pr_id in pr_ids:
        try:
            pr = client.get_pr(pr_id)
            # Skip release PRs
            title = pr['title'].lower()
            if 'release' in title or 'realease' in title:  # include typo
                continue
            
            pr_data = {
                'description': pr['title'],
                'id': pr['id'],
                'author': pr['author']['display_name'],
                'updated_on': pr['updated_on']
            }
            prs.append(pr_data)
        except Exception:
            # Skip PRs that can't be fetched
            continue
    
    # Sort by updated_on descending
    prs.sort(key=lambda pr: pr['updated_on'], reverse=True)
    return prs

def get_all_merged_prs(client: BitbucketClient, current_release_pr=None, previous_release_pr=None) -> List[Dict]:
    """Fetch all merged PRs that make up the release by extracting them from commits on master.
    
    Get commits on master between the previous release and current release.
    
    Args:
        client: BitbucketClient instance
        current_release_pr: The current release PR object
        previous_release_pr: The previous release PR object (optional)
    
    Returns:
        List of PR dicts with description, id, author, and updated_on
    """
    if not current_release_pr:
        return []
    
    # Get the merge commit hash for the release PRs
    release_merge_commit = client.get_pr_merge_commit(current_release_pr)
    previous_release_merge_commit = None
    if previous_release_pr:
        previous_release_merge_commit = client.get_pr_merge_commit(previous_release_pr)
    
    # Get recent commits on master (up to 100 commits should be enough)
    commits = []
    
    try:
        # Get recent commits on master
        all_commits = client.get_commits_on_branch('master', pagelen=100)
        
        # Normalize commit hashes for comparison (handle both short and full hashes)
        release_hash_normalized = None
        if release_merge_commit:
            release_hash_normalized = release_merge_commit.lower()
        
        previous_release_hash_normalized = None
        if previous_release_merge_commit:
            previous_release_hash_normalized = previous_release_merge_commit.lower()
        
        # Commits are in reverse chronological order (newest first)
        # We want commits between previous release and current release
        # So we skip the current release commit and include commits until we hit the previous release
        skip_until_release = release_hash_normalized is not None
        
        # Also check for previous release PR number in commit messages as a fallback
        previous_release_pr_id = None
        if previous_release_pr:
            previous_release_pr_id = previous_release_pr.get('id')
        
        for commit in all_commits:
            commit_hash = commit.get('hash', '').lower()
            commit_message = commit.get('message', '').lower()
            
            # Check if this is the current release commit
            if skip_until_release and release_hash_normalized:
                if commit_hash == release_hash_normalized or commit_hash.startswith(release_hash_normalized):
                    skip_until_release = False  # Now start including commits
                    # Don't include the release merge commit itself
                    continue
            
            # Check if this is the previous release commit - stop here
            # Check by hash first
            if previous_release_hash_normalized:
                if commit_hash == previous_release_hash_normalized or commit_hash.startswith(previous_release_hash_normalized):
                    # Stop including commits - we've reached the previous release
                    break
            
            # Also check by PR number in commit message (fallback)
            if previous_release_pr_id and not skip_until_release:
                # Check if this commit message mentions the previous release PR
                if f'pull request #{previous_release_pr_id}' in commit_message or f'(pull request #{previous_release_pr_id})' in commit_message:
                    # Stop including commits - we've reached the previous release
                    break
            
            # Add commits between current and previous release
            if not skip_until_release:
                commits.append(commit)
    except Exception:
        return []
    
    # Log the key information
    click.echo(f"Found {len(commits)} commits on master between releases")
    if release_merge_commit:
        click.echo(f"Current release merge commit: {release_merge_commit}")
    if previous_release_merge_commit:
        click.echo(f"Previous release merge commit: {previous_release_merge_commit}")
    
    # Extract PRs from commits
    prs = extract_prs_from_commits(client, commits)
    return prs

def generate_release_notes(template_path: str, context: Dict) -> str:
    """Render the release notes template with the given context."""
    with open(template_path, 'r') as f:
        template_content = f.read()
    template = Template(template_content)
    return template.render(**context)

def load_last_commit(last_commit_file: str) -> str:
    """Load the last processed commit hash from file."""
    if os.path.exists(last_commit_file):
        with open(last_commit_file, 'r') as f:
            return f.read().strip()
    return ""

def save_last_commit(last_commit_file: str, commit_hash: str):
    """Save the last processed commit hash to file."""
    with open(last_commit_file, 'w') as f:
        f.write(commit_hash)