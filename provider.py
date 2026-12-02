import os
import aiohttp

class ProviderError(Exception):
    pass

class LikeProvider:
    """Connect only an API you own or are explicitly authorized to use.
    Expected response: {"success": true, "likes_added": 5, "nickname": "Player"}
    """
    def __init__(self):
        self.base_url = os.getenv("LIKE_API_URL", "").strip().rstrip("/")
        self.api_key = os.getenv("LIKE_API_KEY", "").strip()

    @property
    def configured(self):
        return bool(self.base_url)

    async def send_likes(self, region, uid):
        if not self.configured:
            raise ProviderError("Like API is not configured.")
        headers = {"Accept": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        timeout = aiohttp.ClientTimeout(total=15)
        try:
            async with aiohttp.ClientSession(timeout=timeout) as session:
                async with session.get(
                    f"{self.base_url}/likes",
                    params={"region": region, "uid": uid},
                    headers=headers
                ) as response:
                    if response.status != 200:
                        raise ProviderError(f"Provider returned HTTP {response.status}.")
                    data = await response.json(content_type=None)
        except (aiohttp.ClientError, TimeoutError):
            raise ProviderError("Could not reach provider or request timed out.")
        if not isinstance(data, dict) or data.get("success") is not True:
            raise ProviderError("Provider did not confirm a successful request.")
        return data
