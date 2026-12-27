# call-project

## College AI Call Desk (demo)

Run `python app.py` (Python 3, nothing to install), then open `http://127.0.0.1:8000/` or `/dashboard.html` for the visual dashboard. The JSON dashboard endpoint remains at `/dashboard`.

To try the scripted API demo, run `python demo.py` in another terminal while the server is running.

From the visual dashboard you can add a demo student, create and start a task, respond to simulated calls, and resolve staff follow-ups.

- Calls are simulated; replies are keyword rules.
- No login yet. Use made-up data only; never enter real student or parent information.
- The SQLite database is local/ephemeral by default and is not configured for persistent hosted storage.
- Next: login, telephony provider, speech to text, AI model, calling hours, retries.

### Deploying on Render

Create a Render Web Service connected to this GitHub repository. Use `python -m compileall .` as the build command and `python app.py` as the start command. Set the environment variable `HOST` to `0.0.0.0`; Render supplies `PORT`. After deployment, open the service's primary URL for the visual dashboard.
