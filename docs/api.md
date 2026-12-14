# API
Base `/api/v1/`. Interactive docs: `/api/docs/`; schema: `/api/schema/`. Errors always use `{"success": false, "message": "...", "errors": {field: [..]}}`. Lists are paginated (`count,next,previous,results`), support `?search=`, `?ordering=` and per-resource filters.

Main resources: `auth/*`, `users`, `parent-links`, `students`, `teachers`, `parents`, `parents/children/<id>/overview/`, `subjects`, `classes`, `timetable`, `courses` (+`content`, `enroll`, `publish`...), `modules`, `chapters`, `lessons` (+`complete`, `progress`), `resources` (upload), `assignments` (+`submit`), `submissions` (+`grade`, `return`), `quizzes` (+`start`, `questions`), `questions`, `attempts` (+`submit`, `review`), `attendance/sessions`, `attendance/mine`, `library`, `announcements`, `messages`, `notifications`, `forum/*`, `certificates`, `certificates/verify/<id>/` (public), `gamification/me|leaderboard`, `ai/status|ask|history`, `transcripts/<resource>/`, `classroom`, `analytics/dashboard|public-stats`, `reports/<kind>/?export=csv|pdf|html`, `system/settings|public|health|backups`, `audit-logs`.

Also: `search/?q=` (global search, permission-scoped; anonymous users only see published courses).
