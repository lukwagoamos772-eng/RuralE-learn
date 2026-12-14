# Authentication
Local accounts only (no external identity providers). Passwords use Django's PBKDF2 hashing and validators. Login accepts email or username; 5 failures lock the account for 15 minutes; auth endpoints are throttled (10/min).

Tokens: JWT access (30 min) + refresh (7 days, rotated and blacklisted). `js/core/api.js` refreshes silently on 401 and forces login if refresh fails. Logout blacklists the refresh token and ends the session. Password change revokes all sessions. Password reset uses Django's time-limited token (1 h) and never reveals whether an email exists. Email verification link is valid 3 days; set `REQUIRE_EMAIL_VERIFICATION=true` to enforce. Without SMTP, links are printed to the server console.
