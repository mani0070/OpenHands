<a name="readme-top"></a>

<div align="center">
  <img src="https://raw.githubusercontent.com/OpenHands/docs/main/openhands/static/img/logo.png" alt="Logo" width="200">
  <h1 align="center" style="border-bottom: none">OpenHands: AI-Driven Development</h1>
</div>


<div align="center">
  <a href="https://github.com/OpenHands/OpenHands/blob/main/LICENSE"><img src="https://img.shields.io/badge/LICENSE-MIT-20B2AA?style=for-the-badge" alt="MIT License"></a>
  <a href="https://docs.google.com/spreadsheets/d/1wOUdFCMyY6Nt0AIqF705KN4JKOWgeI4wUGUP60krXXs/edit?gid=811504672#gid=811504672"><img src="https://img.shields.io/badge/SWEBench-72.8-00cc00?logoColor=FFE165&style=for-the-badge" alt="Benchmark Score"></a>
  <br/>
  <a href="https://docs.openhands.dev/sdk"><img src="https://img.shields.io/badge/Documentation-000?logo=googledocs&logoColor=FFE165&style=for-the-badge" alt="Check out the documentation"></a>
  <a href="https://arxiv.org/abs/2511.03690"><img src="https://img.shields.io/badge/Paper-000?logoColor=FFE165&logo=arxiv&style=for-the-badge" alt="Tech Report"></a>


  <!-- Keep these links. Translations will automatically update with the README. -->
  <a href="https://www.readme-i18n.com/OpenHands/OpenHands?lang=de">Deutsch</a> |
  <a href="https://www.readme-i18n.com/OpenHands/OpenHands?lang=es">Español</a> |
  <a href="https://www.readme-i18n.com/OpenHands/OpenHands?lang=fr">français</a> |
  <a href="https://www.readme-i18n.com/OpenHands/OpenHands?lang=ja">日本語</a> |
  <a href="https://www.readme-i18n.com/OpenHands/OpenHands?lang=ko">한국어</a> |
  <a href="https://www.readme-i18n.com/OpenHands/OpenHands?lang=pt">Português</a> |
  <a href="https://www.readme-i18n.com/OpenHands/OpenHands?lang=ru">Русский</a> |
  <a href="https://www.readme-i18n.com/OpenHands/OpenHands?lang=zh">中文</a>

</div>

<hr>

## 🚀 Team Development Setup

This repository has been forked for team development. Follow these instructions to set up your local development environment:

### Prerequisites
- **Python 3.12+** (Python 3.13.5 tested and working)
- **Poetry** for dependency management
- **Git** for version control
- **Node.js and npm** for frontend development

### Quick Start

1. **Fork and Clone**
   ```bash
   # Fork the repository on GitHub to your team organization
   # Clone your fork
   git clone https://github.com/YOUR-TEAM-ORG/OpenHands.git
   cd OpenHands
   ```

2. **Install Dependencies**
   ```bash
   # Install all project dependencies (including dev dependencies)
   poetry install --with dev
   ```

3. **Set Up Pre-commit Hooks**
   ```bash
   # Install pre-commit hooks for code quality checks
   poetry run pre-commit install

   # Test hooks (optional but recommended)
   poetry run pre-commit run --all-files
   ```

4. **Create Development Branch**
   ```bash
   # Create and switch to your development branch
   git checkout -b team-development
   ```

5. **Verify Installation**
   ```bash
   # Check Python version
   python3 --version

   # Verify Poetry environment
   poetry env info

   # Test that pre-commit is working
   poetry run pre-commit --version
   ```

### Development Workflow

- **Main Branch**: `main` - Contains stable upstream code
- **Development Branch**: `team-development` - Active team development
- **Feature Branches**: Create from `team-development` for specific features

### Code Quality Tools

This project uses several tools to maintain code quality:
- **Ruff**: Fast Python linter and formatter
- **MyPy**: Static type checking
- **Pre-commit**: Automated code quality checks before commits

All checks run automatically when you commit code. To manually run checks:
```bash
poetry run pre-commit run --all-files
```

### API Keys and Configuration

Before running OpenHands, you need to configure API keys for LLM providers and external services.

#### Method 1: Interactive Setup (Recommended)
```bash
make setup-config
```
This will prompt you for:
- Workspace directory
- LLM model name (e.g., `claude-3-5-sonnet-20241022` or `gpt-4o`)
- LLM API key
- Base URL (optional, for local LLMs)

#### Method 2: Manual Configuration
1. Copy the template configuration:
   ```bash
   cp config.template.toml config.toml
   ```

2. Edit `config.toml` and add your API keys:
   ```toml
   [llm]
   model = "claude-3-5-sonnet-20241022"  # or your preferred model
   api_key = "sk-ant-..."  # Your Anthropic API key
   
   # Optional: Configure backup LLM
   [llm.gpt4o-mini]
   model = "gpt-4o"
   api_key = "sk-..."  # Your OpenAI API key
   ```

#### GitHub Personal Access Token
For GitHub operations, set the `GITHUB_TOKEN` environment variable:

1. Create a GitHub PAT at: https://github.com/settings/tokens
2. Required scopes: `repo`, `workflow`, `read:org`
3. Set the environment variable:
   ```bash
   export GITHUB_TOKEN="ghp_..."
   ```

#### Obtaining API Keys
- **Anthropic (Claude)**: https://console.anthropic.com/
- **OpenAI (GPT)**: https://platform.openai.com/api-keys
- **GitHub PAT**: https://github.com/settings/tokens

#### Validating Your Configuration
Test your API keys:
```bash
# Test GitHub token
curl -H "Authorization: Bearer $GITHUB_TOKEN" https://api.github.com/user

# Test LLM connection by running OpenHands
make run
```

### Secrets Management

**⚠️ CRITICAL SECURITY GUIDELINES:**

1. **Never commit API keys to Git**
   - `config.toml` is already in `.gitignore`
   - Always use `config.template.toml` as the template
   - Each team member should have their own API keys

2. **Environment Variables for Production**
   - Use environment variables instead of config files in CI/CD
   - Store secrets in secure vaults (e.g., 1Password, AWS Secrets Manager)

3. **Key Rotation Best Practices**
   - Rotate API keys regularly (every 90 days)
   - Immediately revoke compromised keys
   - Use separate keys for development and production

4. **Team Key Management**
   - Use team/organization accounts for shared resources
   - Implement least-privilege access
   - Monitor API usage and set spending limits

5. **Configuration Priority**
   ```
   Environment Variables > config.toml > Default Values
   ```

### Running the Project

Refer to the official documentation sections below for running specific components (CLI, GUI, SDK).

<hr>

🙌 Welcome to OpenHands, a [community](COMMUNITY.md) focused on AI-driven development. We’d love for you to [join us on Slack](https://dub.sh/openhands).

There are a few ways to work with OpenHands:

### OpenHands Software Agent SDK
The SDK is a composable Python library that contains all of our agentic tech. It's the engine that powers everything else below.

Define agents in code, then run them locally, or scale to 1000s of agents in the cloud.

[Check out the docs](https://docs.openhands.dev/sdk) or [view the source](https://github.com/OpenHands/software-agent-sdk/)

### OpenHands CLI
The CLI is the easiest way to start using OpenHands. The experience will be familiar to anyone who has worked
with e.g. Claude Code or Codex. You can power it with Claude, GPT, or any other LLM.

[Check out the docs](https://docs.openhands.dev/openhands/usage/run-openhands/cli-mode) or [view the source](https://github.com/OpenHands/OpenHands-CLI)

### OpenHands Local GUI
Use the Local GUI for running agents on your laptop. It comes with a REST API and a single-page React application.
The experience will be familiar to anyone who has used Devin or Jules.

[Check out the docs](https://docs.openhands.dev/openhands/usage/run-openhands/local-setup) or view the source in this repo.

### OpenHands Cloud
This is a deployment of OpenHands GUI, running on hosted infrastructure.

You can try it with a free $10 credit by [signing in with your GitHub account](https://app.all-hands.dev).

OpenHands Cloud comes with source-available features and integrations:
- Integrations with Slack, Jira, and Linear
- Multi-user support
- RBAC and permissions
- Collaboration features (e.g., conversation sharing)

### OpenHands Enterprise
Large enterprises can work with us to self-host OpenHands Cloud in their own VPC, via Kubernetes.
OpenHands Enterprise can also work with the CLI and SDK above.

OpenHands Enterprise is source-available--you can see all the source code here in the enterprise/ directory,
but you'll need to purchase a license if you want to run it for more than one month.

Enterprise contracts also come with extended support and access to our research team.

Learn more at [openhands.dev/enterprise](https://openhands.dev/enterprise)

### Everything Else

Check out our [Product Roadmap](https://github.com/orgs/openhands/projects/1), and feel free to
[open up an issue](https://github.com/OpenHands/OpenHands/issues) if there's something you'd like to see!

You might also be interested in our [evaluation infrastructure](https://github.com/OpenHands/benchmarks), our [chrome extension](https://github.com/OpenHands/openhands-chrome-extension/), or our [Theory-of-Mind module](https://github.com/OpenHands/ToM-SWE).

All our work is available under the MIT license, except for the `enterprise/` directory in this repository (see the [enterprise license](enterprise/LICENSE) for details).
The core `openhands` and `agent-server` Docker images are fully MIT-licensed as well.

If you need help with anything, or just want to chat, [come find us on Slack](https://dub.sh/openhands).
