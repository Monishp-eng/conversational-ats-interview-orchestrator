# ✉️ Shaylaja — Email & Notifications Agent

## 📋 Responsibilities
You own the outbound email communications layer of the platform. You ensure candidates receive session details and recruiters get detailed report cards in their inbox.

1. **Candidate Lifecycle Emails**: Send automated transactional emails (e.g. thank you for applying, interview confirmation, session links) via SMTP or Resend API.
2. **Recruiter Jinja2 Scorecards**: Render detailed HTML templates summarizing candidate scores (screening, tech, behavior) and send them to the recruiter's email.
3. **Email Queue Caching**: Utilize background tasks to handle email deliveries asynchronously, preventing candidate timeouts.

## 🛠️ Tech Stack
* **Framework**: FastAPI (Python 3.11)
* **Libraries**: `Jinja2` (email templates), `emails` / `resend` (transactional APIs)
* **Ports**: Notification Agent runs on `8085`

---

## 🔌 API Endpoint Checklist
* [ ] `POST /api/v1/notify/email` – Send structured candidate or recruiter email.

---

## 📅 Your Weekly Milestones

- [ ] **Day 1: Setup & Mock Alerts**
  - Create a FastAPI service in `backend/agents/notification/`.
  - Expose `/notify/email` returning a mock success payload.
- [ ] **Day 2: Jinja2 Email Templating**
  - Design HTML templates for candidate invitations and recruiter scorecards.
  - Implement a basic SMTP connector (or Resend SDK integration).
- [ ] **Day 3: Async Queueing**
  - Implement background task mailing so email deliveries don't block API requests.
- [ ] **Day 4: Integration with Decision Agent**
  - Hook into Santhosh's Decision Agent (`http://localhost:8090`) to automate scorecard emailing upon candidate completion.
