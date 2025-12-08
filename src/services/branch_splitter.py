"""Split PR into functional branches"""
import logging
import shutil
from pathlib import Path
from typing import Dict, List, Any

from src.core.dependency_rebaser import DependencyRebaseManager
from src.integrations.github_api import (
    get_pr_changed_files,
    create_pull_request,
    post_comment_on_pr,
)
from src.config import settings

logger = logging.getLogger(__name__)


class BranchSplitter:
    """Split PR into functional branches based on dependencies"""
    
    def __init__(self):
        self.settings = settings
    
    def clone_repo(self, clone_url: str, head_ref: str, dest: Path):
        """Clone repository and checkout PR head"""
        import subprocess
        import shlex
        
        dest.mkdir(parents=True, exist_ok=True)
        
        logger.info(f"Cloning repository to {dest}")
        
        # Clone without checkout
        subprocess.run(
            shlex.split(f"git clone --no-checkout {clone_url} {dest}"),
            check=True,
            capture_output=True
        )
        
        # Fetch and checkout head
        subprocess.run(
            shlex.split(f"git -C {dest} fetch origin {shlex.quote(head_ref)}"),
            check=True,
            capture_output=True
        )
        subprocess.run(
            shlex.split(f"git -C {dest} checkout FETCH_HEAD"),
            check=True,
            capture_output=True
        )
        
        logger.info(f"Repository cloned and checked out {head_ref}")
    
    def split_pr(self, pr_info: Dict[str, Any]) -> Dict[str, Any]:
        """
        Split PR into functional branches:
        1. Clone repo
        2. Get changed files
        3. Group by dependency
        4. Create branches per group
        5. Create PRs for each branch
        6. Post summary comment
        """
        owner = pr_info["owner"]
        repo = pr_info["repo"]
        pr_number = pr_info["pr_number"]
        head_ref = pr_info["head_ref"]
        base_ref = pr_info["base_ref"]
        clone_url = pr_info["clone_url"]
        pr_title = pr_info["pr_title"]
        
        logger.info(f"Starting PR split for #{pr_number}: {pr_title}")
        
        temp_dir = self.settings.temp_dir / f"pr-{pr_number}"
        
        try:
            # Clone repo
            self.clone_repo(clone_url, head_ref, temp_dir)
            
            # Get changed files
            files = get_pr_changed_files(owner, repo, pr_number)
            logger.info(f"Found {len(files)} changed files in PR #{pr_number}")
            
            manager = DependencyRebaseManager(
                repo_root=temp_dir,
                base_ref=base_ref,
                pr_head_ref=head_ref,
                remote="origin",
            )

            # Group by dependency
            groups = manager.group_files(files)
            logger.info(f"Grouped into {len(groups)} functional groups")
            
            created_branches = []
            
            # Process each group
            for i, grp in enumerate(groups, start=1):
                slug = self._infer_group_slug(grp, i)
                branch_name = f"split/{pr_number}/{slug}"
                commit_msg = f"Split from PR #{pr_number}: Group {i} - {len(grp)} files"
                
                logger.info(f"Creating branch {branch_name} with {len(grp)} files")
                
                try:
                    # Create branch with files and rebase support
                    manager.create_branch_for_group(
                        files=grp,
                        branch_name=branch_name,
                        commit_message=commit_msg,
                        rebase_onto=base_ref,
                        push=True,
                    )
                    
                    # Create PR for this branch
                    pr_body = self._generate_pr_body(pr_number, i, grp, pr_title)
                    pr = create_pull_request(
                        owner=owner,
                        repo=repo,
                        title=f"[Split] {pr_title} - Group {i}",
                        head=branch_name,
                        base=base_ref,
                        body=pr_body
                    )
                    
                    created_branches.append({
                        "group": i,
                        "branch": branch_name,
                        "files": grp,
                        "file_count": len(grp),
                        "pr_url": pr.get("html_url"),
                        "pr_number": pr.get("number")
                    })
                    
                    logger.info(f"Created PR: {pr.get('html_url')}")
                    
                except Exception as e:
                    logger.error(f"Error processing group {i} ({branch_name}): {e}")
                    # Continue processing remaining groups instead of failing the whole split
                    continue
            
            # Post summary comment on original PR
            summary_comment = self._generate_summary_comment(
                pr_title,
                created_branches,
                len(groups)
            )
            post_comment_on_pr(owner, repo, pr_number, summary_comment)
            
            logger.info(f"Successfully split PR #{pr_number} into {len(created_branches)} branches")
            
            return {
                "status": "success",
                "pr_number": pr_number,
                "original_files": len(files),
                "groups_created": len(created_branches),
                "branches": created_branches
            }
            
        except Exception as e:
            logger.error(f"Error splitting PR #{pr_number}: {e}")
            # Post error comment
            error_comment = f"❌ Failed to split PR:\n\n```\n{str(e)}\n```"
            try:
                post_comment_on_pr(owner, repo, pr_number, error_comment)
            except Exception as comment_error:
                logger.error(f"Could not post error comment: {comment_error}")
            
            return {
                "status": "error",
                "pr_number": pr_number,
                "error": str(e)
            }
        
        finally:
            # Cleanup
            if temp_dir.exists():
                shutil.rmtree(temp_dir, ignore_errors=True)
                logger.info(f"Cleaned up temporary directory: {temp_dir}")
    
    def _generate_pr_body(self, original_pr: int, group_num: int, files: List[str], original_title: str) -> str:
        """Generate PR description body"""
        body = f"## 📦 Branch Split - Group {group_num}\n\n"
        body += f"**Original PR**: #{original_pr}\n"
        body += f"**Original Title**: {original_title}\n\n"
        body += f"**Files in this group** ({len(files)}):\n"
        for f in files:
            body += f"- `{f}`\n"
        
        body += "\n---\n"
        body += "*This branch was automatically created by PR Splitter*\n"
        body += "*Review this branch independently, then merge or request changes*"
        
        return body
    
    def _infer_group_slug(self, files: List[str], index: int) -> str:
        """Generate a descriptive slug for the group to use in branch names."""
        if not files:
            return f"group-{index}"

        from pathlib import Path

        parents = {Path(f).parts[0] if Path(f).parts else f for f in files}
        if len(files) == 1:
            base = Path(files[0]).stem or Path(files[0]).name
        elif len(parents) == 1:
            base = parents.pop()
        else:
            base = Path(files[0]).parts[0] if Path(files[0]).parts else "group"

        slug = "".join(c if c.isalnum() or c in "-_" else "-" for c in base.lower()).strip("-_")
        if not slug:
            slug = f"group-{index}"
        return f"{slug[:24]}-{index}"

    def _generate_summary_comment(
        self,
        pr_title: str,
        branches: List[Dict],
        total_groups: int
    ) -> str:
        """Generate summary comment for original PR"""
        comment = f"## 🔀 PR Splitter - Smart Branching Complete\n\n"
        comment += f"**{pr_title}**\n\n"
        comment += f"This PR has been automatically split into **{total_groups} functional groups** "
        comment += f"based on dependency analysis.\n\n"
        
        comment += f"### 📊 Summary\n"
        comment += f"- **Total groups created**: {total_groups}\n"
        comment += f"- **PRs created**: {len(branches)}\n"
        comment += f"- **Total files**: {sum(b['file_count'] for b in branches)}\n\n"
        
        comment += f"### 🌿 Created Branches\n\n"
        comment += f"| Group | Branch | Files | PR |\n"
        comment += f"|-------|--------|-------|----|\n"
        for branch in branches:
            comment += f"| {branch['group']} | `{branch['branch']}` | {branch['file_count']} | "
            comment += f"[PR #{branch['pr_number']}]({branch['pr_url']}) |\n"
        
        comment += f"\n### 📋 File Groups\n\n"
        for branch in branches:
            comment += f"**Group {branch['group']}** ({branch['file_count']} files):\n"
            for f in branch['files']:
                comment += f"- `{f}`\n"
            comment += "\n"
        
        comment += "---\n"
        comment += "✅ **Each group is a separate PR that can be reviewed independently.**\n"
        comment += "📌 **Related files are grouped together based on import dependencies.**\n"
        comment += "*Powered by PR Splitter*"
        
        return comment


branch_splitter = BranchSplitter()