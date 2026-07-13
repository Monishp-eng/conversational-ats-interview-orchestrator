import sys
import os
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..")))

from fastapi import FastAPI, HTTPException, status
from pydantic import BaseModel, EmailStr
from typing import Dict, Any, Optional

app = FastAPI(title="Email, Notifications & Alerts Agent")

class EmailRequest(BaseModel):
    recipient_email: str
    subject: str
    template_name: str
    template_data: Dict[str, Any]

class WebhookAlertRequest(BaseModel):
    channel: str # "slack" or "discord"
    event_type: str
    candidate_name: str
    message: str

class NotificationResponse(BaseModel):
    status: str
    delivery_id: str

@app.post("/api/v1/notify/email", response_model=NotificationResponse)
async def send_email(payload: EmailRequest):
    """
    Simulates Jinja2 template rendering and transactional SMTP/Resend mailing.
    """
    print(f"[MOCK EMAIL] Sending to {payload.recipient_email} - Subject: {payload.subject}")
    return NotificationResponse(
        status="queued",
        delivery_id="mock_msg_55ffaa99"
    )

@app.post("/api/v1/notify/webhook", response_model=NotificationResponse)
async def send_webhook(payload: WebhookAlertRequest):
    """
    Simulates sending formatted Slack block kit or Discord rich embed alerts.
    """
    print(f"[MOCK WEBHOOK] Channel: {payload.channel} - Alert: {payload.event_type} for {payload.candidate_name}")
    return NotificationResponse(
        status="sent",
        delivery_id=f"{payload.channel}_webhook_success"
    )

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8085)
