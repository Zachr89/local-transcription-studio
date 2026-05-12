"""FastAPI server for transcription studio."""

import os
import json
import hashlib
import tempfile
from pathlib import Path
from typing import Optional
from datetime import datetime

from fastapi import FastAPI, File, UploadFile, Form, HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse, FileResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
import stripe

from .transcriber import TranscriptionEngine
from .models import TranscriptionJob, TranscriptionResult

# Initialize Stripe
stripe.api_key = os.getenv("STRIPE_SECRET_KEY", "")
STRIPE_PUBLISHABLE_KEY = os.getenv("STRIPE_PUBLISHABLE_KEY", "")
STRIPE_WEBHOOK_SECRET = os.getenv("STRIPE_WEBHOOK_SECRET", "")

app = FastAPI(title="Local Transcription Studio")

# Setup directories
BASE_DIR = Path(__file__).parent
STATIC_DIR = BASE_DIR / "static"
TEMPLATES_DIR = BASE_DIR / "templates"
UPLOAD_DIR = Path(tempfile.gettempdir()) / "transcription-uploads"
UPLOAD_DIR.mkdir(exist_ok=True)

templates = Jinja2Templates(directory=str(TEMPLATES_DIR))

# Initialize transcription engine
engine = TranscriptionEngine()

# In-memory job storage (replace with DB for production)
jobs_db = {}


@app.get("/", response_class=HTMLResponse)
async def home(request: Request):
    """Main application page."""
    return templates.TemplateResponse("index.html", {
        "request": request,
        "stripe_publishable_key": STRIPE_PUBLISHABLE_KEY
    })


@app.get("/pricing", response_class=HTMLResponse)
async def pricing_page(request: Request):
    """Pricing and upgrade page."""
    return templates.TemplateResponse("pricing.html", {
        "request": request,
        "stripe_publishable_key": STRIPE_PUBLISHABLE_KEY
    })


@app.post("/api/transcribe")
async def transcribe_file(
    file: UploadFile = File(...),
    model: str = Form("base"),
    language: Optional[str] = Form(None),
    diarization: bool = Form(False)
):
    """Start a transcription job."""
    
    # Check file size (free tier: 25MB limit, pro: unlimited)
    file_size = 0
    content = await file.read()
    file_size = len(content)
    
    FREE_TIER_LIMIT = 25 * 1024 * 1024  # 25MB
    if file_size > FREE_TIER_LIMIT:
        # Check if user has pro access (simplified - should check DB)
        raise HTTPException(
            status_code=402,
            detail="File size exceeds free tier limit (25MB). Upgrade to Pro for unlimited file sizes."
        )
    
    # Save uploaded file
    file_hash = hashlib.sha256(content).hexdigest()[:12]
    file_path = UPLOAD_DIR / f"{file_hash}_{file.filename}"
    
    with open(file_path, "wb") as f:
        f.write(content)
    
    # Create job
    job_id = file_hash
    job = TranscriptionJob(
        job_id=job_id,
        filename=file.filename,
        file_path=str(file_path),
        model=model,
        language=language,
        diarization=diarization,
        status="queued"
    )
    jobs_db[job_id] = job
    
    # Start transcription in background
    import threading
    def process():
        try:
            jobs_db[job_id].status = "processing"
            result = engine.transcribe(
                audio_path=str(file_path),
                model_size=model,
                language=language,
                enable_diarization=diarization
            )
            jobs_db[job_id].result = result
            jobs_db[job_id].status = "completed"
        except Exception as e:
            jobs_db[job_id].status = "failed"
            jobs_db[job_id].error = str(e)
    
    threading.Thread(target=process, daemon=True).start()
    
    return {"job_id": job_id, "status": "queued"}


@app.get("/api/jobs/{job_id}")
async def get_job_status(job_id: str):
    """Get transcription job status and results."""
    if job_id not in jobs_db:
        raise HTTPException(status_code=404, detail="Job not found")
    
    job = jobs_db[job_id]
    return {
        "job_id": job.job_id,
        "filename": job.filename,
        "status": job.status,
        "result": job.result.dict() if job.result else None,
        "error": job.error
    }


@app.get("/api/export/{job_id}/{format}")
async def export_transcript(job_id: str, format: str):
    """Export transcript in various formats (srt, vtt, txt, json)."""
    if job_id not in jobs_db:
        raise HTTPException(status_code=404, detail="Job not found")
    
    job = jobs_db[job_id]
    if not job.result:
        raise HTTPException(status_code=400, detail="Transcription not ready")
    
    if format == "json":
        return JSONResponse(content=job.result.dict())
    
    elif format == "txt":
        text = job.result.text
        return FileResponse(
            path=None,
            media_type="text/plain",
            headers={"Content-Disposition": f"attachment; filename={job.filename}.txt"},
            content=text.encode()
        )
    
    elif format == "srt":
        srt_content = _generate_srt(job.result.segments)
        return FileResponse(
            path=None,
            media_type="text/plain",
            headers={"Content-Disposition": f"attachment; filename={job.filename}.srt"},
            content=srt_content.encode()
        )
    
    elif format == "vtt":
        vtt_content = _generate_vtt(job.result.segments)
        return FileResponse(
            path=None,
            media_type="text/vtt",
            headers={"Content-Disposition": f"attachment; filename={job.filename}.vtt"},
            content=vtt_content.encode()
        )
    
    else:
        raise HTTPException(status_code=400, detail="Invalid format")


def _generate_srt(segments):
    """Generate SRT subtitle format."""
    srt = []
    for i, seg in enumerate(segments, 1):
        start = _format_timestamp(seg["start"], srt=True)
        end = _format_timestamp(seg["end"], srt=True)
        text = seg["text"].strip()
        srt.append(f"{i}\n{start} --> {end}\n{text}\n")
    return "\n".join(srt)


def _generate_vtt(segments):
    """Generate WebVTT subtitle format."""
    vtt = ["WEBVTT\n"]
    for seg in segments:
        start = _format_timestamp(seg["start"])
        end = _format_timestamp(seg["end"])
        text = seg["text"].strip()
        vtt.append(f"{start} --> {end}\n{text}\n")
    return "\n".join(vtt)


def _format_timestamp(seconds, srt=False):
    """Format timestamp for subtitles."""
    hours = int(seconds // 3600)
    minutes = int((seconds % 3600) // 60)
    secs = int(seconds % 60)
    millis = int((seconds % 1) * 1000)
    
    if srt:
        return f"{hours:02d}:{minutes:02d}:{secs:02d},{millis:03d}"
    else:
        return f"{hours:02d}:{minutes:02d}:{secs:02d}.{millis:03d}"


# Stripe integration
@app.post("/api/create-checkout-session")
async def create_checkout_session(request: Request):
    """Create Stripe checkout session for Pro upgrade."""
    if not stripe.api_key:
        raise HTTPException(status_code=500, detail="Stripe not configured")
    
    try:
        checkout_session = stripe.checkout.Session.create(
            payment_method_types=["card"],
            line_items=[{
                "price_data": {
                    "currency": "usd",
                    "unit_amount": 1900,  # $19.00
                    "product_data": {
                        "name": "Transcription Studio Pro",
                        "description": "Unlimited file sizes, batch processing, priority support"
                    },
                    "recurring": {
                        "interval": "month"
                    }
                },
                "quantity": 1
            }],
            mode="subscription",
            success_url=f"{request.base_url}success?session_id={{CHECKOUT_SESSION_ID}}",
            cancel_url=f"{request.base_url}pricing"
        )
        return {"sessionId": checkout_session.id}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/success", response_class=HTMLResponse)
async def success_page(request: Request, session_id: str):
    """Payment success page."""
    return templates.TemplateResponse("success.html", {
        "request": request,
        "session_id": session_id
    })


@app.post("/api/webhook")
async def stripe_webhook(request: Request):
    """Handle Stripe webhooks."""
    if not STRIPE_WEBHOOK_SECRET:
        raise HTTPException(status_code=500, detail="Webhook secret not configured")
    
    payload = await request.body()
    sig_header = request.headers.get("stripe-signature")
    
    try:
        event = stripe.Webhook.construct_event(
            payload, sig_header, STRIPE_WEBHOOK_SECRET
        )
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))
    
    # Handle events
    if event["type"] == "checkout.session.completed":
        session = event["data"]["object"]
        # TODO: Activate pro features for customer
        # Should update user record in database
        print(f"Payment successful for session: {session['id']}")
    
    elif event["type"] == "customer.subscription.deleted":
        subscription = event["data"]["object"]
        # TODO: Deactivate pro features
        print(f"Subscription cancelled: {subscription['id']}")
    
    return {"status": "success"}


@app.get("/health")
async def health_check():
    """Health check endpoint."""
    return {"status": "ok", "version": "0.1.0"}
