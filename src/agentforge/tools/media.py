"""Image generation through the OpenAI images api."""

import base64
import hashlib
import os
from pathlib import Path

from langchain_core.tools import BaseTool, tool

from agentforge.tools.http import ToolHttp, get_key, safe

SIZES = {"1024x1024", "1792x1024", "1024x1792"}


def dalle_image_tool(
    api_key: str | None = None,
    http: ToolHttp | None = None,
    model: str = "dall-e-3",
    out_dir: str | Path = "generated_images",
    base_url: str | None = None,
) -> BaseTool:
    client = http or ToolHttp(timeout=90, max_bytes=20_000_000)
    root = (base_url or os.environ.get("OPENAI_BASE_URL") or "https://api.openai.com/v1").rstrip("/")

    @tool
    @safe
    def generate_image(prompt: str, size: str = "1024x1024") -> str:
        """Generate an image from a text description and return its url or the file it was saved to."""
        key = get_key("OPENAI_API_KEY", api_key)
        chosen = size if size in SIZES else "1024x1024"
        data = client.json(
            "POST",
            f"{root}/images/generations",
            headers={"Authorization": f"Bearer {key}"},
            json={"model": model, "prompt": prompt[:4000], "n": 1, "size": chosen},
        )
        item = (data.get("data") or [{}])[0]
        if item.get("url"):
            return (
                f"image url: {item['url']}\n(links from the api expire after a short time, download it if you need it)"
            )
        if item.get("b64_json"):
            folder = Path(out_dir)
            folder.mkdir(parents=True, exist_ok=True)
            path = folder / f"image_{hashlib.sha1(prompt.encode()).hexdigest()[:8]}.png"
            path.write_bytes(base64.b64decode(item["b64_json"]))
            return f"image saved to {path}"
        return "the api returned no image"

    return generate_image
