uv init
uv sync
uv run uvicorn main:app --reload

sudo nginx -t
sudo systemctl restart nginx