# SONMEX AI — Community Edition

Multi-user AI web app built with FastAPI, PostgreSQL and TokenRouter. Includes email/password and Google sign-in, per-user chat history, image input and an admin dashboard.

## Quick start
1. Copy `backend/.env.example` to `backend/.env` and configure the secrets.
2. Create root `.env` with `DB_PASSWORD`.
3. Set `TOKENROUTER_API_KEY`, `JWT_SECRET`, `ADMIN_EMAIL`, and `ADMIN_PASSWORD` in `backend/.env`.
4. Run `docker compose up -d --build`.
5. Open `http://localhost:8000`.

See the production checklist below before exposing this MVP publicly. Never commit `.env` files or API keys.

## Production checklist
- Use HTTPS and strong unique secrets.
- Configure PostgreSQL backups.
- Add email verification, password reset, monitoring and distributed rate limiting before public scale.
- Vision requires a model that supports image input.
- Email addresses are not verified by this MVP.
