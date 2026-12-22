# 4-Round Number Guessing Championship

C logic: `game.c` compiled to a shared library and used by the Python Flask web server. Each registered player participates in four synchronized rounds. Each round lasts 50 seconds, divided into five 10-second windows. The server accepts at most one guess per player per window; missed windows expire. A correct guess ends that player's round. All players share one secret per round; a fresh secret is chosen for each round.

## Setup (Linux or macOS with GCC)
1. Install Python 3 and GCC.
2. `python3 -m pip install -r requirements.txt`
3. Set a strong password: `export ADMIN_KEY='your-strong-private-password'`
4. `python3 app.py`
5. Players register at `http://YOUR-LAN-IP:5000/` **before** Round 1. Use the same Wi-Fi, or deploy to a public Python host for remote access.
6. Project `http://YOUR-LAN-IP:5000/board`. Open Host controls and start Round 1. It begins after a five-second countdown.
7. After 50 seconds, the leaderboard appears. Click Start next round for Round 2, then Round 3, then Round 4. After Round 4 click Finalize championship.

## Scoring
Correct on attempts 1–5: 100, 80, 60, 40, 20 points. Otherwise closest guess earns `max(0, 10 - distance)` points. A missed chance is worth nothing. Overall score is the sum of four rounds. Ties are ordered by current round score, then alphabetically.

## Deployment and limitations
Requires Python/Flask, GCC, and SQLite persistent storage. Configure `ADMIN_KEY` and `DB_PATH`; for a simple single-instance deployment use `gunicorn -w 1 -b 0.0.0.0:$PORT app:app`. The host must allow GCC and persistent disk. This is a classroom demonstration, not anti-cheat-hardened: no verified student identities, names can be impersonated, and the server uses one instance only. Use HTTPS if exposed publicly. Host controls should be operated privately, not with the password visible on the projector. The game cannot be reset from the UI once Round 1 begins; for a fresh tournament, stop the app and remove the championship database file.
