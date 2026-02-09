import httpx
from typing import Optional

ARTIC_API_BASE = "https://api.artic.edu/api/v1/artworks"

async def validate_artwork_exists(artwork_id: int) -> bool:
    async with httpx.AsyncClient() as client:
        try:
            response = await client.get(f"{ARTIC_API_BASE}/{artwork_id}", timeout=10.0)
            return response.status_code == 200
        except Exception:
            return False

async def get_artwork_title(artwork_id: int) -> Optional[str]:
    async with httpx.AsyncClient() as client:
        try:
            response = await client.get(f"{ARTIC_API_BASE}/{artwork_id}", timeout=10.0)
            if response.status_code == 200:
                data = response.json()
                return data.get("data", {}).get("title", "Unknown")
            return None
        except Exception:
            return None
