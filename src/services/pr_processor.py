"""Process pull requests"""
import logging
import shutil
import tempfile
from pathlib import Path
from typing import Dict, List, Any

from src.core.dependency_grouper import group_files_by_dependency
from src.core.branch_manager import create_branch_with_files
from src.integrations.github_api import (
    get_pr_changed_files,
    create_pull_request,
    post_comment_on_pr,
)
from src.analysis.solid_checker import check_srp_violations, check_dry_violations
from src.config import settings

logger = logging.getLogger(__name__)


class PRProcessor:
    """Process and review pull requests"""
    
    def __init__(self):
        self.settings = settings
    
    def clone_repo(self, clone_url: str, head_ref: str, dest: Path):
        """Clone repository and checkout PR head"""
        import subprocess
        import shlex
        
        dest.mkdir(parents=True, exist_ok=True)
        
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
        
        logger.info(f"Repository cloned to {dest}")
    
    def analyze_python_files(self, tmp: Path, file_group: List[str]) -> List[Dict]:
        """Run static analysis on Python files"""
        reports = []
        for f in file_group:
            path = tmp / f
            if path.suffix != ".py" or not path.exists():
                continue
            try:
                code = path.read_text(encoding="utf-8")
                srp = check_srp_violations(code)
                dry = check_dry_violations(code)
                if srp or dry:
                    reports.append({
                        "file": f,
                        "srp": srp,
                        "dry": dry
                    })
            except Exception as e:
                logger.error(f"Error analyzing {f}: {e}")
                reports.append({"file": f, "error": str(e)})
        
        return reports
    
    def process_pr(self, pr_info: Dict[str, Any]) -> Dict[str, Any]:
        """
        Process PR:
        1. Clone repo
        2. Get changed files
        3. Group by dependency
        4. Create branches per group
        5. Run analysis
        6. Create PRs
        7. Post summary comment
        """
        owner = pr_info["owner"]
        repo = pr_info["repo"]
        pr_number = pr_info["pr_number"]
        head_ref = pr_info["head_ref"]
        base_ref = pr_info["base_ref"]
        clone_url = pr_info["clone_url"]
        
        logger.info(f"Processing PR #{pr_number} from {owner}/{repo}")
        
        temp_dir = self.settings.temp_dir / f"pr-{pr_number}"
        
        try:
            # Clone repo
            self.clone_repo(clone_url, head_ref, temp_dir)
            
            # Get changed files
            files = get_pr_changed_files(owner, repo, pr_number)
            logger.info(f"Found {len(files)} changed files")
            
            # Group by dependency
            groups = group_files_by_dependency(temp_dir, files)
            logger.info(f"Grouped into {len(groups)} functional groups")
            
            created_branches = []
            analysis_results = []
            
            # Process each group
            for i, grp in enumerate(groups, start=1):
                branch_name = f"review/{pr_number}/part-{i}"
                commit_msg = f"chore(review): branch for functionality group {i} (from PR #{pr_number})"
                
                logger.info(f"Creating branch {branch_name} with {len(grp)} files")
                
                try:
                    # Create branch with files
                    create_branch_with_files(
                        repo_path=temp_dir,
                        base_ref=base_ref,
                        pr_head_ref=head_ref,
                        files=grp,
                        branch_name=branch_name,
                        commit_message=commit_msg,
                        rebase_onto=base_ref,
                        push=True,
                        remote="origin"
                    )
                    
                    # Run analysis
                    analysis = self.analyze_python_files(temp_dir, grp)
                    analysis_results.append({
                        "group": i,
                        "branch": branch_name,
                        "files": grp,
                        "analysis": analysis
                    })
                    
                    # Create PR for this branch
                    pr_body = self._generate_pr_body(i, grp, analysis)
                    pr = create_pull_request(
                        owner=owner,
                        repo=repo,
                        title=f"[Auto Review] Group {i}: {', '.join(grp[:2])}{'...' if len(grp) > 2 else ''}",
                        head=branch_name,
                        base=base_ref,
                        body=pr_body
                    )
                    
                    created_branches.append({
                        "group": i,
                        "branch": branch_name,
                        "pr_url": pr.get("html_url"),
                        "pr_number": pr.get("number")
                    })
                    
                    logger.info(f"Created PR: {pr.get('html_url')}")
                    
                except Exception as e:
                    logger.error(f"Error processing group {i}: {e}")
            
            # Post summary comment on original PR
            summary_comment = self._generate_summary_comment(
                created_branches,
                analysis_results,
                len(groups)
            )
            post_comment_on_pr(owner, repo, pr_number, summary_comment)
            
            return {
                "status": "success",
                "pr_number": pr_number,
                "groups_created": len(created_branches),
                "branches": created_branches,
                "analysis": analysis_results
            }
            
        except Exception as e:
            logger.error(f"Error processing PR #{pr_number}: {e}")
            # Post error comment
            error_comment = f"❌ Error processing PR:\n\n```\n{str(e)}\n```"
            post_comment_on_pr(owner, repo, pr_number, error_comment)
            
            return {
                "status": "error",
                "pr_number": pr_number,
                "error": str(e)
            }
        
        finally:
            # Cleanup
            if temp_dir.exists():
                shutil.rmtree(temp_dir, ignore_errors=True)
    
    def _generate_pr_body(self, group_num: int, files: List[str], analysis: List[Dict]) -> str:
        """Generate PR description body"""
        body = f"## 📦 Automated Review - Group {group_num}\n\n"
        body += f"**Files in this group ({len(files)}):**\n"
        for f in files:
            body += f"- `{f}`\n"
        
        if analysis:
            body += f"\n**🔍 Code Analysis:**\n"
            for report in analysis:
                if "error" in report:
                    body += f"\n⚠️ `{report['file']}`:\n"
                    body += f"   Error: {report['error']}\n"
                else:
                    body += f"\n`{report['file']}`:\n"
                    for srp in report.get("srp", []):
                        body += f"   - **SRP**: {srp}\n"
                    for dry in report.get("dry", []):
                        body += f"   - **DRY**: {dry}\n"
        else:
            body += "\n✨ No code quality issues detected!\n"
        
        body += "\n---\n"
        body += "*This PR was automatically created by Code Reviewer*"
        
        return body
    
    def _generate_summary_comment(
        self,
        branches: List[Dict],
        analysis: List[Dict],
        total_groups: int
    ) -> str:
        """Generate summary comment for original PR"""
        comment = f"## 🔍 Automated PR Review - Smart Branching\n\n"
        comment += f"This PR has been automatically split into **{total_groups} functional groups** based on dependency analysis.\n\n"
        
        comment += f"### 📊 Summary\n"
        comment += f"- **Total groups**: {total_groups}\n"
        comment += f"- **PRs created**: {len(branches)}\n\n"
        
        comment += f"### 🌿 Created Branches\n"
        for branch in branches:
            comment += f"- [{branch['branch']}]({branch['pr_url']}) (PR #{branch['pr_number']})\n"
        
        comment += f"\n### 📈 Analysis Summary\n"
        total_issues = sum(len(a.get("analysis", [])) for a in analysis)
        comment += f"- **Total code quality issues found**: {total_issues}\n"
        
        for result in analysis:
            if result["analysis"]:
                comment += f"\n**Group {result['group']}** ({len(result['files'])} files):\n"
                for report in result["analysis"]:
                    srp_count = len(report.get("srp", []))
                    dry_count = len(report.get("dry", []))
                    comment += f"  - `{report['file']}`: {srp_count} SRP, {dry_count} DRY issues\n"
        
        comment += "\n---\n"
        comment += "*Each group is a separate PR that can be reviewed independently. "
        comment += "Related files are grouped together based on import dependencies.*"
        
        return comment


pr_processor = PRProcessor()