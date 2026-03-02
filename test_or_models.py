"""List free OpenRouter models."""
import requests

r = requests.get("https://openrouter.ai/api/v1/models", headers={
    "Authorization": "Bearer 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"
})
data = r.json()
free = [m for m in data.get("data", []) if ":free" in m.get("id", "")]
for m in free[:25]:
    mid = m["id"]
    ctx = m.get("context_length", "?")
    print(f"  {mid:60s} ctx={ctx}")
print(f"\nTotal free models: {len(free)}")
