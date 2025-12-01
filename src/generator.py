from typing import List, Dict, Tuple
from .bitbucket_client import BitbucketClient
from jinja2 import Template
import os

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

def get_all_merged_prs(client: BitbucketClient, cutoff_date=None) -> List[Dict]:
    """Fetch all merged PRs, optionally filtered after cutoff_date."""
    prs_raw = client.get_merged_prs()
    # Sort by updated_on descending to identify the latest
    prs_raw.sort(key=lambda pr: pr['updated_on'], reverse=True)
    prs = []
    for pr in prs_raw:
        if cutoff_date and pr['updated_on'] < cutoff_date:
            continue
        title = pr['title'].lower()
        if title.startswith('release') or title.startswith('realease'):  # include typo
            continue
        # Include only the second latest PR, assuming the latest is the release PR
        if pr == prs_raw[1]:
            pr_data = {
                'description': pr['title'],
                'id': pr['id'],
                'author': pr['author']['display_name'],
                'updated_on': pr['updated_on']
            }
            prs.append(pr_data)
            break  # Only one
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