import os

import httpx
from dotenv import load_dotenv

load_dotenv()  # reads backend/.env

response = httpx.post(
    os.environ["AZURE_OPENAI_ENDPOINT"],
    headers={"api-key": os.environ["AZURE_OPENAI_API_KEY"]},
    json={
        "model": os.environ["AZURE_OPENAI_MODEL"],
        "input": "Say hello in one short sentence.",
        "reasoning": {"effort": "low"},
        "max_output_tokens": 500,
        "store": False,
    },
    timeout=60,
)

print(response.status_code)
print(response.text)
