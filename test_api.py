import anthropic

client = anthropic.Anthropic(
    api_key="os.getenv("ANTHROPIC_API_KEY")"
)

try:
    response = client.messages.create(
        model="claude-sonnet-4-5-20250929",
        max_tokens=50,
        messages=[{"role": "user", "content": "Say hello"}]
    )

    print("SUCCESS:")
    print(response.content)

except Exception as e:
    print("ERROR:")
    print(e)