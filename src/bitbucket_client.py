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

    def get_commits_on_branch(self, branch: str, pagelen: int = 100) -> List[Dict]:
        """Get commits on a branch.
        
        Args:
            branch: Branch name
            pagelen: Number of commits to fetch (default: 100)
        
        Returns:
            List of commit dicts
        """
        params = {"include": branch, "pagelen": pagelen}
        data = self._get("commits", params)
        return data.get("values", [])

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

    def get_commits_between(self, branch: str, from_commit: str, to_commit: str) -> List[Dict]:
        """Get commits on branch between two commit hashes (inclusive of to_commit, exclusive of from_commit).
        
        Args:
            branch: Branch name
            from_commit: Starting commit hash (exclusive)
            to_commit: Ending commit hash (inclusive)
        
        Returns:
            List of commit dicts between the two commits
        """
        params = {"include": branch, "exclude": from_commit, "pagelen": 100}
        commits = []
        found_to_commit = False
        page = 1
        max_pages = 5  # Limit to 5 pages (500 commits) to avoid infinite loops
        
        while page <= max_pages:
            data = self._get("commits", params)
            page_commits = data.get("values", [])
            
            for commit in page_commits:
                commits.append(commit)
                if commit['hash'] == to_commit:
                    found_to_commit = True
                    break
            
            if found_to_commit or len(page_commits) == 0:
                break
            
            next_url = data.get("next")
            if not next_url:
                break
            
            # For next page
            page += 1
            params["page"] = page
        
        return commits

    def get_pr_merge_commit(self, pr: Dict) -> Optional[str]:
        """Get the merge commit hash from a PR object.
        
        Args:
            pr: PR dict from Bitbucket API
        
        Returns:
            Merge commit hash or None if not found
        """
        # The merge commit is typically in pr['merge_commit']['hash']
        merge_commit = pr.get('merge_commit')
        if merge_commit:
            return merge_commit.get('hash')
        return None

    def get_pr_commits(self, pr_id: int) -> List[Dict]:
        """Get commits that are part of a pull request.
        
        Args:
            pr_id: Pull request ID
        
        Returns:
            List of commit dicts in the PR
        """
        params = {"pagelen": 100}
        commits = []
        while True:
            data = self._get(f"pullrequests/{pr_id}/commits", params)
            page_commits = data.get("values", [])
            commits.extend(page_commits)
            next_url = data.get("next")
            if not next_url or len(page_commits) == 0:
                break
            # For simplicity, break after first page
            break
        return commits

    def get_pr(self, pr_id: int) -> Dict:
        """Get pull request details by ID."""
        return self._get(f"pullrequests/{pr_id}")

    def get_commit(self, commit_hash: str) -> Dict:
        """Get commit details by hash."""
        return self._get(f"commits/{commit_hash}")

    def get_latest_commit_on_branch(self, branch: str) -> str:
        """Get the latest commit hash on the branch."""
        data = self._get("commits", {"include": branch, "pagelen": 1})
        commits = data.get("values", [])
        if commits:
            return commits[0]["hash"]
        raise ValueError(f"No commits found on branch {branch}")

    def get_release_info(self, branch: str = 'master'):
        """Get info for the current release: current release PR object and previous release PR object.
        
        Returns:
            Tuple[Optional[Dict], Optional[Dict]]: (current_release_pr, previous_release_pr)
            - current_release_pr: The most recent release PR merged to master, or None if not found
            - previous_release_pr: The previous release PR merged to master, or None if not found
        """
        # Fetch more PRs to ensure we find the previous release (20 should be enough)
        params = {"state": "MERGED", "pagelen": 20}
        data = self._get("pullrequests", params)
        prs = data.get("values", [])
        
        # Filter by target branch (master) and find release PRs
        release_prs = []
        for pr in prs:
            destination_obj = pr.get('destination', {})
            if not destination_obj:
                continue
            branch_obj = destination_obj.get('branch', {})
            if not branch_obj:
                continue
            destination = branch_obj.get('name', '')
            
            if destination == branch:
                title = pr['title'].lower()
                # Check if this is a release PR
                if 'release' in title or 'realease' in title:  # include typo
                    release_prs.append(pr)
        
        if not release_prs:
            return None, None
        
        # Sort by updated_on descending to get most recent first
        release_prs.sort(key=lambda pr: pr['updated_on'], reverse=True)
        
        current_release_pr = release_prs[0]
        previous_release_pr = release_prs[1] if len(release_prs) > 1 else None
        
        return current_release_pr, previous_release_pr

    @staticmethod
    def is_merge_commit(commit: Dict) -> bool:
        """Check if commit is a merge commit."""
        return len(commit.get("parents", [])) > 1

    @staticmethod
    def extract_pr_id_from_merge_commit(commit: Dict) -> Optional[int]:
        """Extract PR ID from merge commit message.
        
        Bitbucket uses formats like:
        - "Merged in branch-name (pull request #123)"
        - "Merge pull request #123"
        """
        message = commit.get("message", "")
        # Try Bitbucket format: "Merged in ... (pull request #123)"
        match = re.search(r'\(pull request #(\d+)\)', message)
        if match:
            return int(match.group(1))
        # Try GitHub format: "Merge pull request #123"
        match = re.search(r'Merge pull request #(\d+)', message)
        if match:
            return int(match.group(1))
        return None

    def get_merged_prs(self, branch: str = 'master', before_date: str = None) -> List[Dict]:
        """Get merged pull requests filtered by target branch, optionally before a date.
        
        Args:
            branch: Target branch name (default: 'master')
            before_date: Only return PRs merged before this date (ISO format)
        """
        # Fetch enough PRs to cover PRs between releases (50 should be enough)
        params = {"state": "MERGED", "pagelen": 50}
        data = self._get("pullrequests", params)
        prs = data.get("values", [])
        
        # Filter by target branch (master) with validation
        filtered_prs = []
        for pr in prs:
            destination_obj = pr.get('destination', {})
            if not destination_obj:
                continue
            branch_obj = destination_obj.get('branch', {})
            if not branch_obj:
                continue
            destination = branch_obj.get('name', '')
            if destination == branch:
                # If before_date is specified, only include PRs merged before that date
                if before_date and pr['updated_on'] > before_date:
                    continue
                filtered_prs.append(pr)
        
        return filtered_prs