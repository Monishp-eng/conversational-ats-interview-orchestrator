# ✉️ Shaylaja — Email, Notifications & Alerts Agent

## 📋 Responsibilities
You own the outbound communications layer of the platform. You ensure candidates receive prompt updates and recruiters get detailed report cards in their inbox.

1. **Candidate Lifecycle Emails**: Send automated transactional emails (e.g. thank you for applying, interview confirmation, session links) via SMTP or Resend API.
2. **Recruiter PDF Scorecards**: Render beautiful HTML templates (via Jinja2) summarizing candidate scores (screening, tech, behavior) and send them as PDF email attachments.
3. **Real-time Slack/Discord Alerts**: Post system telemetry updates (e.g. "Candidate started interview", "Candidate flagged for tab-switch violations") to Slack/Discord webhooks.
4. **Email Queue Caching**: Utilize Redis queues to handle email deliveries asynchronously, preventing candidate timeouts.

## 🛠️ Tech Stack
* **Framework**: FastAPI (Python 3.11)
* **Libraries**: `Jinja2` (email templates), `emails` / `resend` (transactional APIs), `redis` (task queuing)
* **Ports**: Notification Agent runs on `8085`

---

## 🔌 API Endpoint Checklist
* [ ] `POST /api/v1/notify/email` – Send structured candidate or recruiter email.
* [ ] `POST /api/v1/notify/webhook` – Trigger system alert Webhook (Slack/Discord).

---

## 📅 Your Weekly Milestones

- [ ] **Day 1: Setup & Mock Alerts**
  - Create a FastAPI service in `backend/agents/notification/`.
  - Expose `/notify/email` and `/notify/webhook` returning mock success payloads.
- [ ] **Day 2: Jinja2 Email Templating**
  - Design HTML templates for candidate invitations and recruiter scorecards.
  - Implement a basic SMTP connector (or Resend SDK integration).
- [ ] **Day 3: Async Queueing via Redis**
  - Implement a simple background task queue using Redis.
  - Offload email sending tasks to background runners so they don't block gateway requests.
- [ ] **Day 4: Slack/Discord Webhooks**
  - Write alerts integration to push formatted notifications to Slack/Discord channels whenever a candidate completes an interview or triggers integrity alerts.
- [ ] **Day 5: Integration with Decision Agent**
  - Hook into Santhosh's Decision Agent (`http://localhost:8090`) to automate scorecard emailing upon candidate completion.
