# Installation
See README "First run". Windows scripts live in `scripts/`. Requirements: Python 3.12+. Internet is only needed to download packages during installation.

Local LAN: run `scripts\start_local.bat`; it prints the IPv4 address. Allow Python through Windows Firewall on private networks. Students open `http://SERVER-IP:8000`.

Optional features: `pip install -r backend/requirements/optional.txt` (faster-whisper, storages, PyInstaller). Install Ollama from ollama.com and run `ollama pull llama3.2:1b` for the AI companion.
