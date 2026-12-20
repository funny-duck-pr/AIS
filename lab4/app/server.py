"""Локальний HTTP-сервер QuizLab. Python 3.10+; зовнішні пакети не потрібні."""
import json
import re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from socket import timeout
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parent
MODEL = "qwen2.5:1.5b-instruct-q4_K_M"
API = "http://127.0.0.1:11434/v1/chat/completions"
SYSTEM = """You are a quiz generator. Use ONLY the supplied learning fact.
Create ONE short Ukrainian question with ONE correct answer.
The answer must be a short exact phrase copied from the supplied fact.
Create three plausible, distinct, incorrect alternatives of the same kind.
Return a JSON object with exactly these keys:
question (string), answer (string), distractors (array of three strings).
Do not use placeholders, explanations, or Markdown. Never copy an unrelated question.
If given a difficulty preference, follow it without inventing additional facts."""


def norm(text):
    return re.sub(r"\s+", " ", text).strip().casefold()


def validate_question(data, source):
    if not isinstance(data, dict):
        raise ValueError("Очікувався об'єкт JSON.")
    question = data.get("question")
    answer = data.get("answer")
    options = data.get("distractors")
    if not isinstance(question, str) or not isinstance(answer, str):
        raise ValueError("Відсутнє питання або правильна відповідь.")
    if (not question.strip() or not answer.strip() or len(question) > 240
            or len(answer) > 150 or not question.strip().endswith("?")):
        raise ValueError("Некоректне або надто довге питання чи відповідь.")
    if not isinstance(options, list) or len(options) != 3 or not all(
        isinstance(x, str) and x.strip() and len(x) <= 150 for x in options
    ):
        raise ValueError("Потрібні три окремі неправильні варіанти.")
    values = [answer.strip(), *[x.strip() for x in options]]
    if len(set(map(norm, values))) != 4:
        raise ValueError("Варіанти відповіді повторюються.")
    if any(re.fullmatch(r"(?:варіант|option|answer|відповідь)\s*\d+", norm(x)) for x in values):
        raise ValueError("Модель повернула заповнювачі замість відповідей.")
    if norm(answer) not in norm(source):
        raise ValueError("Правильна відповідь не зустрічається в навчальному матеріалі.")
    return {"question": question.strip(), "answer": answer.strip(),
            "distractors": values[1:], "source": source}


def call_model(source, difficulty, previous_error=None):
    prompt = ("Learning fact:\n" + source
              + "\nDifficulty: " + difficulty
              + "\nCreate exactly one Ukrainian question based on this fact.")
    if previous_error:
        prompt += ("\nPrevious output was invalid. Follow the requested format. "
                   "The correct answer MUST be copied verbatim from the learning fact, "
                   "and the four answers must be distinct.")
    body = {
        "model": MODEL, "messages": [
            {"role": "system", "content": SYSTEM},
            {"role": "user", "content": prompt}
        ],
        "temperature": 0.2,
        "max_tokens": 256,
        "stream": False,
        "response_format": {"type": "json_object"}
    }
    request = Request(API, data=json.dumps(body).encode("utf-8"),
                      headers={"Content-Type": "application/json", "Authorization": "Bearer local"})
    try:
        with urlopen(request, timeout=90) as res:
            output = json.load(res)
    except HTTPError as exc:
        raise RuntimeError(f"Ollama повернула HTTP {exc.code}. Перевірте, чи завантажена модель {MODEL}.") from exc
    except (TimeoutError, timeout) as exc:
        raise RuntimeError("Модель не відповіла за 90 секунд. Спробуйте коротший матеріал.") from exc
    except URLError as exc:
        raise RuntimeError("Не вдалося підключитися до Ollama. Запустіть Ollama і повторіть спробу.") from exc

    try:
        content = output["choices"][0]["message"]["content"]
        return validate_question(json.loads(content), source)
    except (KeyError, IndexError, TypeError, json.JSONDecodeError) as exc:
        raise ValueError("Модель повернула некоректний JSON.") from exc


def generate_question(source, difficulty):
    error = None
    for _ in range(2):
        try:
            return call_model(source, difficulty, error)
        except ValueError as exc:
            error = str(exc)
    raise ValueError(f"Не вдалося отримати коректне питання після двох спроб. {error}")


class Handler(BaseHTTPRequestHandler):
    def send_json(self, status, payload):
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        routes = {
            "/": ("index.html", "text/html"),
            "/style.css": ("style.css", "text/css"),
            "/script.js": ("script.js", "text/javascript"),
        }
        if self.path not in routes:
            self.send_error(404)
            return
        filename, content_type = routes[self.path]
        data = (ROOT / filename).read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", content_type + "; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_POST(self):
        if self.path != "/api/question":
            self.send_json(404, {"error": "Невідомий маршрут."})
            return
        if self.headers.get("Origin") not in (None, "http://127.0.0.1:8000", "http://localhost:8000"):
            self.send_json(403, {"error": "Дозволені тільки локальні запити."})
            return
        try:
            if self.headers.get_content_type() != "application/json":
                raise ValueError("Потрібен JSON-запит.")
            size = int(self.headers.get("Content-Length", "0"))
            if not 0 < size <= 10000:
                raise ValueError("Некоректний розмір запиту.")
            data = json.loads(self.rfile.read(size))
            source = data.get("source", "")
            difficulty = data.get("difficulty", "basic")
            if not isinstance(source, str) or not 10 <= len(source.strip()) <= 500:
                raise ValueError("Один факт має містити від 10 до 500 символів.")
            if difficulty not in ("basic", "medium"):
                raise ValueError("Невідомий рівень складності.")
        except (ValueError, TypeError, AttributeError) as exc:
            self.send_json(400, {"error": str(exc)})
            return
        try:
            self.send_json(200, generate_question(source.strip(), difficulty))
        except ValueError as exc:
            self.send_json(422, {"error": str(exc)})
        except RuntimeError as exc:
            self.send_json(503, {"error": str(exc)})


if __name__ == "__main__":
    server = ThreadingHTTPServer(("127.0.0.1", 8000), Handler)
    print("QuizLab: http://127.0.0.1:8000")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nСервер зупинено.")
    finally:
        server.server_close()
