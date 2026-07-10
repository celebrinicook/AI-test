import litellm
import asyncio

async def call_model(prompt: str, model_name: str = "deepseek/deepseek-chat"):
    """
    想换通义？model_name = "qwen/qwen-max"
    想换本地 Ollama？model_name = "ollama/llama3"
    """
    response = await litellm.acompletion(  # acompletion = 异步版本
        model=model_name,
        messages=[{"role": "user", "content": prompt}],
        temperature=0.1,
        # 仍然支持 response_format！
        response_format={"type": "json_object"}  
    )
    return response.choices[0].message.content

# 使用
content = asyncio.run(call_model("1+1等于几？", "groq/llama3-70b"))
print(content)