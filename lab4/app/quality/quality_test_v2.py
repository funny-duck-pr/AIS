import json
from openai import OpenAI

client = OpenAI(
    base_url="http://localhost:11434/v1",
    api_key="local",
    timeout=180
)

models = [
    "qwen2.5:1.5b-instruct-q8_0",
    "qwen2.5:1.5b-instruct-q4_K_M"
]

materials = [
    "У Python тип int використовується для цілих чисел.",
    "HTML-тег h1 позначає заголовок першого рівня.",
    "Метод HTTP GET використовується для отримання ресурсів.",
    "Команда git commit зберігає підготовлені зміни в репозиторії.",
    "Оперативна пам'ять RAM зберігає дані, необхідні під час роботи програм."
]

system_prompt = """
Create exactly ONE multiple-choice question in Ukrainian
based strictly on the provided learning material.

Return only a JSON object with this structure:
{
  "question": "Яка команда Git показує стан робочої директорії?",
  "answer": "git status",
  "distractors": ["git push", "git merge", "git clone"]
}

The answer must be factually correct.
Distractors must be incorrect and different.
Do not copy the example question.
"""

results = []

for model in models:
    for material in materials:
        try:
            response = client.chat.completions.create(
                model=model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": material}
                ],
                temperature=0.1,
                max_tokens=256,
                response_format={"type": "json_object"}
            )

            answer = response.choices[0].message.content

            results.append({
                "model": model,
                "material": material,
                "response": answer
            })

            print(model, material, "\n", answer, "\n")

        except Exception as e:
            results.append({
                "model": model,
                "material": material,
                "error": str(e)
            })

        with open("quality_results_v2.json", "w",
                  encoding="utf-8") as file:
            json.dump(
                results,
                file,
                ensure_ascii=False,
                indent=2
            )