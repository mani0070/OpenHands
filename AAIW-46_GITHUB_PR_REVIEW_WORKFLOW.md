# AAIW-46: GitHub PR Review Workflow Implementation Plan

**Status:** Planning
**Created:** December 12, 2025
**Epic:** Multi-Agent GitHub Integration
**Dependencies:** AAIW-43 (LangGraph Migration)

---

## Executive Summary

Implement a multi-agent workflow that automates the GitHub pull request lifecycle:
1. **PR Creator Agent** - Creates and manages pull requests
2. **Code Reviewer Agent** - Analyzes code changes and generates reviews
3. **Comment Manager Agent** - Posts review comments to GitHub
4. **Human Approval Gate** - Pauses workflow for human decision-making

The workflow leverages OpenHands' existing LangGraphController and GitHub integration to provide a complete SDLC automation solution.

---

## Architecture Overview

### Controller Priority (from AAIW-43)
```
1. LangGraphController (when workflow_path is set) ← WE USE THIS
2. StateGraphController (default ReAct loop)
3. AgentController (legacy)
```

### Data Flow
```
User Request
    ↓
LangGraphController (reads workflows/github_pr_review.yaml)
    ↓
Agent Orchestration (4 agents + human-in-loop)
    ↓
GitHub API Integration (via GitHubPRsMixin)
    ↓
Event-Driven State Management
    ↓
Human Approval Gate
    ↓
PR Merge/Closure
```

### Existing Infrastructure Utilized
- ✅ `GitHubPRsMixin.create_pr()` - PR creation
- ✅ `GitHubPRsMixin.get_pr_details()` - PR fetching
- ✅ `GitHubPRsMixin.is_pr_open()` - PR status checking
- ✅ `LangGraphController` - Workflow orchestration
- ✅ `WorkflowControlAction` - State transitions
- ✅ Event-driven architecture - Real-time updates
- ✅ Human-in-the-loop support - Approval gates

---

## Phase 1: Foundation & Workflow Definition
**Duration:** 2-3 days
**Priority:** Critical

### Objectives
1. Create enhanced YAML workflow configuration
2. Extend GitHub service with PR commenting capabilities
3. Implement custom GitHub Actions
4. Add workflow memory management

### Deliverables

#### 1.1: Enhanced Workflow Configuration
**File:** `workflows/github_pr_review.yaml`

```yaml
name: GitHub PR Review Workflow
description: Automated PR creation, review, and approval workflow

agents:
  - name: pr_creator
    type: SWEAgent
    role: Create and manage GitHub pull requests
    tools:
      - execute_bash
      - str_replace_editor
      - git_branch
      - search_codebase
      - think
      - workflow_control
    config:
      github_integration: true
      capabilities:
        - create_branch
        - commit_changes
        - create_pr
        - update_pr

  - name: code_reviewer
    type: SWEAgent
    role: Review code changes and identify issues
    tools:
      - search_codebase
      - execute_bash
      - pytest_coverage
      - think
      - workflow_control
    config:
      github_integration: true
      capabilities:
        - fetch_pr
        - analyze_diff
        - check_tests
        - generate_review

  - name: comment_manager
    type: SWEAgent
    role: Post review comments to GitHub PR
    tools:
      - execute_bash
      - think
      - workflow_control
    config:
      github_integration: true
      capabilities:
        - post_comment
        - request_review
        - add_labels

  - name: pr_merger
    type: SWEAgent
    role: Merge approved pull requests
    tools:
      - execute_bash
      - workflow_control
    config:
      github_integration: true
      capabilities:
        - merge_pr
        - delete_branch

workflow:
  start: create_pr

  states:
    create_pr:
      agent: pr_creator
      description: |
        1. Validate changes are committed to feature branch
        2. Create GitHub pull request via API
        3. Store PR metadata in workflow memory
      memory_outputs:
        - pr_number
        - pr_url
        - repository
        - source_branch
        - target_branch
      transitions:
        - condition: pr_created
          next: review_code
        - condition: pr_creation_failed
          next: handle_error
        - condition: no_changes
          next: end

    review_code:
      agent: code_reviewer
      description: |
        1. Fetch PR details and diff from GitHub API
        2. Analyze code changes for quality issues
        3. Check test coverage and passing tests
        4. Generate structured review comments
        5. Assess overall PR quality (approve/request_changes)
      memory_inputs:
        - pr_number
        - repository
      memory_outputs:
        - review_comments
        - review_decision
        - test_results
        - coverage_percentage
      transitions:
        - condition: review_complete
          next: add_comments
        - condition: review_failed
          next: handle_error

    add_comments:
      agent: comment_manager
      description: |
        1. Retrieve review findings from workflow memory
        2. Format comments with line numbers and suggestions
        3. Post comments to PR via GitHub API
        4. Add appropriate labels (needs-review, quality-check, etc.)
        5. Request human reviewers
      memory_inputs:
        - pr_number
        - repository
        - review_comments
        - review_decision
      transitions:
        - condition: comments_posted
          next: await_human_approval
        - condition: comment_failed
          next: handle_error

    await_human_approval:
      type: human_in_the_loop
      description: |
        Pause workflow and wait for human reviewer to:
        - Review automated findings
        - Check code changes manually
        - Provide approval, rejection, or request changes
      ui_display:
        title: "PR Awaiting Human Review"
        message: "Review the automated analysis and provide your decision"
        pr_link: "${memory.pr_url}"
        review_summary: "${memory.review_comments}"
      transitions:
        - condition: approved
          next: merge_pr
        - condition: rejected
          next: close_pr
        - condition: needs_changes
          next: request_changes

    merge_pr:
      agent: pr_merger
      description: |
        1. Verify all checks passed
        2. Merge PR using configured merge strategy
        3. Delete feature branch (optional)
        4. Post merge confirmation
      memory_inputs:
        - pr_number
        - repository
      transitions:
        - condition: merged
          next: end
        - condition: merge_failed
          next: handle_error

    close_pr:
      agent: pr_creator
      description: |
        Close PR without merging and add rejection comment
      memory_inputs:
        - pr_number
        - repository
      transitions:
        - next: end

    request_changes:
      agent: comment_manager
      description: |
        Post change request comments and notify developer
      memory_inputs:
        - pr_number
        - repository
      transitions:
        - next: end

    handle_error:
      type: human_in_the_loop
      description: Handle workflow errors and decide next action
      transitions:
        - condition: retry
          next: create_pr
        - condition: abort
          next: end

    end:
      type: finish
      description: Workflow completed

memory:
  enabled: true
  type: conversation_memory
  schema:
    pr_number: int
    pr_url: str
    repository: str
    source_branch: str
    target_branch: str
    review_comments: list
    review_decision: str  # approve | request_changes | reject
    test_results: dict
    coverage_percentage: float
    human_decision: str

human_in_the_loop:
  enabled: true
  triggers:
    - pr_creation_failed
    - review_failed
    - comment_failed
    - await_human_approval
    - handle_error
  timeout: 86400  # 24 hours before auto-abort
```

#### 1.2: GitHub Actions Extension
**File:** `openhands/events/action/github.py`

```python
"""GitHub-specific actions for PR workflow automation."""

from pydantic import Field

from openhands.events.action.action import Action


class GitHubCreatePRAction(Action):
    """Create a GitHub pull request.

    This action creates a new pull request in the specified repository
    and stores PR metadata for downstream workflow steps.
    """

    repository: str = Field(
        description="Repository in format 'owner/repo'"
    )
    source_branch: str = Field(
        description="Branch containing changes"
    )
    target_branch: str = Field(
        default="main",
        description="Branch to merge into"
    )
    title: str = Field(
        description="PR title"
    )
    body: str = Field(
        default="",
        description="PR description/body"
    )
    draft: bool = Field(
        default=True,
        description="Create as draft PR"
    )
    labels: list[str] = Field(
        default_factory=list,
        description="Labels to add to PR"
    )

    @property
    def message(self) -> str:
        return f"Creating PR: {self.title} ({self.source_branch} → {self.target_branch})"


class GitHubAddCommentAction(Action):
    """Add a comment to a GitHub PR."""

    repository: str = Field(
        description="Repository in format 'owner/repo'"
    )
    pr_number: int = Field(
        description="Pull request number"
    )
    comment_body: str = Field(
        description="Comment text (supports Markdown)"
    )
    position: int | None = Field(
        default=None,
        description="Line number for inline comments in diff"
    )
    path: str | None = Field(
        default=None,
        description="File path for inline comments"
    )

    @property
    def message(self) -> str:
        comment_type = "inline" if self.position else "general"
        return f"Adding {comment_type} comment to PR #{self.pr_number}"


class GitHubRequestReviewAction(Action):
    """Request review on a GitHub PR."""

    repository: str = Field(
        description="Repository in format 'owner/repo'"
    )
    pr_number: int = Field(
        description="Pull request number"
    )
    reviewers: list[str] = Field(
        default_factory=list,
        description="GitHub usernames to request review from"
    )
    team_reviewers: list[str] = Field(
        default_factory=list,
        description="Team slugs to request review from"
    )

    @property
    def message(self) -> str:
        all_reviewers = self.reviewers + [f"team:{t}" for t in self.team_reviewers]
        return f"Requesting review from: {', '.join(all_reviewers)}"


class GitHubMergePRAction(Action):
    """Merge a GitHub pull request."""

    repository: str = Field(
        description="Repository in format 'owner/repo'"
    )
    pr_number: int = Field(
        description="Pull request number"
    )
    merge_method: str = Field(
        default="squash",
        description="Merge method: merge, squash, or rebase"
    )
    delete_branch: bool = Field(
        default=True,
        description="Delete source branch after merge"
    )

    @property
    def message(self) -> str:
        return f"Merging PR #{self.pr_number} using {self.merge_method}"


class GitHubAddLabelsAction(Action):
    """Add labels to a GitHub PR."""

    repository: str = Field(
        description="Repository in format 'owner/repo'"
    )
    pr_number: int = Field(
        description="Pull request number"
    )
    labels: list[str] = Field(
        description="Labels to add"
    )

    @property
    def message(self) -> str:
        return f"Adding labels to PR #{self.pr_number}: {', '.join(self.labels)}"
```

#### 1.3: GitHub Service Extensions
**File:** `openhands/integrations/github/service/prs.py` (extend existing)

Add these methods to `GitHubPRsMixin`:

```python
async def add_pr_comment(
    self,
    repo_name: str,
    pr_number: int,
    comment_body: str,
    position: int | None = None,
    path: str | None = None,
) -> dict:
    """Add a comment to a pull request.

    Args:
        repo_name: Repository in format 'owner/repo'
        pr_number: Pull request number
        comment_body: Comment text (Markdown supported)
        position: Line number in diff for inline comments
        path: File path for inline comments

    Returns:
        GitHub API response for created comment
    """
    if position and path:
        # Inline comment on specific line
        url = f'{self.BASE_URL}/repos/{repo_name}/pulls/{pr_number}/comments'
        payload = {
            'body': comment_body,
            'path': path,
            'position': position,
        }
    else:
        # General PR comment (uses issues API)
        url = f'{self.BASE_URL}/repos/{repo_name}/issues/{pr_number}/comments'
        payload = {'body': comment_body}

    response, _ = await self._make_request(
        url=url, params=payload, method=RequestMethod.POST
    )
    return response


async def request_pr_review(
    self,
    repo_name: str,
    pr_number: int,
    reviewers: list[str] | None = None,
    team_reviewers: list[str] | None = None,
) -> dict:
    """Request review on a pull request.

    Args:
        repo_name: Repository in format 'owner/repo'
        pr_number: Pull request number
        reviewers: List of GitHub usernames
        team_reviewers: List of team slugs

    Returns:
        GitHub API response
    """
    url = f'{self.BASE_URL}/repos/{repo_name}/pulls/{pr_number}/requested_reviewers'
    payload = {}

    if reviewers:
        payload['reviewers'] = reviewers
    if team_reviewers:
        payload['team_reviewers'] = team_reviewers

    response, _ = await self._make_request(
        url=url, params=payload, method=RequestMethod.POST
    )
    return response


async def merge_pr(
    self,
    repo_name: str,
    pr_number: int,
    merge_method: str = 'squash',
    commit_title: str | None = None,
    commit_message: str | None = None,
) -> dict:
    """Merge a pull request.

    Args:
        repo_name: Repository in format 'owner/repo'
        pr_number: Pull request number
        merge_method: 'merge', 'squash', or 'rebase'
        commit_title: Custom commit title
        commit_message: Custom commit message

    Returns:
        GitHub API response
    """
    url = f'{self.BASE_URL}/repos/{repo_name}/pulls/{pr_number}/merge'
    payload = {'merge_method': merge_method}

    if commit_title:
        payload['commit_title'] = commit_title
    if commit_message:
        payload['commit_message'] = commit_message

    response, _ = await self._make_request(
        url=url, params=payload, method=RequestMethod.PUT
    )
    return response


async def get_pr_diff(
    self,
    repo_name: str,
    pr_number: int,
) -> str:
    """Get the diff for a pull request.

    Args:
        repo_name: Repository in format 'owner/repo'
        pr_number: Pull request number

    Returns:
        Unified diff as string
    """
    url = f'{self.BASE_URL}/repos/{repo_name}/pulls/{pr_number}'

    # Request diff format using Accept header
    headers = {'Accept': 'application/vnd.github.v3.diff'}

    response, _ = await self._make_request(url=url, headers=headers)
    return response  # Returns diff as plain text
```

#### 1.4: Workflow Memory Manager
**File:** `openhands/controller/workflow_memory.py`

```python
"""Workflow memory management for multi-agent orchestration."""

from typing import Any


class WorkflowMemory:
    """Shared memory store for workflow state and data passing between agents."""

    def __init__(self):
        self._store: dict[str, Any] = {}

    def set(self, key: str, value: Any) -> None:
        """Store a value in workflow memory."""
        self._store[key] = value

    def get(self, key: str, default: Any = None) -> Any:
        """Retrieve a value from workflow memory."""
        return self._store.get(key, default)

    def update(self, data: dict[str, Any]) -> None:
        """Update multiple values at once."""
        self._store.update(data)

    def clear(self) -> None:
        """Clear all workflow memory."""
        self._store.clear()

    def to_dict(self) -> dict[str, Any]:
        """Export memory as dictionary."""
        return self._store.copy()

    def from_dict(self, data: dict[str, Any]) -> None:
        """Import memory from dictionary."""
        self._store = data.copy()
```

### Testing Strategy

#### Unit Tests
**File:** `tests/unit/test_github_pr_workflow.py`

```python
import pytest
from unittest.mock import AsyncMock, Mock, patch

from openhands.events.action.github import (
    GitHubCreatePRAction,
    GitHubAddCommentAction,
    GitHubMergePRAction,
)
from openhands.integrations.github.service.prs import GitHubPRsMixin


class TestGitHubActions:
    """Test GitHub action creation and validation."""

    def test_create_pr_action(self):
        action = GitHubCreatePRAction(
            repository="owner/repo",
            source_branch="feature/test",
            target_branch="main",
            title="Test PR",
        )
        assert action.repository == "owner/repo"
        assert action.draft is True  # Default
        assert "feature/test → main" in action.message

    def test_add_comment_action_general(self):
        action = GitHubAddCommentAction(
            repository="owner/repo",
            pr_number=123,
            comment_body="Great work!",
        )
        assert "general comment" in action.message

    def test_add_comment_action_inline(self):
        action = GitHubAddCommentAction(
            repository="owner/repo",
            pr_number=123,
            comment_body="Fix this",
            position=10,
            path="src/main.py",
        )
        assert "inline comment" in action.message


class TestGitHubPRsMixin:
    """Test GitHub PR service methods."""

    @pytest.mark.asyncio
    async def test_create_pr(self):
        mixin = GitHubPRsMixin()
        mixin._make_request = AsyncMock(return_value=(
            {'html_url': 'https://github.com/owner/repo/pull/1', 'number': 1},
            {}
        ))

        url = await mixin.create_pr(
            repo_name="owner/repo",
            source_branch="feature",
            target_branch="main",
            title="Test",
        )

        assert url == 'https://github.com/owner/repo/pull/1'

    @pytest.mark.asyncio
    async def test_add_pr_comment(self):
        mixin = GitHubPRsMixin()
        mixin._make_request = AsyncMock(return_value=(
            {'id': 123, 'body': 'Test comment'},
            {}
        ))

        result = await mixin.add_pr_comment(
            repo_name="owner/repo",
            pr_number=1,
            comment_body="Test comment",
        )

        assert result['body'] == 'Test comment'
```

### Success Criteria
- [ ] Workflow YAML validates and loads in LangGraphController
- [ ] All GitHub actions have proper Pydantic schemas
- [ ] GitHub service methods handle API errors gracefully
- [ ] Workflow memory persists data between agent transitions
- [ ] Unit tests achieve >80% coverage

---

## Phase 2: Agent Tool Integration
**Duration:** 3-4 days
**Priority:** High

### Objectives
1. Extend SWEAgent with GitHub-specific tools
2. Implement tool registration in workflow mode
3. Add agent capabilities for PR operations
4. Create agent prompt templates

### Deliverables

#### 2.1: GitHub Tools for SWEAgent
**File:** `openhands/agenthub/swe_agent/tools/github_tools.py`

```python
"""GitHub integration tools for SWEAgent."""

from typing import Any

from openhands.core.logger import openhands_logger as logger
from openhands.integrations.github.github_service import GithubServiceImpl
from openhands.controller.workflow_memory import WorkflowMemory


class GitHubTools:
    """GitHub API tools for SWEAgent in workflow mode."""

    def __init__(
        self,
        github_service: GithubServiceImpl,
        workflow_memory: WorkflowMemory,
    ):
        self.github = github_service
        self.memory = workflow_memory

    async def create_pull_request(
        self,
        repository: str,
        source_branch: str,
        target_branch: str,
        title: str,
        body: str = "",
        draft: bool = True,
    ) -> dict[str, Any]:
        """Create a GitHub pull request.

        Args:
            repository: Repo in format 'owner/repo'
            source_branch: Branch with changes
            target_branch: Branch to merge into
            title: PR title
            body: PR description
            draft: Create as draft PR

        Returns:
            Dictionary with pr_number, pr_url, and status
        """
        try:
            pr_url = await self.github.create_pr(
                repo_name=repository,
                source_branch=source_branch,
                target_branch=target_branch,
                title=title,
                body=body,
                draft=draft,
            )

            # Extract PR number from URL
            pr_number = int(pr_url.split('/')[-1])

            # Store in workflow memory
            self.memory.update({
                'pr_number': pr_number,
                'pr_url': pr_url,
                'repository': repository,
                'source_branch': source_branch,
                'target_branch': target_branch,
            })

            logger.info(f"[GitHubTools] Created PR #{pr_number}: {pr_url}")

            return {
                'success': True,
                'pr_number': pr_number,
                'pr_url': pr_url,
                'message': f"✅ PR created successfully: {pr_url}",
            }

        except Exception as e:
            logger.error(f"[GitHubTools] PR creation failed: {e}")
            return {
                'success': False,
                'error': str(e),
                'message': f"❌ Failed to create PR: {e}",
            }

    async def get_pr_diff(self, pr_number: int | None = None) -> dict[str, Any]:
        """Get the diff for a pull request.

        Args:
            pr_number: PR number (uses memory if not provided)

        Returns:
            Dictionary with diff content and metadata
        """
        if not pr_number:
            pr_number = self.memory.get('pr_number')

        repository = self.memory.get('repository')

        if not pr_number or not repository:
            return {
                'success': False,
                'error': 'Missing PR number or repository',
            }

        try:
            diff = await self.github.get_pr_diff(repository, pr_number)

            # Parse diff for analysis
            lines_changed = diff.count('\n+') + diff.count('\n-')
            files_changed = diff.count('diff --git')

            return {
                'success': True,
                'diff': diff,
                'lines_changed': lines_changed,
                'files_changed': files_changed,
            }

        except Exception as e:
            logger.error(f"[GitHubTools] Failed to fetch diff: {e}")
            return {
                'success': False,
                'error': str(e),
            }

    async def add_review_comment(
        self,
        comment: str,
        file_path: str | None = None,
        line_number: int | None = None,
    ) -> dict[str, Any]:
        """Add a review comment to the PR.

        Args:
            comment: Comment text
            file_path: File path for inline comments
            line_number: Line number for inline comments

        Returns:
            Dictionary with success status and comment ID
        """
        pr_number = self.memory.get('pr_number')
        repository = self.memory.get('repository')

        if not pr_number or not repository:
            return {
                'success': False,
                'error': 'No active PR in workflow memory',
            }

        try:
            result = await self.github.add_pr_comment(
                repo_name=repository,
                pr_number=pr_number,
                comment_body=comment,
                path=file_path,
                position=line_number,
            )

            # Store review comments in memory
            comments = self.memory.get('review_comments', [])
            comments.append({
                'comment': comment,
                'file': file_path,
                'line': line_number,
                'id': result.get('id'),
            })
            self.memory.set('review_comments', comments)

            return {
                'success': True,
                'comment_id': result.get('id'),
                'message': '✅ Comment added successfully',
            }

        except Exception as e:
            logger.error(f"[GitHubTools] Failed to add comment: {e}")
            return {
                'success': False,
                'error': str(e),
            }

    async def request_review(
        self,
        reviewers: list[str] | None = None,
    ) -> dict[str, Any]:
        """Request review on the PR.

        Args:
            reviewers: List of GitHub usernames

        Returns:
            Dictionary with success status
        """
        pr_number = self.memory.get('pr_number')
        repository = self.memory.get('repository')

        if not pr_number or not repository:
            return {
                'success': False,
                'error': 'No active PR in workflow memory',
            }

        try:
            await self.github.request_pr_review(
                repo_name=repository,
                pr_number=pr_number,
                reviewers=reviewers or [],
            )

            return {
                'success': True,
                'message': f"✅ Review requested from {len(reviewers or [])} reviewers",
            }

        except Exception as e:
            logger.error(f"[GitHubTools] Failed to request review: {e}")
            return {
                'success': False,
                'error': str(e),
            }
```

#### 2.2: Tool Registration in SWEAgent
**File:** `openhands/agenthub/swe_agent/swe_agent.py` (modifications)

Add GitHub tools registration in workflow mode:

```python
# In SWEAgent.__init__ method, after existing tool registration:

if hasattr(self.config, 'workflow_mode') and self.config.workflow_mode:
    # Check if agent has GitHub integration enabled
    if hasattr(self.config, 'github_integration') and self.config.github_integration:
        # Import GitHub service and workflow memory
        from openhands.integrations.github.github_service import GithubServiceImpl
        from openhands.controller.workflow_memory import WorkflowMemory
        from openhands.agenthub.swe_agent.tools.github_tools import GitHubTools

        # Initialize GitHub tools
        github_service = GithubServiceImpl(token=os.getenv('GITHUB_TOKEN'))
        workflow_memory = WorkflowMemory()  # Should be injected from controller

        self.github_tools = GitHubTools(github_service, workflow_memory)

        # Register GitHub tools
        self.tools.update({
            'create_pull_request': self.github_tools.create_pull_request,
            'get_pr_diff': self.github_tools.get_pr_diff,
            'add_review_comment': self.github_tools.add_review_comment,
            'request_review': self.github_tools.request_review,
        })

        logger.info('[SWEAgent] GitHub tools registered for workflow mode')
```

#### 2.3: Agent Prompt Templates
**File:** `openhands/agenthub/swe_agent/prompts/github_pr_creator.j2`

```jinja2
You are an expert software engineer responsible for creating well-structured GitHub pull requests.

Your current task is to create a pull request for the repository {{ repository }}.

## Available GitHub Tools:
- create_pull_request(repository, source_branch, target_branch, title, body, draft)
- get_pr_diff(pr_number)

## Steps to Complete:
1. Verify that changes have been committed to the source branch: {{ source_branch }}
2. Create a clear, descriptive PR title that summarizes the changes
3. Write a comprehensive PR body that includes:
   - Summary of changes
   - Motivation/context
   - Testing done
   - Related issues (if any)
4. Create the pull request as a draft initially
5. Store the PR number and URL in workflow memory

## Example PR Body Template:
```markdown
## Summary
Brief description of what this PR does.

## Changes
- List of key changes
- Another change

## Testing
- How the changes were tested
- Test coverage information

## Related Issues
Closes #123
```

Use the `workflow_control` tool to signal when PR creation is complete:
- workflow_control(condition="pr_created") - when successful
- workflow_control(condition="pr_creation_failed") - when failed
```

**File:** `openhands/agenthub/swe_agent/prompts/github_code_reviewer.j2`

```jinja2
You are an expert code reviewer responsible for analyzing pull requests and providing constructive feedback.

Your current task is to review PR #{{ pr_number }} in repository {{ repository }}.

## Available GitHub Tools:
- get_pr_diff(pr_number)
- add_review_comment(comment, file_path, line_number)

## Review Checklist:
1. **Code Quality**
   - Clean, readable code
   - Follows project conventions
   - No code smells or anti-patterns

2. **Functionality**
   - Changes match the PR description
   - No obvious bugs or errors
   - Edge cases handled

3. **Testing**
   - Adequate test coverage
   - Tests are meaningful
   - Tests pass

4. **Security**
   - No security vulnerabilities
   - Proper input validation
   - No hardcoded secrets

5. **Performance**
   - No obvious performance issues
   - Efficient algorithms
   - Resource usage reasonable

## Review Process:
1. Fetch the PR diff using get_pr_diff()
2. Analyze each file change carefully
3. Generate specific, actionable feedback
4. Post inline comments for code-specific issues
5. Store overall review decision in workflow memory:
   - review_decision: "approve" | "request_changes" | "comment"

## Comment Style:
- Be constructive and specific
- Provide examples of better approaches
- Link to relevant documentation
- Use code suggestions when applicable

Example inline comment:
```python
# ❌ Current approach
for item in items:
    if item.active:
        process(item)

# ✅ Suggested improvement
active_items = [item for item in items if item.active]
for item in active_items:
    process(item)
```

Use workflow_control when review is complete:
- workflow_control(condition="review_complete") - when finished
```

### Testing Strategy

#### Integration Tests
**File:** `tests/integration/test_github_workflow.py`

```python
import pytest
from unittest.mock import AsyncMock, patch

from openhands.controller.langgraph_controller import LangGraphController
from openhands.agenthub.swe_agent.tools.github_tools import GitHubTools


class TestGitHubWorkflowIntegration:
    """Integration tests for GitHub PR workflow."""

    @pytest.mark.asyncio
    async def test_create_pr_workflow_step(self):
        """Test PR creation step in workflow."""
        # Mock GitHub service
        mock_service = AsyncMock()
        mock_service.create_pr.return_value = "https://github.com/owner/repo/pull/123"

        # Test PR creation
        tools = GitHubTools(mock_service, WorkflowMemory())
        result = await tools.create_pull_request(
            repository="owner/repo",
            source_branch="feature",
            target_branch="main",
            title="Test PR",
        )

        assert result['success'] is True
        assert result['pr_number'] == 123
        assert 'github.com' in result['pr_url']

    @pytest.mark.asyncio
    async def test_review_workflow_step(self):
        """Test code review step in workflow."""
        # Mock GitHub service
        mock_service = AsyncMock()
        mock_service.get_pr_diff.return_value = """
        diff --git a/src/main.py b/src/main.py
        +def new_function():
        +    return True
        """

        # Test diff fetching
        memory = WorkflowMemory()
        memory.set('pr_number', 123)
        memory.set('repository', 'owner/repo')

        tools = GitHubTools(mock_service, memory)
        result = await tools.get_pr_diff()

        assert result['success'] is True
        assert 'new_function' in result['diff']
```

### Success Criteria
- [ ] GitHub tools successfully registered in SWEAgent workflow mode
- [ ] Agents can create PRs via GitHub API
- [ ] Agents can fetch and analyze PR diffs
- [ ] Agents can post review comments
- [ ] Workflow memory persists data between agent transitions
- [ ] Integration tests pass for all workflow steps

---

## Phase 3: Human-in-the-Loop Integration
**Duration:** 2 days
**Priority:** Medium

### Objectives
1. Implement human approval gate in workflow
2. Create UI components for approval interface
3. Add timeout and notification handling
4. Implement decision routing logic

### Deliverables

#### 3.1: Human Approval Handler
**File:** `openhands/controller/human_approval.py`

```python
"""Human approval gate for workflow automation."""

import asyncio
from datetime import datetime, timedelta
from enum import Enum
from typing import Callable

from openhands.core.logger import openhands_logger as logger


class ApprovalDecision(str, Enum):
    """Human approval decisions."""
    APPROVED = "approved"
    REJECTED = "rejected"
    NEEDS_CHANGES = "needs_changes"
    TIMEOUT = "timeout"


class HumanApprovalGate:
    """Manages human approval requests in workflows."""

    def __init__(
        self,
        timeout_seconds: int = 86400,  # 24 hours
        notification_callback: Callable | None = None,
    ):
        self.timeout_seconds = timeout_seconds
        self.notification_callback = notification_callback
        self._pending_approvals: dict[str, asyncio.Future] = {}

    async def request_approval(
        self,
        approval_id: str,
        context: dict,
    ) -> ApprovalDecision:
        """Request human approval and wait for response.

        Args:
            approval_id: Unique identifier for this approval request
            context: Context data to display to reviewer

        Returns:
            Approval decision or TIMEOUT
        """
        logger.info(f"[HumanApproval] Requesting approval: {approval_id}")

        # Create future for this approval
        future = asyncio.Future()
        self._pending_approvals[approval_id] = future

        # Send notification
        if self.notification_callback:
            await self.notification_callback(approval_id, context)

        # Wait for approval with timeout
        try:
            decision = await asyncio.wait_for(
                future,
                timeout=self.timeout_seconds
            )
            logger.info(f"[HumanApproval] Decision received: {decision}")
            return decision

        except asyncio.TimeoutError:
            logger.warning(f"[HumanApproval] Timeout for {approval_id}")
            return ApprovalDecision.TIMEOUT

        finally:
            # Cleanup
            self._pending_approvals.pop(approval_id, None)

    def submit_decision(
        self,
        approval_id: str,
        decision: ApprovalDecision,
    ) -> bool:
        """Submit a decision for a pending approval.

        Args:
            approval_id: Approval identifier
            decision: Human decision

        Returns:
            True if approval was pending, False otherwise
        """
        future = self._pending_approvals.get(approval_id)
        if not future or future.done():
            return False

        future.set_result(decision)
        return True
```

#### 3.2: Frontend Approval Interface
**File:** `frontend/src/components/workflow/PRApprovalGate.tsx`

```typescript
import { useState, useEffect } from 'react';
import { Button, Card, Badge, Spinner } from '@/components/ui';

interface PRApprovalGateProps {
  approvalId: string;
  prNumber: number;
  prUrl: string;
  repository: string;
  reviewSummary: string[];
  onDecision: (decision: 'approved' | 'rejected' | 'needs_changes') => void;
}

export function PRApprovalGate({
  approvalId,
  prNumber,
  prUrl,
  repository,
  reviewSummary,
  onDecision,
}: PRApprovalGateProps) {
  const [loading, setLoading] = useState(false);

  const handleDecision = async (decision: string) => {
    setLoading(true);
    try {
      await fetch(`/api/workflow/approval/${approvalId}`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ decision }),
      });
      onDecision(decision as any);
    } catch (error) {
      console.error('Failed to submit decision:', error);
    } finally {
      setLoading(false);
    }
  };

  return (
    <Card className="p-6 max-w-2xl mx-auto">
      <div className="flex items-center justify-between mb-4">
        <h2 className="text-xl font-bold">PR Awaiting Your Review</h2>
        <Badge variant="warning">Human Approval Required</Badge>
      </div>

      <div className="space-y-4">
        <div>
          <h3 className="font-semibold">Repository</h3>
          <p className="text-gray-600">{repository}</p>
        </div>

        <div>
          <h3 className="font-semibold">Pull Request</h3>
          <a
            href={prUrl}
            target="_blank"
            rel="noopener noreferrer"
            className="text-blue-600 hover:underline"
          >
            #{prNumber} - View on GitHub →
          </a>
        </div>

        <div>
          <h3 className="font-semibold mb-2">Automated Review Summary</h3>
          <ul className="list-disc list-inside space-y-1 text-gray-700">
            {reviewSummary.map((item, idx) => (
              <li key={idx}>{item}</li>
            ))}
          </ul>
        </div>

        <div className="flex gap-3 pt-4 border-t">
          <Button
            onClick={() => handleDecision('approved')}
            variant="success"
            disabled={loading}
          >
            {loading ? <Spinner /> : '✓ Approve & Merge'}
          </Button>
          <Button
            onClick={() => handleDecision('needs_changes')}
            variant="warning"
            disabled={loading}
          >
            Request Changes
          </Button>
          <Button
            onClick={() => handleDecision('rejected')}
            variant="danger"
            disabled={loading}
          >
            ✗ Reject
          </Button>
        </div>
      </div>
    </Card>
  );
}
```

### Success Criteria
- [ ] Workflow pauses at approval gate
- [ ] UI displays PR context and review summary
- [ ] Human decisions route to correct workflow transitions
- [ ] Timeout handling works correctly
- [ ] Notifications sent to reviewers

---

## Phase 4: End-to-End Testing & Documentation
**Duration:** 2-3 days
**Priority:** High

### Objectives
1. Complete end-to-end workflow testing
2. Create user documentation
3. Add example workflows
4. Performance optimization

### Deliverables

#### 4.1: E2E Test Suite
**File:** `tests/e2e/test_github_pr_workflow_e2e.py`

```python
import pytest
from unittest.mock import AsyncMock

from openhands.controller.controller_factory import ControllerFactory
from openhands.core.config import AppConfig


@pytest.mark.e2e
class TestGitHubPRWorkflowE2E:
    """End-to-end tests for complete GitHub PR workflow."""

    @pytest.mark.asyncio
    async def test_complete_pr_workflow(self, temp_workspace):
        """Test complete workflow from PR creation to merge."""
        # Setup
        config = AppConfig()
        config.workspace_base = temp_workspace
        config.workflow_path = "workflows/github_pr_review.yaml"

        # Create controller
        controller = ControllerFactory.get_controller(config)

        # Start workflow
        task = """
        Create a pull request for repository 'test/repo':
        - Source: feature/test
        - Target: main
        - Title: Add test feature
        """

        # Execute workflow (mock human approval)
        with patch('openhands.controller.human_approval.HumanApprovalGate.request_approval') as mock_approval:
            mock_approval.return_value = ApprovalDecision.APPROVED

            result = await controller.start(task)

        # Verify
        assert result.state == AgentState.FINISHED
        assert "pr_created" in controller.workflow_memory.to_dict()
```

#### 4.2: User Documentation
**File:** `docs/workflows/github_pr_review.md`

```markdown
# GitHub PR Review Workflow

Automate your pull request lifecycle with AI-powered code review and human approval gates.

## Quick Start

1. **Enable workflow in config.toml:**
   ```toml
   [agent]
   workflow_path = "workflows/github_pr_review.yaml"

   [github]
   token = "ghp_your_token_here"
   ```

2. **Start OpenHands:**
   ```bash
   make run
   ```

3. **Trigger workflow:**
   ```
   Create a pull request for my-org/my-repo from feature/new-ui to main
   ```

## Workflow Steps

1. **PR Creation** - Agent commits changes and creates PR
2. **Code Review** - Automated analysis of changes
3. **Add Comments** - Review findings posted to GitHub
4. **Human Approval** - You review and approve/reject
5. **Merge** - Approved PRs are automatically merged

## Configuration

See `workflows/github_pr_review.yaml` for full configuration options.
```

### Success Criteria
- [ ] E2E tests pass for complete workflow
- [ ] Documentation covers all features
- [ ] Example workflows provided
- [ ] Performance meets requirements (<30s per agent transition)

---

## Configuration Example

**File:** `config.toml` (user configuration)

```toml
[core]
workspace_base = "./workspace"
max_iterations = 100

[llm]
model = "claude-sonnet-4-5-20250929"
api_key = "sk-..."
temperature = 0.0

[agent]
workflow_path = "workflows/github_pr_review.yaml"
workflow_mode = true

[github]
token = "ghp_your_github_token"
default_reviewers = ["reviewer1", "reviewer2"]

[workflow]
human_approval_timeout = 86400  # 24 hours
auto_merge_on_approval = true
delete_branch_after_merge = true
```

---

## Success Metrics

### Technical Metrics
- [ ] Workflow completion rate: >95%
- [ ] Average workflow duration: <5 minutes (excluding human approval)
- [ ] API error rate: <2%
- [ ] Test coverage: >85%

### User Experience Metrics
- [ ] Time to first PR: <2 minutes
- [ ] Review comment accuracy: >90% helpful
- [ ] False positive rate: <10%
- [ ] User satisfaction: >4/5

---

## Risks & Mitigation

| Risk | Impact | Mitigation |
|------|---------|-----------|
| GitHub API rate limits | High | Implement caching, request batching |
| Workflow state loss | High | Persistent memory storage, checkpointing |
| Long human approval times | Medium | Configurable timeouts, reminders |
| False positive reviews | Medium | Confidence scoring, human override |
| Network failures | Medium | Retry logic, graceful degradation |

---

## Future Enhancements

### Phase 5: Advanced Features (Future)
- [ ] Multi-repository support
- [ ] Custom review rules engine
- [ ] Integration with CI/CD pipelines
- [ ] PR template management
- [ ] Automatic conflict resolution
- [ ] Review assignment based on code ownership
- [ ] Slack/Teams notifications
- [ ] Analytics dashboard

---

## References

- [AAIW-43: LangGraph Migration](./AAIW-43_FINAL_SUMMARY.md)
- [GitHub API Documentation](https://docs.github.com/en/rest)
- [LangGraphController Design](./openhands/controller/langgraph_controller.py)
- [Workflow YAML Schema](./workflows/sdlc.yaml)

---

**Document Version:** 1.0
**Last Updated:** December 12, 2025
**Next Review:** After Phase 1 completion
