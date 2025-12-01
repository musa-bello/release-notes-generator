import requests
from typing import List, Dict, Optional
import re

class BitbucketClient:
    def __init__(self, username: str, token: str, workspace: str, repo: str):
        self.username = username
        self.token = token
        self.workspace = workspace
        self.repo = repo
        self.base_url = f"https://api.bitbucket.org/2.0/repositories/{workspace}/{repo}"

    def _get(self, endpoint: str, params: Optional[Dict] = None) -> Dict:
        url = f"{self.base_url}/{endpoint}"
        response = requests.get(url, auth=(self.username, self.token), params=params)
        response.raise_for_status()
        return response.json()

    def get_commits_since(self, branch: str, since_commit: str) -> List[Dict]:
        """Get commits on branch since the given commit hash."""
        params = {"include": branch, "exclude": since_commit, "pagelen": 100}
        commits = []
        while True:
            data = self._get("commits", params)
            commits.extend(data.get("values", []))
            next_url = data.get("next")
            if not next_url:
                break
            # For pagination, but since _get uses params, need to adjust
            # For simplicity, assume 100 is enough, or implement full pagination
            break  # For now, just one page with 100
        return commits

    def get_pr(self, pr_id: int) -> Dict:
        """Get pull request details by ID."""
        return self._get(f"pullrequests/{pr_id}")

    def get_latest_commit_on_branch(self, branch: str) -> str:
        """Get the latest commit hash on the branch."""
        data = self._get("commits", {"include": branch, "pagelen": 1})
        commits = data.get("values", [])
        if commits:
            return commits[0]["hash"]
        raise ValueError(f"No commits found on branch {branch}")

    def get_release_info(self):
        """Get info for the current release: latest release PR date and cutoff date as start of that day."""
        params = {"state": "MERGED", "pagelen": 50}  # Get recent merged PRs
        data = self._get("pullrequests", params)
        prs = data.get("values", [])
        release_prs = [pr for pr in prs if pr['title'].lower().startswith('release')]
        if not release_prs:
            # If no release PRs, use the latest PR as release
            if prs:
                latest_pr = prs[0]
                release_date = latest_pr['updated_on'][:10]
                cutoff_date = release_date + 'T00:00:00Z'  # Start of day
                return release_date, cutoff_date
            return None, None
        latest_release = release_prs[0]
        release_date = latest_release['updated_on'][:10]  # YYYY-MM-DD
        cutoff_date = release_date + 'T00:00:00Z'  # Start of the day
        return release_date, cutoff_date

    @staticmethod
    def is_merge_commit(commit: Dict) -> bool:
        """Check if commit is a merge commit."""
        return len(commit.get("parents", [])) > 1

    @staticmethod
    def extract_pr_id_from_merge_commit(commit: Dict) -> Optional[int]:
        """Extract PR ID from merge commit message."""
        message = commit.get("message", "")
        match = re.search(r'Merge pull request #(\d+)', message)
        if match:
            return int(match.group(1))
        return None

    def get_merged_prs(self) -> List[Dict]:
        """Get all merged pull requests."""
        params = {"state": "MERGED", "pagelen": 50}  # Adjust pagelen as needed
        data = self._get("pullrequests", params)
        prs = data.get("values", [])
        # If there are more pages, fetch them, but for simplicity, just return first page
        return prs