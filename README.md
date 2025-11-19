# PR Splitter - Automated PR Branch Splitting

Automatically split large GitHub pull requests into smaller, manageable branches based on **dependency analysis**.

## What It Does

✅ **Monitors PRs** - Listens for PR events via GitHub webhook  
✅ **Detects Large PRs** - If PR has ≥15 files, it triggers splitting  
✅ **Analyzes Dependencies** - Groups related files by imports  
✅ **Creates Branches** - One branch per functional group  
✅ **Creates PRs** - One PR per branch for independent review  
✅ **Posts Summary** - Comments on original PR with results  

## Example

**Original PR: 20 files**
```
PR #100: "Add authentication and logging"
├── 8 files (auth.py, auth_utils.py, auth_middleware.py, ...)
├── 7 files (logger.py, log_handlers.py, ...)
├── 3 files (config.py, .env, ...)
└── 2 files (docs.md, README.md)
```

**Split into:**
- PR #101: `split/100/group-1` (8 auth files)
- PR #102: `split/100/group-2` (7 logging files)
- PR #103: `split/100/group-3` (3 config files)
- PR #104: `split/100/group-4` (2 docs files)

Each PR can be reviewed and merged independently! ✨

## Installation

### Prerequisites
- Python 3.11+
- Git
- GitHub account with token

### Local Setup

```bash
# Clone repository
git clone <repo_url>
cd code_reviewer

# Create virtual environment
python3 -m venv venv
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt

# Configure environment
cp .env.sample .env
# Edit .env with your GitHub token
```

### Docker Setup

```bash
docker-compose up --build
```

## Configuration

Edit `.env` file:

```bash
GITHUB_TOKEN=ghp_your_token_here
GITHUB_WEBHOOK_SECRET=your_webhook_secret
SERVER_PORT=8000
PR_FILE_THRESHOLD=15
```

## Running

### Local
```bash
python main.py
```

### Docker
```bash
docker-compose up
```

Server will start on `http://localhost:8000`

## GitHub Webhook Setup

1. Go to repository **Settings** → **Webhooks**
2. Click **Add webhook**
3. **Payload URL**: `https://your-server.com/webhooks/github`
4. **Content type**: `application/json`
5. **Secret**: Enter your `GITHUB_WEBHOOK_SECRET`
6. **Events**: Select **Pull requests**
7. Click **Add webhook**

## API Endpoints

- `POST /webhooks/github` - GitHub webhook (receives PR events)
- `GET /health` - Health check
- `GET /` - API info

## How It Works

```
GitHub PR Event (opened/synchronize)
         ↓
Webhook received at /webhooks/github
         ↓
Verify signature
         ↓
Parse PR info
         ↓
Check file count (≥15?)
         ↓ YES
Clone repository
         ↓
Get changed files
         ↓
Analyze dependencies & group files
         ↓
For each group:
  ├─ Create branch with only those files
  ├─ Single squashed commit
  ├─ Rebase onto base branch
  ├─ Push to remote
  └─ Create PR for group
         ↓
Post summary comment on original PR
         ↓
✅ Done!
```

## Project Structure

```
code_reviewer/
├── src/
│   ├── config/              # Configuration
│   │   └── settings.py
│   ├── core/                # Branching logic
│   │   ├── dependency_grouper.py
│   │   └── branch_manager.py
│   ├── integrations/        # GitHub API
│   │   └── github_api.py
│   ├── services/            # Business logic
│   │   └── branch_splitter.py
│   └── webhooks/            # Webhook handlers
│       └── github_webhook.py
├── api/                     # FastAPI routes
│   └── routes.py
├── main.py                  # Server entry point
├── requirements.txt
├── Dockerfile
└── docker-compose.yml
```

## Logs

- **Local**: Console output
- **Docker**: `docker logs pr-splitter`

## Performance

- **Clone**: ~5-15 seconds
- **Dependency analysis**: ~1-2 seconds per 100 files
- **Branch creation**: ~2-3 seconds per branch
- **Total**: ~30-60 seconds

## Troubleshooting

### Webhook not triggering
- Check GitHub webhook delivery logs
- Verify webhook secret matches
- Check server logs

### PR creation fails
- Verify GITHUB_TOKEN has `repo` scope
- Check GitHub rate limits
- Verify repository permissions

### Files not grouped correctly
- Verify Python syntax in files
- Check import statements are valid

## License

MIT

## Support

Open an issue on GitHub.