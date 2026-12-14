# Architecture
Browser -> Django (ASGI) -> DRF -> app modules -> database/media. Channels handles `/ws/classroom/<id>/`.

## Module responsibilities
users (identity, roles, lockout, JWT, parent links) · academics (subjects, classes, timetable) · courses (content, enrollment, lesson progress, completion service) · assessments (assignments, quizzes, auto-grading) · community (announcements, messages, notifications, forum) · library · attendance · certificates (PDF + verification) · gamification (points/badges/leaderboard) · audit · system (settings, backups, health) · ai_assistant (retrieval + Ollama, transcripts) · classroom (signalling) · reports (dashboards, exports).

## Frontend design decision
The original brief lists ~150 separate HTML files. To avoid duplicating shell code, this build uses one authenticated shell (`app.html`) with a router (`js/core/router.js`) and per-role page modules; public pages and auth pages are separate HTML files. URLs are still clean (`/student/dashboard/`). The server returns the shell only for the matching role.

## Request flow
Login sets a Django session (for page routing and media tags) and returns JWT tokens (for API calls). API calls send `Authorization: Bearer`. Private media (`/files/...`) uses the session cookie because `<video>` cannot send headers.

## Real time
Notifications/messages poll (fallback by design). The classroom uses WebSockets for signalling; media is peer-to-peer.

## Background work
Video transcription runs on a daemon thread (status QUEUED/PROCESSING/COMPLETED/FAILED). Replace with Celery if long queues are needed.
