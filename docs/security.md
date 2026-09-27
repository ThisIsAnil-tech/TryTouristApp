# Security

- Secrets only through environment variables.
- Admin authorization server-side.
- Normal users act on identities derived from access-token `sub`.
- Device ownership checked server-side.
- MongoDB operator keys (`$`, `.`) rejected from dynamic documents.
- Login/signup/SOS rate limits use Redis.
- Passwords use Argon2.
- Access/refresh JWT types are distinct.
- Refresh sessions are revocable.
- Security headers and restrictive CORS are enabled.
