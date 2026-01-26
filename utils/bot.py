import os
import importlib
import json
from pathlib import Path

script_dir = Path(__file__).parent.resolve()

def get_provider():
    provider_name = os.environ.get("PROVIDER")
    if not provider_name:
        raise ValueError("PROVIDER environment variable is not set")
    module = importlib.import_module(f"utils.provider.{provider_name.lower()}")
    return module

def get_choice(prompt):
    provider = get_provider()
    model = os.environ.get("PROVIDER_MODEL")
    config = {} # { "reasoning_effort": "high" }
    with open(script_dir / "../src/schema.json", "r", encoding="utf-8") as f:
        schema = json.load(f)
    response = provider.answer(
        model=model,
        config=config,
        prompt=prompt,
        format={
            "type": "json_schema", 
            "json_schema": {
                "name": "schema",
                "strict": True,
                "schema": schema
            }
        }
    )
    return json.loads(response.choices[0].message.content)['choices']

def get_post(prompt):
    provider = get_provider()
    model = os.environ.get("PROVIDER_MODEL")
    config = {} # { "reasoning_effort": "high" }
    response = provider.answer(
        model=model,
        config=config,
        prompt=prompt
    )
    return response.choices[0].message.content
