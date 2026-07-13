# ✉️ Email, Notifications & Alerts Agent
**Developer:** Shaylaja

## 📋 Responsibilities
Your module handles outbound transactional communications:
1. **HTML Email Rendering**: Merge candidate evaluations into beautiful HTML emails using Jinja2 templates.
2. **SMTP/Resend Sending**: Ship transactional emails to candidates and detailed reports to recruiters.
3. **Webhook Alerts**: Push session progress and proctoring violations to recruiter Slack/Discord channels.

## 🔌 API Schema Contracts

### 1. Send Email Notification (`POST /api/v1/notify/email`)
**Request Body (`EmailRequest`):**
```json
{
  "recipient_email": "candidate@example.com",
  "subject": "Interview Complete - Next Steps",
  "template_name": "candidate_thank_you",
  "template_data": {
    "candidate_name": "John Doe",
    "position": "Python Developer"
  }
}
```

**Response Body (`NotificationResponse`):**
```json
{
  "status": "queued",
  "delivery_id": "msg_9a2b8c4d"
}
```

---

### 2. Trigger System Alert Webhook (`POST /api/v1/notify/webhook`)
**Request Body (`WebhookAlertRequest`):**
```json
{
  "channel": "slack",
  "event_type": "integrity_violation",
  "candidate_name": "John Doe",
  "message": "Candidate switched tabs 3 times during technical evaluation."
}
```

**Response Body (`NotificationResponse`):**
```json
{
  "status": "sent",
  "delivery_id": "slack_webhook_success"
}
```

---

## 📅 Shaylaja's Notification Agent Implementation Checklist

- [ ] **Day 1: Setup & Mock Endpoint**
  - Create `main.py` in `backend/agents/notification/`.
  - Expose API endpoints on port `8085` returning mock responses.
- [ ] **Day 2: Template engine & SMTP**
  - Set up Jinja2 templates directory and compile connection pools for email APIs.
- [ ] **Day 3: Redis queue**
  - Configure Redis client to pull background mailing requests.
- [ ] **Day 4: Webhook integrations**
  - Implement Slack/Discord channel payload push tools.
