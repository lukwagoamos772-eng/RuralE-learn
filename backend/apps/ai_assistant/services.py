"""Local AI study companion (Ollama) with permission-aware retrieval, plus optional Whisper transcription."""
import importlib
import json
import logging
import re
import threading
import urllib.error
import urllib.request
from importlib.util import find_spec

from django.conf import settings

logger = logging.getLogger(__name__)
UNAVAILABLE = "Local AI Study Companion is currently unavailable."
STOPWORDS = set("a an the is are was were of to in on and or for with what how why when who which does do did it this that be as at by from can you me my".split())


# ---------------------------------------------------------------- retrieval
def tokenize(text: str) -> list[str]:
    return [t for t in re.findall(r"[a-z0-9]+", text.lower()) if t not in STOPWORDS and len(t) > 1]


def chunk(text: str, size: int = 900) -> list[str]:
    parts, current = [], ""
    for para in re.split(r"\n\s*\n|(?<=[.!?])\s+", text):
        if len(current) + len(para) > size and current:
            parts.append(current.strip())
            current = ""
        current += para + " "
    if current.strip():
        parts.append(current.strip())
    return parts


def course_chunks(course):
    """Only approved, published course material. Never touches grades, users or other tables."""
    from apps.courses.models import Lesson, LessonResource

    for lesson in Lesson.objects.filter(module__course=course, is_published=True):
        for part in chunk(lesson.body):
            yield f"Lesson: {lesson.title}", part
    for res in LessonResource.objects.filter(lesson__module__course=course, lesson__is_published=True).select_related("lesson").prefetch_related("transcript"):
        for part in chunk(res.extracted_text):
            yield f"Document: {res.title}", part
        transcript = getattr(res, "transcript", None)
        if transcript and transcript.status == "COMPLETED":
            for part in chunk(transcript.text):
                yield f"Transcript: {res.title}", part


def retrieve(course, question: str, k: int = 4):
    q = set(tokenize(question))
    scored = []
    for source, text in course_chunks(course):
        words = tokenize(text)
        score = sum(1 for w in words if w in q)
        if score:
            scored.append((score / (len(words) ** 0.5 + 1), source, text))
    scored.sort(key=lambda r: r[0], reverse=True)
    return [(s, t) for _, s, t in scored[:k]]


def extract_pdf_text(field_file, limit: int = 200_000) -> str:
    try:
        from pypdf import PdfReader

        field_file.open("rb")
        reader = PdfReader(field_file)
        text = "\n\n".join((page.extract_text() or "") for page in reader.pages)
        field_file.close()
        return text[:limit]
    except Exception:  # noqa: BLE001 - extraction is best effort
        logger.warning("PDF text extraction failed", exc_info=True)
        return ""


# ---------------------------------------------------------------- Ollama
def _model() -> str:
    from apps.system.services import get_setting

    return get_setting("ai_model") or settings.OLLAMA_MODEL


def ollama_status() -> dict:
    try:
        with urllib.request.urlopen(f"{settings.OLLAMA_URL}/api/tags", timeout=2) as resp:
            models = [m["name"] for m in json.load(resp).get("models", [])]
        return {"available": True, "model": _model(), "installed_models": models, "url": settings.OLLAMA_URL}
    except Exception:  # noqa: BLE001
        return {"available": False, "model": _model(), "installed_models": [], "url": settings.OLLAMA_URL}


class AIUnavailable(Exception):
    pass


def ask_ollama(question: str, passages) -> str:
    context = "\n\n".join(f"[{src}]\n{text}" for src, text in passages)
    prompt = ("You are a patient study companion. Answer ONLY using the course material below. If the answer is not in the material, say you "
            "could not find it in this course. Never discuss other students, grades or personal data.\n\n"
            f"COURSE MATERIAL:\n{context}\n\nQUESTION: {question}\n\nANSWER:")
    body = json.dumps({"model": _model(), "prompt": prompt, "stream": False}).encode()
    req = urllib.request.Request(f"{settings.OLLAMA_URL}/api/generate", data=body, headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=120) as resp:
            return json.load(resp)["response"].strip()
    except (urllib.error.URLError, TimeoutError, KeyError, ValueError, OSError) as exc:
        raise AIUnavailable(str(exc)) from exc


def ask_ollama_openai(messages: list[dict], *, json_mode: bool = False, temperature: float = 0.4) -> str:
    """Call Ollama's free local OpenAI-compatible /v1/chat/completions endpoint (no external key required)."""
    base = settings.OLLAMA_URL.rstrip("/")
    model = _model()
    payload = {"model": model, "messages": messages, "temperature": temperature, "stream": False}
    if json_mode:
        payload["response_format"] = {"type": "json_object"}
    req = urllib.request.Request(
        f"{base}/v1/chat/completions",
        data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json", "Authorization": "Bearer ollama"},
    )
    try:
        with urllib.request.urlopen(req, timeout=120) as resp:
            data = json.load(resp)
        return str(data["choices"][0]["message"]["content"]).strip()
    except urllib.error.HTTPError as exc:
        if exc.code != 404:
            raise AIUnavailable(str(exc)) from exc
        # Fallback for older Ollama servers without /v1/chat/completions
        prompt = "\n\n".join(f"{m['role'].upper()}: {m['content']}" for m in messages)
        gen_payload = {"model": model, "prompt": prompt, "stream": False}
        if json_mode:
            gen_payload["format"] = "json"
        gen_req = urllib.request.Request(f"{base}/api/generate", data=json.dumps(gen_payload).encode(), headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(gen_req, timeout=120) as resp:
                return str(json.load(resp)["response"]).strip()
        except (urllib.error.URLError, TimeoutError, KeyError, ValueError, OSError) as gexc:
            raise AIUnavailable(str(gexc)) from gexc
    except (urllib.error.URLError, TimeoutError, KeyError, IndexError, ValueError, TypeError, OSError) as exc:
        raise AIUnavailable(str(exc)) from exc


def _extract_json_blob(raw: str):
    text = raw.strip()
    fence = re.search(r"```(?:json)?\s*([\s\S]*?)```", text, re.IGNORECASE)
    if fence:
        text = fence.group(1).strip()
    try:
        return json.loads(text)
    except ValueError:
        for open_ch, close_ch in (("{", "}"), ("[", "]")):
            start, end = text.find(open_ch), text.rfind(close_ch)
            if start != -1 and end > start:
                try:
                    return json.loads(text[start : end + 1])
                except ValueError:
                    pass
    return None


def _normalize_quiz_items(raw: str) -> list[dict]:
    parsed = _extract_json_blob(raw)
    if isinstance(parsed, dict):
        items = parsed.get("questions") or parsed.get("quiz") or parsed.get("items") or []
    elif isinstance(parsed, list):
        items = parsed
    else:
        return []
    if not isinstance(items, list):
        return []

    out = []
    seen_texts = set()
    for item in items:
        if not isinstance(item, dict):
            continue
        text = re.sub(r"\s+", " ", str(item.get("text") or item.get("question") or "").strip())
        if len(text) < 8 or text.casefold() in seen_texts:
            continue
        qtype = str(item.get("qtype") or item.get("type") or "MCQ").strip().upper()
        if qtype in ("TRUE_FALSE", "TRUE/FALSE", "TF", "BOOLEAN"):
            qtype = "TF"
        else:
            qtype = "MCQ"
        explanation = re.sub(r"\s+", " ", str(item.get("explanation") or "").strip())[:500]
        raw_ans = str(item.get("correct_answer") or item.get("answer") or "").strip()

        if qtype == "TF":
            ans = raw_ans.casefold()
            if ans not in ("true", "false"):
                continue
            out.append({"text": text[:600], "qtype": "TF", "options": ["True", "False"], "correct_answer": ans, "explanation": explanation})
            seen_texts.add(text.casefold())
            continue

        raw_opts = item.get("options") or item.get("choices") or []
        if not isinstance(raw_opts, list):
            continue
        options = []
        for opt in raw_opts:
            cleaned = re.sub(r"\s+", " ", str(opt).strip())
            if cleaned and cleaned not in options:
                options.append(cleaned[:250])
        if len(options) < 2:
            continue
        options = options[:4]

        matched = None
        for opt in options:
            if opt.casefold() == raw_ans.casefold():
                matched = opt
                break
        if matched is None:
            # Handle models returning "A"/"B"/"C"/"D" or "1".."4" or "A) ..."
            letter_match = re.match(r"^([A-Da-d1-4])(?:[).:\s]|$)", raw_ans)
            if letter_match:
                ch = letter_match.group(1).upper()
                idx = "ABCD".find(ch) if ch in "ABCD" else int(ch) - 1
                if 0 <= idx < len(options):
                    matched = options[idx]
        if matched is None:
            continue

        out.append({"text": text[:600], "qtype": "MCQ", "options": options, "correct_answer": matched, "explanation": explanation})
        seen_texts.add(text.casefold())
        if len(out) == 5:
            break
    return out


def generate_daily_quiz_questions(course=None, department: str = "", academic_year: str = "", seed_hint: str = "") -> tuple[list[dict], str]:
    """Generate 5 daily quiz challenge questions via Ollama's free OpenAI-compatible API."""
    context_parts = []
    if course is not None:
        for src, part in course_chunks(course):
            context_parts.append(f"[{src}]\n{part[:700]}")
            if len(context_parts) >= 5:
                break
    context = "\n\n".join(context_parts)
    course_label = course.title if course is not None else "General Studies"
    dept_label = department or (course.subject.name if course and course.subject else "General")
    year_label = academic_year or "Current Year"

    sys_msg = (
        "You are an expert school educator creating a Daily 5-Question Quiz Challenge. "
        "Return ONLY valid JSON matching: "
        "{\"questions\":[{\"text\":\"...\",\"qtype\":\"MCQ\",\"options\":[\"...\",\"...\",\"...\",\"...\"],\"correct_answer\":\"...\",\"explanation\":\"...\"}]}. "
        "Every question must be accurate, clear, and appropriate for the specified course, department, and academic year. "
        "For MCQ, provide 4 distinct options and set correct_answer to the exact text of one option. "
        "For TF, set options to [\"True\",\"False\"] and correct_answer to \"true\" or \"false\"."
    )
    user_msg = (
        f"Create exactly 5 unique daily challenge questions.\n"
        f"Course: {course_label}\n"
        f"Department / Subject: {dept_label}\n"
        f"Academic Year / Level: {year_label}\n"
        + (f"Challenge Date: {seed_hint}\n" if seed_hint else "")
        + (f"\nCourse Material Context:\n{context}\n" if context else "\nNo lesson text attached; use standard curriculum knowledge for this course, department, and year.\n")
        + "\nReturn ONLY the JSON object with a \"questions\" array of 5 items."
    )

    questions = []
    for attempt in range(2):
        raw = ask_ollama_openai(
            [{"role": "system", "content": sys_msg}, {"role": "user", "content": user_msg}],
            json_mode=True,
            temperature=0.35 if attempt == 0 else 0.2,
        )
        questions = _normalize_quiz_items(raw)
        if len(questions) >= 5:
            break

    if len(questions) < 5 and course is not None:
        from django.db.models import Q

        from apps.assessments.models import Question

        seen = {q["text"].casefold() for q in questions}
        existing = Question.objects.filter(qtype__in=["MCQ", "TF"]).filter(
            Q(quiz__course=course) | Q(bank_course=course)
        ).order_by("?")[:10]
        for q in existing:
            if q.text.strip().casefold() in seen:
                continue
            opts = ["True", "False"] if q.qtype == "TF" else [str(o) for o in (q.options or [])]
            if q.qtype == "MCQ" and (len(opts) < 2 or q.correct_answer not in opts):
                continue
            questions.append({
                "text": q.text.strip(),
                "qtype": q.qtype,
                "options": opts,
                "correct_answer": q.correct_answer.lower() if q.qtype == "TF" else q.correct_answer,
                "explanation": q.explanation or "",
            })
            seen.add(q.text.strip().casefold())
            if len(questions) == 5:
                break

    if not questions:
        raise AIUnavailable("Local AI could not produce valid quiz questions right now. Please try again.")

    for idx, q in enumerate(questions[:5], 1):
        q["id"] = idx
    return questions[:5], _model()


# ---------------------------------------------------------------- transcription
def transcription_available() -> bool:
    from apps.system.services import get_setting

    return bool(get_setting("transcription_enabled")) and find_spec("faster_whisper") is not None


def queue_transcription(resource):
    from .models import Transcript

    transcript, _ = Transcript.objects.update_or_create(resource=resource, defaults={"status": Transcript.Status.QUEUED, "error": "", "text": "", "segments": []})
    threading.Thread(target=_run_transcription, args=(resource.pk,), daemon=True, name=f"transcribe-{resource.pk}").start()
    return transcript


def _run_transcription(resource_id: int) -> None:
    from django.db import close_old_connections

    from apps.courses.models import LessonResource
    from apps.system.services import get_setting

    from .models import Transcript

    close_old_connections()
    transcript = Transcript.objects.get(resource_id=resource_id)
    transcript.status = Transcript.Status.PROCESSING
    transcript.save(update_fields=["status", "updated_at"])
    try:
        WhisperModel = importlib.import_module("faster_whisper").WhisperModel

        resource = LessonResource.objects.get(pk=resource_id)
        model = WhisperModel(get_setting("whisper_model"), device="cpu", compute_type="int8")
        segments, info = model.transcribe(resource.file.path)
        rows = [{"start": round(s.start, 2), "end": round(s.end, 2), "text": s.text.strip()} for s in segments]
        transcript.segments, transcript.text, transcript.language = rows, " ".join(r["text"] for r in rows), info.language
        transcript.status = Transcript.Status.COMPLETED
    except Exception as exc:  # noqa: BLE001
        logger.exception("Transcription failed")
        transcript.status, transcript.error = Transcript.Status.FAILED, str(exc)[:290]
    transcript.save()
    close_old_connections()
