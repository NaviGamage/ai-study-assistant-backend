import google.generativeai as genai
import json
import logging
import re
from config.settings import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()

# Initialize Gemini with API key
genai.configure(api_key=settings.gemini_api_key)

# Using gemini-1.5-flash: free tier, fast, perfect for this app
model = genai.GenerativeModel("gemini-1.5-flash")


def summarize_text(text: str) -> tuple[str, list[str]]:
    """
    Summarize lecture notes and extract key points.
    Returns: (summary_paragraph, key_points_list)
    """
    prompt = f"""You are a helpful study assistant. Analyze these lecture notes and provide:

1. A clear summary paragraph (3-4 sentences) explaining the main topic
2. Exactly 6-8 key points that students MUST remember

Format your response EXACTLY like this (keep the markers):
SUMMARY:
[Your summary paragraph here]

KEY_POINTS:
- [Point 1]
- [Point 2]
- [Point 3]
- [Point 4]
- [Point 5]
- [Point 6]

Keep language simple and clear. If notes are in Sinhala, respond in Sinhala. If English, respond in English.

LECTURE NOTES:
{text}
"""

    try:
        response = model.generate_content(prompt)
        raw = response.text

        # Parse summary section
        summary_match = re.search(r"SUMMARY:\s*(.+?)(?=KEY_POINTS:)", raw, re.DOTALL)
        summary = summary_match.group(1).strip() if summary_match else raw[:500]

        # Parse key points section
        kp_match = re.search(r"KEY_POINTS:\s*(.+)", raw, re.DOTALL)
        key_points = []
        if kp_match:
            lines = kp_match.group(1).strip().split("\n")
            key_points = [
                line.lstrip("- •*").strip()
                for line in lines
                if line.strip() and line.strip() not in ["-", "•", "*"]
            ]

        logger.info(f"✅ Summary generated: {len(summary)} chars, {len(key_points)} key points")
        return summary, key_points

    except Exception as e:
        logger.error(f"Summarization failed: {e}")
        raise RuntimeError(f"Failed to generate summary: {str(e)}")


def generate_quiz(text: str, num_questions: int = 5) -> list[dict]:
    """
    Generate MCQ quiz questions from lecture notes.
    Returns list of question dictionaries.
    """
    prompt = f"""You are a quiz generator. Create exactly {num_questions} multiple choice questions from these lecture notes.

CRITICAL: Respond with ONLY valid JSON. No explanation, no markdown, no backticks.

JSON format:
[
  {{
    "id": 1,
    "question": "Question text here?",
    "options": ["A) First option", "B) Second option", "C) Third option", "D) Fourth option"],
    "correct": "A",
    "explanation": "Brief explanation why this answer is correct"
  }}
]

Rules:
- Questions must be based ONLY on the provided notes
- Each question must have exactly 4 options (A, B, C, D)
- "correct" field must be exactly one of: "A", "B", "C", or "D"
- Mix easy and hard questions
- If notes are in Sinhala, write questions in Sinhala

LECTURE NOTES:
{text[:6000]}
"""

    try:
        response = model.generate_content(prompt)
        raw = response.text.strip()

        # Clean up any markdown fences Gemini might add
        raw = re.sub(r"```json\s*", "", raw)
        raw = re.sub(r"```\s*", "", raw)
        raw = raw.strip()

        questions = json.loads(raw)

        # Validate and clean structure
        validated = []
        for i, q in enumerate(questions[:num_questions]):
            if all(k in q for k in ["question", "options", "correct", "explanation"]):
                q["id"] = i + 1
                validated.append(q)

        if not validated:
            raise ValueError("No valid questions were generated")

        logger.info(f"✅ Quiz generated: {len(validated)} questions")
        return validated

    except json.JSONDecodeError as e:
        logger.error(f"Quiz JSON parse failed: {e}\nRaw: {raw[:200]}")
        raise RuntimeError("Failed to parse quiz JSON. Please retry.")
    except Exception as e:
        logger.error(f"Quiz generation failed: {e}")
        raise RuntimeError(f"Failed to generate quiz: {str(e)}")


def chat_with_notes(
    pdf_text: str,
    history: list[dict],
    user_message: str
) -> str:
    """
    Answer student questions based on PDF notes context.
    history: [{"role": "user"|"assistant", "content": "..."}]
    """

    # System instruction as first message
    system_prompt = f"""You are a helpful AI study assistant. Answer questions based ONLY on the provided lecture notes below.

Rules:
- Answer only from the notes. If the answer is not in the notes, say "This information is not covered in these notes."
- Keep answers concise and clear
- If asked to explain, give examples from the notes
- Never make up information not in the notes
- Match the language of the question (Sinhala or English)

=== LECTURE NOTES ===
{pdf_text[:10000]}
=== END OF NOTES ===
"""

    # Build conversation history for Gemini
    chat_history = []

    # Add system context as first exchange
    chat_history.append({
        "role": "user",
        "parts": [system_prompt]
    })
    chat_history.append({
        "role": "model",
        "parts": ["Understood! I'm ready to answer questions about these lecture notes. What would you like to know?"]
    })

    # Add previous conversation (last 10 messages only for context limit)
    for msg in history[-10:]:
        role = "user" if msg["role"] == "user" else "model"
        chat_history.append({
            "role": role,
            "parts": [msg["content"]]
        })

    try:
        chat = model.start_chat(history=chat_history)
        response = chat.send_message(user_message)

        answer = response.text.strip()
        logger.info(f"✅ Chat response generated: {len(answer)} chars")
        return answer

    except Exception as e:
        logger.error(f"Chat failed: {e}")
        raise RuntimeError(f"Failed to generate chat response: {str(e)}")