import sys
import os
import logging
from typing import Dict, Any, Optional
import jinja2
import httpx
import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText

# Add the project root to sys.path so we can import shared configuration and databases
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..")))

from fastapi import FastAPI, Depends, HTTPException, status, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from sqlalchemy.orm import Session

from backend.shared.config import settings
from backend.shared.database.connection import get_db
from backend.shared.models.db_models import EmailLog

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger("notification_agent")

app = FastAPI(title="Email & Notifications Agent")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Setup Jinja2 Environment to load HTML templates
TEMPLATES_DIR = os.path.join(os.path.dirname(__file__), "templates")
jinja_env = jinja2.Environment(
    loader=jinja2.FileSystemLoader(TEMPLATES_DIR),
    autoescape=True
)

class EmailRequest(BaseModel):
    recipient_email: str
    subject: str
    template_name: str
    template_data: Dict[str, Any]
    session_id: Optional[str] = None

class NotificationResponse(BaseModel):
    status: str
    delivery_id: str

def render_email_html(template_name: str, template_data: Dict[str, Any]) -> str:
    """
    Renders Jinja2 HTML templates. Fallbacks to a generic layout if template not found.
    """
    # Append .html extension if missing
    if not template_name.endswith(".html"):
        filename = f"{template_name}.html"
    else:
        filename = template_name

    try:
        template = jinja_env.get_template(filename)
        return template.render(**template_data)
    except jinja2.TemplateNotFound:
        logger.warning(f"Template '{filename}' not found in {TEMPLATES_DIR}. Using fallback template.")
        # Minimalist fallback HTML layout
        fallback_html = f"""
        <!DOCTYPE html>
        <html>
        <head>
            <meta charset="utf-8">
            <title>{template_data.get('subject', 'Notification')}</title>
        </head>
        <body style="font-family: Arial, sans-serif; background-color: #f4f4f5; padding: 20px; color: #1f2937;">
            <div style="background-color: #ffffff; max-width: 600px; margin: 0 auto; padding: 30px; border-radius: 8px; box-shadow: 0 4px 6px rgba(0,0,0,0.05);">
                <h1 style="color: #6366f1; font-size: 24px; margin-bottom: 20px;">Notification Update</h1>
                <div style="line-height: 1.6; font-size: 16px;">
                    {"".join(f"<p><strong>{key.replace('_', ' ').title()}:</strong> {value}</p>" for key, value in template_data.items())}
                </div>
                <hr style="border: 0; border-top: 1px solid #e4e4e7; margin: 25px 0;">
                <p style="font-size: 12px; color: #71717a; text-align: center;">Automated notification from AI Conversational Platform.</p>
            </div>
        </body>
        </html>
        """
        return fallback_html

def send_email_background(log_id: str, recipient: str, subject: str, html_content: str, db_url: str):
    """
    Helper executed as a BackgroundTask to send SMTP/Resend emails and update database status.
    Uses its own DB session to avoid session sharing issues in background threads.
    """
    from backend.shared.database.connection import SessionLocal
    session = SessionLocal()
    
    email_log = session.query(EmailLog).filter(EmailLog.id == log_id).first()
    if not email_log:
        logger.error(f"Email log not found for ID: {log_id}")
        session.close()
        return

    try:
        # Scenario 1: Try Resend API if API Key is set
        if settings.RESEND_API_KEY:
            logger.info("Attempting to send email via Resend API...")
            headers = {
                "Authorization": f"Bearer {settings.RESEND_API_KEY}",
                "Content-Type": "application/json"
            }
            payload = {
                "from": settings.SMTP_FROM_EMAIL,
                "to": [recipient],
                "subject": subject,
                "html": html_content
            }
            # Use synchronous httpx client inside background task
            with httpx.Client(timeout=10.0) as client:
                response = client.post("https://api.resend.com/emails", json=payload, headers=headers)
                if response.status_code in [200, 201]:
                    res_data = response.json()
                    email_log.status = "sent"
                    email_log.error_message = None
                    logger.info(f"Email sent successfully via Resend. ID: {res_data.get('id')}")
                else:
                    raise Exception(f"Resend returned status {response.status_code}: {response.text}")
        
        # Scenario 2: Try SMTP if configured (using SMTP credentials or non-localhost host)
        elif settings.SMTP_HOST and (settings.SMTP_USERNAME or settings.SMTP_HOST != "localhost"):
            logger.info(f"Attempting to send email via SMTP ({settings.SMTP_HOST}:{settings.SMTP_PORT})...")
            
            msg = MIMEMultipart("alternative")
            msg["Subject"] = subject
            msg["From"] = settings.SMTP_FROM_EMAIL
            msg["To"] = recipient
            
            part = MIMEText(html_content, "html")
            msg.attach(part)
            
            # Send via SMTP (handle SSL port 465 vs STARTTLS port 587 with automatic fallback)
            try:
                username = settings.SMTP_USERNAME.strip().strip('"').strip("'") if settings.SMTP_USERNAME else None
                password = settings.SMTP_PASSWORD.replace(" ", "").strip().strip('"').strip("'") if settings.SMTP_PASSWORD else None
                if settings.SMTP_PORT == 465:
                    with smtplib.SMTP_SSL(settings.SMTP_HOST, 465, timeout=10.0) as server:
                        if username and password:
                            server.login(username, password)
                        server.sendmail(settings.SMTP_FROM_EMAIL, [recipient], msg.as_string())
                else:
                    try:
                        with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT, timeout=8.0) as server:
                            if username and password:
                                server.starttls()
                                server.login(username, password)
                            server.sendmail(settings.SMTP_FROM_EMAIL, [recipient], msg.as_string())
                    except Exception as starttls_err:
                        # If port 587 times out or fails (common ISP block), auto-try SSL on port 465
                        logger.warning(f"Port {settings.SMTP_PORT} failed ({starttls_err}), retrying with SSL on port 465...")
                        with smtplib.SMTP_SSL(settings.SMTP_HOST, 465, timeout=10.0) as server:
                            if username and password:
                                server.login(username, password)
                            server.sendmail(settings.SMTP_FROM_EMAIL, [recipient], msg.as_string())
            except Exception as final_err:
                raise Exception(f"SMTP delivery failed: {final_err}")
            
            email_log.status = "sent"
            email_log.error_message = None
            logger.info("Email sent successfully via SMTP.")
            
        # Scenario 3: Fallback Mock sending (Logs to terminal/console)
        else:
            logger.info("=" * 60)
            logger.info(f"📨 [EMAIL NOTIFICATION DISPATCHED]")
            logger.info(f"📬 To: {recipient}")
            logger.info(f"📌 Subject: {subject}")
            if email_log:
                logger.info(f"🔑 Session ID: {email_log.session_id}")
            logger.info(f"ℹ️  Delivery Mode: MOCK CONSOLE (Configure SMTP in .env for live inbox delivery)")
            logger.info("=" * 60)
            email_log.status = "sent"
            email_log.error_message = "Logged locally (Mock Mode: Configure SMTP in .env for live inbox delivery)"
            
        session.commit()
    except Exception as e:
        logger.error(f"Failed to send email to {recipient}: {e}")
        email_log.status = "failed"
        email_log.error_message = str(e)
        try:
            session.commit()
        except Exception as db_err:
            logger.error(f"Failed to save email failure status: {db_err}")
    finally:
        session.close()

@app.post("/api/v1/notify/email", response_model=NotificationResponse)
async def send_email(payload: EmailRequest, background_tasks: BackgroundTasks, db: Session = Depends(get_db)):
    """
    Email & Notifications Agent:
    Renders HTML templates dynamically and sends transactional emails (asynchronously).
    Logs the dispatch status and metadata in PostgreSQL database.
    """
    # 1. Render template HTML
    html_content = render_email_html(payload.template_name, payload.template_data)
    
    # 2. Create local db log in "pending" status
    db_log = EmailLog(
        session_id=payload.session_id,
        recipient_email=payload.recipient_email,
        subject=payload.subject,
        template_name=payload.template_name,
        template_data=payload.template_data,
        status="pending"
    )
    
    db.add(db_log)
    try:
        db.commit()
        db.refresh(db_log)
    except Exception as e:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Database error writing pending email log: {str(e)}"
        )
        
    # 3. Add sending task to BackgroundTasks
    db_url = str(db.get_bind().url)
    background_tasks.add_task(
        send_email_background,
        log_id=db_log.id,
        recipient=payload.recipient_email,
        subject=payload.subject,
        html_content=html_content,
        db_url=db_url
    )
    
    return NotificationResponse(
        status="queued",
        delivery_id=db_log.id
    )

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8085)
