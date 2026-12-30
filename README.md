# Instagram Agent

A local Python terminal application for Instagram messaging workflows. This is **not a hosted dashboard or web service**: it runs on a computer with Chrome and uses a local browser profile.

## Terminal UI

The app uses an interactive terminal interface rather than a web dashboard. Its visual style follows the supplied reference: a dark terminal, bold neon-red Instagram Agent heading and borders, a live status/log panel, a right-side initialization checklist, and a compact monitoring/status bar. The screenshot below is the supplied terminal UI reference, including its package/setup output and initialization checklist.

![Instagram Agent terminal UI reference](assets/terminal-ui-reference.jpg)

## First-run state

The checked-in profile, product, client-record, chat-history, and media folders have been cleaned. New users start with generic empty templates. Runtime conversations, client records, browser sessions, API keys, and business settings are local and must not be committed.

## Requirements

- Windows 10/11 recommended (the original workflow is designed around a desktop Chrome session)
- Python 3.11 or newer
- Google Chrome
- A Gemini API key supplied through the `GEMINI_API_KEY` environment variable

## Install and launch (PowerShell)

```powershell
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
$env:GEMINI_API_KEY = "YOUR_OWN_KEY"
python .\main.py
```

On macOS/Linux, use `python3 -m venv .venv`, activate the environment with `source .venv/bin/activate`, install `requirements.txt`, export `GEMINI_API_KEY`, then run `python main.py`. Browser automation may require platform-specific adjustments.

On first run, the agent creates local application folders and prompts for setup. Sign in to Instagram only in the local Chrome window you control. Do not put an Instagram password, session cookie, or Chrome profile in this repository. Do not turn on automated replies until you have reviewed the behavior and platform rules.

## Local data and privacy

- `instagram_bot_agent/2_Business_Profile/` and `3_Product_List/` are blank templates.
- Chat records and client logs are generated at runtime under `instagram_bot_agent/`; they are ignored by Git.
- Chrome profile and `.env` files must stay local.
- Never commit API keys, Instagram session cookies, client information, conversation logs, or personal business/profile details.

## Important security note

This project originally contained API credentials in source files. They have been removed from the cleaned repository version. If those credentials are real or were ever active, revoke them in the provider console and create a fresh key; do not reuse the old ones.
