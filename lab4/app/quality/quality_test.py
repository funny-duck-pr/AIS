import json
import time
import subprocess
from openai import OpenAI

client = OpenAI(
    base_url="http://localhost:11434/v1",
    api_key="local",
    timeout=180
)

MODELS = [
    "qwen2.5:1.5b-instruct-q8_0",
    "qwen2.5:1.5b-instruct-q4_K_M"
]

PROMPTS = [
    "Створи 2 тестові питання про типи даних у Python.",
    "Створи 2 тестові питання про основи HTML.",
    "Створи 2 тестові питання про CSS-селектори.",
    "Створи 2 тестові питання про масиви в JavaScript.",
    "Створи 2 тестові питання про SQL-запити SELECT.",
    "Створи 2 тестові питання про методи HTTP.",
    "Створи 2 тестові питання про систему контролю версій Git.",
    "Створи 2 тестові питання про оперативну пам'ять комп'ютера.",
    "Створи 3 тестові питання про двійкову систему числення.",
    "Створи 3 тестові питання за конспектом: "
    "TCP забезпечує надійну передачу даних. "
    "UDP не гарантує доставку пакетів. "
    "HTTP використовується для обміну даними у вебі."
]

SYSTEM_PROMPT = """
Ти генератор навчальних тестів.
Створюй питання українською мовою.
Кожне питання повинно мати чотири різні варіанти
відповіді, з яких лише один правильний.
Повертай тільки JSON у такому форматі:
{
  "questions": [
    {
      "question": "Текст питання",
      "options": ["Варіант 1", "Варіант 2", "Варіант 3", "Варіант 4"],
      "correctIndex": 0
    }
  ]
}
correctIndex — індекс правильної відповіді від 0 до 3.
"""

results = []

for model in MODELS:
    print(f"\nМодель: {model}")

    for i, prompt in enumerate(PROMPTS, 1):
        start = time.perf_counter()

        try:
            response = client.chat.completions.create(
                model=model,
                messages=[
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": prompt}
                ],
                temperature=0,
                max_tokens=600,
                response_format={"type": "json_object"}
            )

            answer = response.choices[0].message.content

            results.append({
                "model": model,
                "test": i,
                "prompt": prompt,
                "response": answer,
                "time_seconds": round(
                    time.perf_counter() - start, 2
                )
            })

            print(f"Тест {i}/10: готово")

        except Exception as e:
            results.append({
                "model": model,
                "test": i,
                "prompt": prompt,
                "error": str(e)
            })

            print(f"Тест {i}/10: помилка")

        with open("quality_results.json", "w",
                  encoding="utf-8") as file:
            json.dump(
                results, file,
                ensure_ascii=False, indent=2
            )

    subprocess.run(["ollama", "stop", model], check=False)

print("\nРезультати збережено у quality_results.json")