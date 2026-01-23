import os
from cerebras.cloud.sdk import Cerebras

client = Cerebras(api_key=os.environ.get("PROVIDER_API_KEY"))

def answer(model, config, prompt, format=None):
    params = {
        "model": model,
        "messages": [
            {
                "role": "user",
                "content": prompt,
            }
        ],
        "reasoning_format": "parsed",
        **config
    }
    if format:
        params["response_format"] = format

    return client.chat.completions.create(**params)
