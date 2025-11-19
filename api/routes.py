"""API routes"""
from fastapi import APIRouter, Request, HTTPException, BackgroundTasks
from fastapi.responses import JSONResponse
import logging

from src.webhooks.github_webhook import verify_github_signature, parse_webhook_payload, should_process_pr
from src.services.branch_splitter import branch_splitter

logger = logging.getLogger(__name__)
router = APIRouter()


@router.post("/webhooks/github")
async def github_webhook(request: Request, background_tasks: BackgroundTasks):
    """GitHub webhook endpoint"""
    
    # Verify signature
    signature = request.headers.get("X-Hub-Signature-256", "")
    payload_body = await request.body()
    
    if not verify_github_signature(payload_body, signature):
        logger.warning("Invalid GitHub webhook signature")
        raise HTTPException(status_code=401, detail="Invalid signature")
    
    # Parse payload
    try:
        payload = await request.json()
    except Exception as e:
        logger.error(f"Error parsing payload: {e}")
        raise HTTPException(status_code=400, detail="Invalid payload")
    
    # Extract PR info
    pr_info = parse_webhook_payload(payload)
    if not pr_info:
        return JSONResponse({"status": "ignored", "reason": "Not a PR event"})
    
    logger.info(f"Received webhook for PR #{pr_info['pr_number']}: {pr_info['pr_title']}")
    
    # Check if should process
    if not should_process_pr(pr_info):
        return JSONResponse({
            "status": "ignored",
            "reason": f"Only {pr_info['files_changed']} files (threshold: {15})"
        })
    
    # Process in background
    logger.info(f"Scheduling PR #{pr_info['pr_number']} for splitting")
    background_tasks.add_task(branch_splitter.split_pr, pr_info)
    
    return JSONResponse({
        "status": "queued",
        "message": f"PR #{pr_info['pr_number']} queued for splitting",
        "pr_number": pr_info['pr_number'],
        "files_changed": pr_info['files_changed']
    })


@router.get("/health")
async def health():
    """Health check endpoint"""
    return JSONResponse({"status": "healthy", "service": "PR Splitter"})


@router.get("/")
async def root():
    """Root endpoint"""
    return JSONResponse({
        "name": "PR Splitter",
        "version": "1.0.0",
        "description": "Automatically split large PRs into functional branches",
        "status": "running",
        "endpoints": {
            "health": "/health",
            "webhook": "/webhooks/github"
        }
    })