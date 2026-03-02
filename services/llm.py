"""
LLM service for candidate scoring - uses OpenRouter API
"""
import os
import json
import re
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Get LLM provider preference (default: openrouter)
LLM_PROVIDER = os.getenv("LLM_PROVIDER", "openrouter").lower()
OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY")
OPENROUTER_BASE_URL = os.getenv("OPENROUTER_BASE_URL", "https://openrouter.ai/api/v1")
OPENROUTER_MODEL = os.getenv("OPENROUTER_MODEL", "meta-llama/llama-3.1-8b-instruct:free")

# Initialize OpenRouter client (OpenAI-compatible API)
openrouter_client = None

if OPENROUTER_API_KEY:
    try:
        from openai import OpenAI
        openrouter_client = OpenAI(
            api_key=OPENROUTER_API_KEY,
            base_url=OPENROUTER_BASE_URL
        )
        import logging
        logger = logging.getLogger(__name__)
        logger.info(f"OpenRouter client initialized, model: {OPENROUTER_MODEL}")
    except ImportError:
        raise ValueError("OpenAI package not found. Install with: pip install openai")
    except Exception as e:
        import logging
        logger = logging.getLogger(__name__)
        logger.error(f"Failed to initialize OpenRouter: {e}")
        raise

if not openrouter_client:
    raise ValueError(
        "OpenRouter client not initialized. Set OPENROUTER_API_KEY in .env file. "
        "Get API key from: https://openrouter.ai/keys"
    )


def parse_llm_json(text: str) -> dict:
    """
    Parse JSON from LLM response with robust extraction.
    
    Tries in order:
    a) If text contains ```...```, take inside the first fenced block and parse JSON.
    b) Else find first '{' and last '}' and parse substring.
    c) Else regex search for a JSON object with pattern matching curly braces
    
    If still fails, return fallback dict with zeros and include raw_response.
    
    Args:
        text: Text that may contain JSON
        
    Returns:
        Parsed JSON dictionary (always contains: ai_thinking, practical_experience, 
        communication, total, hot_candidate, explanations, summary)
    """
    original_text = text
    text = text.strip()
    
    # Strategy a: Extract from markdown code fences
    if "```" in text:
        # Find first ``` and last ```
        start_fence = text.find("```")
        if start_fence != -1:
            # Skip past ``` and any language identifier (like "json")
            after_start = text[start_fence + 3:].strip()
            # Remove language identifier if present
            if after_start.startswith("json"):
                after_start = after_start[4:].strip()
            elif after_start.startswith("JSON"):
                after_start = after_start[4:].strip()
            
            # Find closing ```
            end_fence = after_start.find("```")
            if end_fence != -1:
                text = after_start[:end_fence].strip()
            else:
                # No closing fence, use rest of text
                text = after_start
    
    # Strategy b: Find first '{' and last '}'
    first_brace = text.find('{')
    last_brace = text.rfind('}')
    
    if first_brace != -1 and last_brace != -1 and last_brace > first_brace:
        json_str = text[first_brace:last_brace + 1]
    else:
        # Strategy c: Regex search for JSON object
        json_match = re.search(r'\{[\s\S]*\}', text)  # Using raw string, \ is literal
        if json_match:
            json_str = json_match.group(0)
        else:
            # All strategies failed - return fallback
            return {
                "ai_thinking": 0,
                "practical_experience": 0,
                "communication": 0,
                "total": 0.0,
                "hot_candidate": False,
                "explanations": {
                    "ai_thinking": "",
                    "practical_experience": "",
                    "communication": ""
                },
                "summary": "JSON parsing failed",
                "raw_response": original_text[:1000]
            }
    
    # Repair common JSON issues
    # Remove trailing commas
    json_str = re.sub(r',(\s*[}\]])', r'\1', json_str)
    # Fix smart quotes
    json_str = json_str.replace('"', '"').replace('"', '"')
    json_str = json_str.replace(''', "'").replace(''', "'")
    # Remove control characters
    json_str = ''.join(char for char in json_str if ord(char) >= 32 or char in '\n\r\t')
    
    # Try parsing
    try:
        parsed = json.loads(json_str)
        # Ensure all required keys exist
        return {
            "ai_thinking": int(parsed.get("ai_thinking", 0)),
            "practical_experience": int(parsed.get("practical_experience", 0)),
            "communication": int(parsed.get("communication", 0)),
            "total": float(parsed.get("total", 0.0)),
            "hot_candidate": bool(parsed.get("hot_candidate", False)),
            "explanations": parsed.get("explanations", {
                "ai_thinking": "",
                "practical_experience": "",
                "communication": ""
            }),
            "summary": str(parsed.get("summary", "")),
            "raw_response": original_text[:1000]
        }
    except (json.JSONDecodeError, ValueError, TypeError) as e:
        # Parsing failed - return fallback
        import logging
        logger = logging.getLogger(__name__)
        logger.error(f"JSON parsing failed: {e}. Text: {original_text[:500]}")
        
        return {
            "ai_thinking": 0,
            "practical_experience": 0,
            "communication": 0,
            "total": 0.0,
            "hot_candidate": False,
            "explanations": {
                "ai_thinking": "",
                "practical_experience": "",
                "communication": ""
            },
            "summary": "JSON parsing failed",
            "raw_response": original_text[:1000]
        }


def extract_json(text: str) -> dict:
    """Alias for parse_llm_json for backward compatibility"""
    return parse_llm_json(text)


def _extract_json_from_text(text: str) -> dict:
    """
    Extract JSON object from text with robust parsing and repair.
    
    Strategy:
    1. Find first '{' and last '}' to extract JSON substring
    2. Remove markdown code blocks
    3. Repair common JSON issues (trailing commas, quotes)
    4. Return safe fallback if all parsing fails
    
    Args:
        text: Text that may contain JSON
        
    Returns:
        Parsed JSON dictionary (or safe fallback)
    """
    original_text = text
    text = text.strip()
    
    # Remove markdown code blocks if present (handle various formats)
    # Case 1: ```json ... ``` (with newlines or without)
    if "```json" in text:
        # Find the start and end of the code block
        start_marker = text.find("```json")
        if start_marker != -1:
            # Skip past ```json and any whitespace/newline
            text = text[start_marker + 7:].strip()
            # Find closing ```
            end_marker = text.find("```")
            if end_marker != -1:
                text = text[:end_marker].strip()
    # Case 2: ``` ... ``` (generic code block)
    elif "```" in text:
        start_marker = text.find("```")
        if start_marker != -1:
            text = text[start_marker + 3:].strip()
            end_marker = text.find("```")
            if end_marker != -1:
                text = text[:end_marker].strip()
    # Case 3: "json" ... or ""json" ... (double quotes - sometimes LLM returns this)
    # Check anywhere in text, not just first 20 chars
    if '"json"' in text or '""json"' in text:
        # Find the position of "json" marker
        json_marker_pos = text.find('"json"')
        if json_marker_pos == -1:
            json_marker_pos = text.find('""json"')
            if json_marker_pos != -1:
                # Skip past ""json" (7 chars)
                text = text[json_marker_pos + 7:].strip()
            else:
                # Try to find just "json" without quotes
                json_marker_pos = text.find('json')
                if json_marker_pos != -1:
                    text = text[json_marker_pos + 4:].strip()
        else:
            # Skip past "json" (6 chars)
            text = text[json_marker_pos + 6:].strip()
        
        # Remove any leading colons, quotes, whitespace
        text = text.lstrip(':').lstrip('"').lstrip("'").strip()
        
        # If text ends with quotes, find the last } before them
        if text.endswith('"') or text.endswith('""'):
            last_brace = text.rfind('}')
            if last_brace > 0:
                text = text[:last_brace + 1]
    
    text = text.strip()
    
    # Find first '{' and last '}' to extract JSON substring
    first_brace = text.find('{')
    last_brace = text.rfind('}')
    
    if first_brace == -1 or last_brace == -1 or last_brace <= first_brace:
        # Try to find JSON in original text (maybe it's wrapped differently)
        first_brace_orig = original_text.find('{')
        last_brace_orig = original_text.rfind('}')
        if first_brace_orig != -1 and last_brace_orig != -1 and last_brace_orig > first_brace_orig:
            # Extract JSON from original text directly
            text = original_text[first_brace_orig:last_brace_orig + 1]
            first_brace = 0
            last_brace = len(text) - 1
        else:
            # No valid JSON structure found - return fallback
            import logging
            logger = logging.getLogger(__name__)
            logger.error(f"No JSON object found in response. Original: {original_text[:500]}")
            
            return {
                "ai_thinking": 0,
                "practical_experience": 0,
                "communication": 0,
                "total": 0.0,
                "hot_candidate": False,
                "explanations": {
                    "ai_thinking": "",
                    "practical_experience": "",
                    "communication": ""
                },
                "summary": "No JSON object found in response",
                "raw_response": original_text[:1000]  # Store first 1000 chars for debugging
            }
    
    json_str = text[first_brace:last_brace + 1]
    
    # Repair common JSON issues
    # 1. Remove trailing commas before closing braces/brackets
    json_str = re.sub(r',(\s*[}\]])', r'\1', json_str)
    
    # 2. Ensure all quotes are standard " (replace smart quotes)
    json_str = json_str.replace('"', '"').replace('"', '"')
    json_str = json_str.replace(''', "'").replace(''', "'")
    
    # 3. Remove any control characters that might break JSON
    json_str = ''.join(char for char in json_str if ord(char) >= 32 or char in '\n\r\t')
    
    # Try parsing
    try:
        return json.loads(json_str)
    except json.JSONDecodeError:
        # Try additional repairs
        # Remove multiple trailing commas
        json_str = re.sub(r',+(\s*[}\]])', r'\1', json_str)
        
        # Try to fix unclosed strings
        json_str = re.sub(r':\s*"([^"]*)$', r': "\1"', json_str, flags=re.MULTILINE)
        
        try:
            return json.loads(json_str)
        except json.JSONDecodeError:
            # Last resort: could not parse - return fallback dict
            import logging
            logger = logging.getLogger(__name__)
            logger.error(f"Could not parse JSON after repairs. Original: {original_text[:500]}")
            
            return {
                "ai_thinking": 0,
                "practical_experience": 0,
                "communication": 0,
                "total": 0.0,
                "hot_candidate": False,
                "explanations": {
                    "ai_thinking": "",
                    "practical_experience": "",
                    "communication": ""
                },
                "summary": "JSON parsing failed",
                "raw_response": original_text[:1000]  # Store first 1000 chars for debugging
            }


def _score_with_openrouter(answers_text: str, prompt: str) -> tuple[dict, str]:
    """Score using OpenRouter API (OpenAI-compatible)
    
    Returns:
        Tuple of (parsed_dict, raw_response_text)
    """
    import logging
    logger = logging.getLogger(__name__)
    logger.info(f"Calling OpenRouter API with model: {OPENROUTER_MODEL}")
    
    response = openrouter_client.chat.completions.create(
        model=OPENROUTER_MODEL,
        messages=[
            {
                "role": "system",
                "content": "Ты опытный HR-специалист, специализирующийся на найме AI/ML инженеров. Оценивай строго и объективно. Всегда возвращай только валидный JSON."
            },
            {
                "role": "user",
                "content": prompt
            }
        ],
        temperature=0.3,
        max_tokens=2000,
        response_format={"type": "json_object"}
    )
    
    raw_response_text = response.choices[0].message.content.strip()
    parsed = parse_llm_json(raw_response_text)
    return parsed, raw_response_text


def score_candidate(answers_text: str) -> dict:
    """
    Score candidate based on their answers using OpenRouter AI
    
    Args:
        answers_text: Formatted text with questions and answers
        
    Returns:
        Dictionary with scoring results:
        - ai_thinking (int 0-10)
        - practical_experience (int 0-10)
        - communication (int 0-10)
        - total (float 0-10, average rounded to 1 decimal)
        - hot_candidate (bool: total>=8.5 AND ai_thinking>=8 AND practical_experience>=7)
        - explanations: dict with ai_thinking, practical_experience, communication (2-4 sentences each)
        - summary (1-3 sentences)
    """
    prompt = f"""Проанализируй ответы кандидата на вопросы HR-скрининга и оцени их по следующим критериям:

{answers_text}

КРИТИЧЕСКИ ВАЖНО: 
- Верни ТОЛЬКО валидный JSON объект
- НЕ используй markdown блоки (```json или ```)
- НЕ оборачивай ответ в кавычки
- НЕ добавляй дополнительный текст или комментарии
- Только чистый JSON, начинающийся с {{ и заканчивающийся }}

Структура JSON (строго соблюдай формат):
{{
  "ai_thinking": <целое число 0-10>,
  "practical_experience": <целое число 0-10>,
  "communication": <целое число 0-10>,
  "total": <число с 1 знаком после запятой>,
  "hot_candidate": <true или false>,
  "explanations": {{
    "ai_thinking": "<2-4 предложения>",
    "practical_experience": "<2-4 предложения>",
    "communication": "<2-4 предложения>"
  }},
  "summary": "<1-3 предложения>"
}}

Правила:
- Все числа должны быть числами, не строками
- Все строки в кавычках
- hot_candidate: true если total>=8.5 AND ai_thinking>=8 AND practical_experience>=7, иначе false
- total = среднее арифметическое (ai_thinking + practical_experience + communication) / 3, округлить до 1 знака

КРИТИЧЕСКИ ВАЖНО:
- Верни ТОЛЬКО валидный JSON объект
- НЕ используй markdown блоки (```json или ```)
- НЕ оборачивай ответ в кавычки
- НЕ добавляй дополнительный текст или комментарии
- JSON должен начинаться с {{ и заканчиваться }}
- Все числа должны быть числами, не строками"""

    # Use only OpenRouter
    providers_to_try = []
    import logging
    logger = logging.getLogger(__name__)
    
    # Add OpenRouter first (if configured)
    if openrouter_client:
        providers_to_try.append(("openrouter", _score_with_openrouter))
        logger.info(f"Using OpenRouter as primary provider, model: {OPENROUTER_MODEL}")
        print(f"Using provider: openrouter (model: {OPENROUTER_MODEL})")
    
    
    if not providers_to_try:
        raise ValueError("No LLM provider available")
    
    last_error = None
    
    for provider_name, score_func in providers_to_try:
        try:
            import logging
            logger = logging.getLogger(__name__)
            logger.info(f"Trying provider: {provider_name}")
            
            # Call scoring function - returns (parsed_dict, raw_response_text)
            result, raw_response_text = score_func(answers_text, prompt)
            
            logger.info(f"Successfully got response from {provider_name}")
            
            # Check if result is a fallback (all scores are 0 and summary indicates error)
            is_fallback = (
                result.get("ai_thinking", 0) == 0 and
                result.get("practical_experience", 0) == 0 and
                result.get("communication", 0) == 0 and
                ("parsing" in result.get("summary", "").lower() or 
                 "json" in result.get("summary", "").lower() or
                 "error" in result.get("summary", "").lower())
            )
            
            if is_fallback:
                # This is a fallback from parsing error - treat as error
                return {
                    "ai_thinking": 0,
                    "practical_experience": 0,
                    "communication": 0,
                    "total": 0.0,
                    "hot_candidate": False,
                    "explanations": {
                        "ai_thinking": "",
                        "practical_experience": "",
                        "communication": ""
                    },
                    "summary": result.get("summary", "JSON parsing failed"),
                    "has_error": True,
                    "error": result.get("summary", "JSON parsing failed")
                }
            
            # Validate and normalize the result
            ai_thinking = int(result.get("ai_thinking", 0))
            practical_experience = int(result.get("practical_experience", 0))
            communication = int(result.get("communication", 0))
            
            # Ensure scores are in valid range
            ai_thinking = max(0, min(10, ai_thinking))
            practical_experience = max(0, min(10, practical_experience))
            communication = max(0, min(10, communication))
            
            # Calculate total as average, rounded to 1 decimal
            total = round((ai_thinking + practical_experience + communication) / 3.0, 1)
            
            # Determine hot_candidate
            hot_candidate = (
                total >= 8.5 and
                ai_thinking >= 8 and
                practical_experience >= 7
            )
            
            # Build final result
            final_result = {
                "ai_thinking": ai_thinking,
                "practical_experience": practical_experience,
                "communication": communication,
                "total": total,
                "hot_candidate": hot_candidate,
                "explanations": {
                    "ai_thinking": result.get("explanations", {}).get("ai_thinking", ""),
                    "practical_experience": result.get("explanations", {}).get("practical_experience", ""),
                    "communication": result.get("explanations", {}).get("communication", "")
                },
                "summary": result.get("summary", ""),
                "provider": provider_name
                # Note: raw_response is not included here - bot.py will set it to "completed" or "failed"
            }
            
            return final_result
            
        except ValueError as e:
            # JSON parsing error - return safe fallback
            last_error = e
            import logging
            logger = logging.getLogger(__name__)
            logger.error(f"{provider_name} JSON parsing failed: {e}")
            
            # Get error text
            raw_err_text = str(e)
            
            # Log the raw response for debugging
            logger.error(f"Raw response that failed to parse (first 500 chars): {raw_err_text[:500]}")
            
            return {
                "ai_thinking": 0,
                "practical_experience": 0,
                "communication": 0,
                "total": 0.0,
                "hot_candidate": False,
                "explanations": {
                    "ai_thinking": "",
                    "practical_experience": "",
                    "communication": ""
                },
                "summary": f"LLM parsing error: {str(e)[:100]}",
                "raw_response": raw_err_text[:5000],  # Limit to 5000 chars for Sheets
                "has_error": True,
                "error": str(e)
            }
        except Exception as e:
            last_error = e
            import logging
            logger = logging.getLogger(__name__)
            error_str = str(e)
            
            # If quota exceeded (429), try next provider immediately
            if "429" in error_str or "RESOURCE_EXHAUSTED" in error_str or "quota" in error_str.lower() or "insufficient_quota" in error_str.lower():
                logger.warning(f"{provider_name} quota exceeded: {e}, trying next provider...")
                print(f"⚠️  {provider_name} quota exceeded, trying next provider...")
                
                # Extract retry delay from error if available
                import re
                retry_match = re.search(r'retry in ([\d.]+)s', error_str, re.IGNORECASE)
                if retry_match:
                    retry_seconds = float(retry_match.group(1))
                    logger.info(f"Need to wait {retry_seconds:.1f} seconds before retrying {provider_name}")
                    print(f"💡 Подождите {retry_seconds:.0f} секунд перед повторной попыткой для {provider_name}")
            else:
                logger.warning(f"{provider_name} failed: {e}, trying next provider...")
                print(f"⚠️  {provider_name} failed: {str(e)[:100]}..., trying next provider...")
            continue
    
    # All providers failed
    error_str = str(last_error) if last_error else "Unknown error"
    error_message = "Ошибка при оценке ответов"
    
    # Log the full error for debugging
    import logging
    logger = logging.getLogger(__name__)
    logger.error(f"All LLM providers failed. Last error: {error_str}")
    
    # Check for specific error types
    if "429" in error_str or "quota" in error_str.lower() or "insufficient_quota" in error_str.lower():
        error_message = (
            "❌ Превышен лимит использования AI API.\n\n"
            "Возможные причины:\n"
            "• Закончился баланс на аккаунте\n"
            "• Превышен месячный лимит использования\n\n"
            "Что делать:\n"
            "1. Проверьте баланс на OpenRouter: https://openrouter.ai/activity\n"
            "2. Пополните баланс или подождите обновления квоты\n\n"
            "Ваши ответы сохранены. Администратор свяжется с вами позже."
        )
    elif "401" in error_str or "unauthorized" in error_str.lower() or "invalid_api_key" in error_str.lower():
        error_message = "❌ Неверный API ключ. Обратитесь к администратору."
    elif "404" in error_str or "not found" in error_str.lower() or "No endpoints found" in error_str:
        error_message = (
            "❌ Модель не найдена.\n\n"
            "Проверьте:\n"
            "1. Правильность OPENROUTER_MODEL в .env\n"
            "2. Доступность модели для вашего API ключа\n"
            f"3. Текущее значение OPENROUTER_MODEL: {OPENROUTER_MODEL}\n"
            "4. Список доступных моделей: https://openrouter.ai/models\n\n"
            "Ваши ответы сохранены."
        )
    elif "rate_limit" in error_str.lower():
        error_message = "⏳ Превышен лимит запросов. Пожалуйста, подождите немного и попробуйте позже."
    else:
        error_message = f"❌ Ошибка при оценке: {error_str[:200]}\n\nВаши ответы сохранены."
    
    # Return error result with raw_response
    return {
        "ai_thinking": 0,
        "practical_experience": 0,
        "communication": 0,
        "total": 0.0,
        "hot_candidate": False,
        "explanations": {
            "ai_thinking": "",
            "practical_experience": "",
            "communication": ""
        },
        "summary": error_message,
        "error": error_str,
        "has_error": True
        # Note: raw_response is not included here - bot.py will set it to "failed"
    }
