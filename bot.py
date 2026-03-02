"""
Telegram HR Screening Bot - Button-Driven UX

TESTING CHECKLIST:
□ /start shows onboarding screen with 3 buttons (Start, Help, Cancel)
□ Clicking "Начать" starts interview with Q1 and shows Skip/Finish/Help buttons
□ Typing answer immediately advances to next question
□ Clicking "Пропустить" immediately advances (stores SKIP)
□ Link question validates URL, shows error if invalid
□ Clicking "Завершить" saves aborted status to Sheets
□ After last question, shows scoring results
□ Hot candidates trigger admin notification
□ /stats and /top commands work for admins only
□ /chatid returns chat ID
"""

import asyncio
import os
import json
import logging
from urllib.parse import urlparse
from dotenv import load_dotenv
from aiogram import Bot, Dispatcher
from aiogram.filters import Command, StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton

from data.questions import SCREENING_QUESTIONS
from services.llm import score_candidate
from services.sheets import append_candidate_row, get_all_records, get_all_candidates

# Load environment variables
load_dotenv()

# Get environment variables
BOT_TOKEN = os.getenv("BOT_TOKEN")
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
ADMIN_CHAT_ID = os.getenv("ADMIN_CHAT_ID")
ADMIN_IDS = os.getenv("ADMIN_IDS", "").split(",") if os.getenv("ADMIN_IDS") else []
SHEET_ID = os.getenv("SHEET_ID")

# Combine ADMIN_CHAT_ID and ADMIN_IDS
if ADMIN_CHAT_ID:
    ADMIN_IDS.append(ADMIN_CHAT_ID)
ADMIN_IDS = [aid.strip() for aid in ADMIN_IDS if aid.strip()]

# Validate required environment variables
if not all([BOT_TOKEN, OPENAI_API_KEY, SHEET_ID]):
    raise ValueError("Missing required environment variables. Please check your .env file.")

# Setup logging
os.makedirs("logs", exist_ok=True)
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('logs/app.log', encoding='utf-8'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# Initialize bot and dispatcher with FSM storage
storage = MemoryStorage()
bot = Bot(token=BOT_TOKEN)
dp = Dispatcher(storage=storage)


# FSM States
class InterviewStates(StatesGroup):
    onboarding = State()
    waiting_for_answer = State()
    waiting_for_link = State()


# Link question index (question with id=4, index=3)
LINK_QUESTION_INDEX = 3


def is_valid_url(url: str) -> bool:
    """Validate if string is a valid HTTP/HTTPS URL"""
    try:
        result = urlparse(url)
        return all([result.scheme in ['http', 'https'], result.netloc])
    except Exception:
        return False


def is_admin(chat_id: int) -> bool:
    """Check if chat is admin chat - only ADMIN_CHAT_ID from .env"""
    if not ADMIN_CHAT_ID:
        return False
    # Must match exactly the admin chat ID (group/channel)
    return str(chat_id) == str(ADMIN_CHAT_ID)


# Keyboard builders
def get_onboarding_keyboard() -> InlineKeyboardMarkup:
    """Get onboarding screen keyboard"""
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="✅ Начать", callback_data="start_interview")],
        [
            InlineKeyboardButton(text="ℹ️ Как это работает", callback_data="show_help"),
            InlineKeyboardButton(text="❌ Отмена", callback_data="cancel")
        ]
    ])


def get_question_keyboard() -> InlineKeyboardMarkup:
    """Get keyboard for question screen (Skip/Finish/Help)"""
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="⏭ Пропустить", callback_data="skip_question"),
            InlineKeyboardButton(text="⛔ Завершить", callback_data="finish_interview")
        ],
        [InlineKeyboardButton(text="ℹ️ Помощь", callback_data="show_help")]
    ])




def get_back_keyboard() -> InlineKeyboardMarkup:
    """Get back button keyboard"""
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="⬅️ Назад", callback_data="back_to_onboarding")]
    ])


@dp.message(Command("start"))
async def cmd_start(message: Message, state: FSMContext):
    """Handle /start command - show onboarding screen"""
    try:
        await state.clear()
        await state.set_state(InterviewStates.onboarding)
        
        onboarding_text = (
            "👋 Привет! Я бот для скрининга AI-разработчиков.\n\n"
            "📋 Что это:\n"
            "Автоматизированный скрининг кандидатов с фокусом на AI/ML опыт.\n\n"
            "⏱ Сколько времени:\n"
            "5–7 минут на ответы на вопросы.\n\n"
            "📊 Что происходит с данными:\n"
            "• Ваши ответы анализируются AI (LLM)\n"
            "• Результаты сохраняются в Google Sheets\n"
            "• Вы получаете оценку по 3 критериям\n\n"
            "Готовы начать?"
        )
        
        await message.answer(onboarding_text, reply_markup=get_onboarding_keyboard())
        logger.info(f"Onboarding shown to user {message.from_user.id} (@{message.from_user.username})")
        
    except Exception as e:
        logger.error(f"Error in cmd_start: {e}", exc_info=True)
        await message.answer("Произошла ошибка. Попробуйте позже.")


@dp.callback_query(lambda c: c.data == "start_interview")
async def start_interview(callback: CallbackQuery, state: FSMContext):
    """Start interview - ask first question"""
    try:
        await callback.answer()
        await state.update_data(
            current_question_index=0,
            answers=[],
            current_answer=None
        )
        
        question = SCREENING_QUESTIONS[0]
        question_text = (
            f"Вопрос 1 из {len(SCREENING_QUESTIONS)}:\n\n"
            f"{question['question']}"
        )
        
        if 0 == LINK_QUESTION_INDEX:
            await state.set_state(InterviewStates.waiting_for_link)
        else:
            await state.set_state(InterviewStates.waiting_for_answer)
        
        await callback.message.edit_text(question_text, reply_markup=get_question_keyboard())
        logger.info(f"Interview started for user {callback.from_user.id}")
        
    except Exception as e:
        logger.error(f"Error starting interview: {e}", exc_info=True)
        await callback.message.answer("Ошибка при запуске собеседования.")


@dp.callback_query(lambda c: c.data == "show_help")
async def show_help(callback: CallbackQuery, state: FSMContext):
    """Show help information"""
    try:
        await callback.answer()
        
        current_state = await state.get_state()
        help_text = (
            "ℹ️ Как это работает:\n\n"
            "1. Отвечайте на вопросы по порядку\n"
            "2. Можно пропустить вопрос кнопкой 'Пропустить'\n"
            "3. После ответа нажмите 'Далее' для перехода\n"
            "4. Можно завершить в любой момент кнопкой 'Завершить'\n"
            "5. После всех вопросов получите оценку"
        )
        
        if current_state == InterviewStates.onboarding:
            keyboard = InlineKeyboardMarkup(inline_keyboard=[
                [InlineKeyboardButton(text="⬅️ Назад", callback_data="back_to_onboarding")]
            ])
            await callback.message.edit_text(help_text, reply_markup=keyboard)
        else:
            # Show help and return to current question
            await callback.message.answer(help_text)
            # Re-show current question
            data = await state.get_data()
            current_index = data.get("current_question_index", 0)
            question = SCREENING_QUESTIONS[current_index]
            question_text = (
                f"Вопрос {current_index + 1} из {len(SCREENING_QUESTIONS)}:\n\n"
                f"{question['question']}"
            )
            await callback.message.answer(question_text, reply_markup=get_question_keyboard())
        
    except Exception as e:
        logger.error(f"Error showing help: {e}", exc_info=True)


@dp.callback_query(lambda c: c.data == "back_to_onboarding")
async def back_to_onboarding(callback: CallbackQuery, state: FSMContext):
    """Return to onboarding screen"""
    try:
        await callback.answer()
        await state.set_state(InterviewStates.onboarding)
        
        onboarding_text = (
            "👋 Привет! Я бот для скрининга AI-разработчиков.\n\n"
            "📋 Что это:\n"
            "Автоматизированный скрининг кандидатов с фокусом на AI/ML опыт.\n\n"
            "⏱ Сколько времени:\n"
            "5–7 минут на ответы на вопросы.\n\n"
            "📊 Что происходит с данными:\n"
            "• Ваши ответы анализируются AI (LLM)\n"
            "• Результаты сохраняются в Google Sheets\n"
            "• Вы получаете оценку по 3 критериям\n\n"
            "Готовы начать?"
        )
        
        await callback.message.edit_text(onboarding_text, reply_markup=get_onboarding_keyboard())
        
    except Exception as e:
        logger.error(f"Error returning to onboarding: {e}", exc_info=True)


@dp.callback_query(lambda c: c.data == "cancel")
async def cancel_interview(callback: CallbackQuery, state: FSMContext):
    """Cancel interview"""
    try:
        await callback.answer()
        await state.clear()
        await callback.message.edit_text("Ок, отменено.")
        logger.info(f"Interview cancelled by user {callback.from_user.id}")
        
    except Exception as e:
        logger.error(f"Error cancelling interview: {e}", exc_info=True)


@dp.callback_query(lambda c: c.data == "skip_question")
async def skip_question(callback: CallbackQuery, state: FSMContext):
    """Skip current question"""
    try:
        await callback.answer()
        
        data = await state.get_data()
        current_index = data.get("current_question_index", 0)
        answers = data.get("answers", [])
        
        # Save skip answer
        question = SCREENING_QUESTIONS[current_index]
        answers.append({
            "question": question["question"],
            "answer": "SKIP"
        })
        
        # Move to next question
        next_index = current_index + 1
        
        if next_index < len(SCREENING_QUESTIONS):
            next_question = SCREENING_QUESTIONS[next_index]
            question_text = (
                f"Вопрос {next_index + 1} из {len(SCREENING_QUESTIONS)}:\n\n"
                f"{next_question['question']}"
            )
            
            await state.update_data(
                current_question_index=next_index,
                answers=answers,
                current_answer=None
            )
            
            if next_index == LINK_QUESTION_INDEX:
                await state.set_state(InterviewStates.waiting_for_link)
            else:
                await state.set_state(InterviewStates.waiting_for_answer)
            
            await callback.message.edit_text(question_text, reply_markup=get_question_keyboard())
            logger.info(f"User {callback.from_user.id} skipped question {current_index + 1}")
        else:
            # All questions answered
            await state.update_data(answers=answers)
            await process_interview_complete(callback.message, state, answers)
            
    except Exception as e:
        logger.error(f"Error skipping question: {e}", exc_info=True)




@dp.callback_query(lambda c: c.data == "finish_interview")
async def finish_interview(callback: CallbackQuery, state: FSMContext):
    """Finish interview early - save as aborted"""
    try:
        await callback.answer()
        
        data = await state.get_data()
        answers = data.get("answers", [])
        current_index = data.get("current_question_index", 0)
        
        # Format partial answers
        answers_text = "\n\n".join([
            f"Вопрос: {qa['question']}\nОтвет: {qa['answer']}"
            for qa in answers
        ]) if answers else "Собеседование прервано до начала."
        
        # Extract link if exists
        link = ""
        if len(answers) > LINK_QUESTION_INDEX:
            link = answers[LINK_QUESTION_INDEX].get("answer", "")
            if link == "SKIP":
                link = ""
        
        # Save to Sheets (aborted - no scores)
        sheet_payload = {
            "tg_user_id": str(callback.from_user.id),
            "tg_username": callback.from_user.username or "",
            "answers": answers_text,
            "link": link,
            "score_total": "",
            "score_ai_thinking": "",
            "score_practical_experience": "",
            "score_communication": "",
            "hot_candidate": False,
            "explanation": "Собеседование прервано пользователем",
            "raw_response": ""
        }
        
        try:
            await asyncio.to_thread(append_candidate_row, sheet_payload)
            logger.info(f"Aborted interview saved for user {callback.from_user.id}")
        except Exception as e:
            logger.error(f"Error saving aborted interview: {e}", exc_info=True)
        
        await callback.message.edit_text(
            "⛔ Собеседование завершено досрочно.\n\n"
            "Ваши частичные ответы сохранены."
        )
        
        await state.clear()
        
    except Exception as e:
        logger.error(f"Error finishing interview: {e}", exc_info=True)


@dp.message(StateFilter(InterviewStates.waiting_for_answer))
async def process_answer(message: Message, state: FSMContext):
    """Process candidate's answer for non-link questions and move to next"""
    try:
        user_answer = message.text.strip()
        
        data = await state.get_data()
        current_index = data.get("current_question_index", 0)
        answers = data.get("answers", [])
        
        # Save answer
        question = SCREENING_QUESTIONS[current_index]
        answers.append({
            "question": question["question"],
            "answer": user_answer
        })
        
        # Move to next question
        next_index = current_index + 1
        
        if next_index < len(SCREENING_QUESTIONS):
            next_question = SCREENING_QUESTIONS[next_index]
            question_text = (
                f"Вопрос {next_index + 1} из {len(SCREENING_QUESTIONS)}:\n\n"
                f"{next_question['question']}"
            )
            
            await state.update_data(
                current_question_index=next_index,
                answers=answers
            )
            
            if next_index == LINK_QUESTION_INDEX:
                await state.set_state(InterviewStates.waiting_for_link)
            else:
                await state.set_state(InterviewStates.waiting_for_answer)
            
            await message.answer(question_text, reply_markup=get_question_keyboard())
            logger.info(f"User {message.from_user.id} answered question {current_index + 1}, moved to {next_index + 1}")
        else:
            # All questions answered
            await state.update_data(answers=answers)
            await process_interview_complete(message, state, answers)
        
    except Exception as e:
        logger.error(f"Error processing answer: {e}", exc_info=True)
        await message.answer("Ошибка при сохранении ответа.")


@dp.message(StateFilter(InterviewStates.waiting_for_link))
async def process_link(message: Message, state: FSMContext):
    """Process link answer with validation and move to next"""
    try:
        user_answer = message.text.strip()
        
        # Validate URL
        if not is_valid_url(user_answer):
            await message.answer(
                "❌ Похоже, это не ссылка. Пришлите URL вида https://... или нажмите 'Пропустить'.",
                reply_markup=get_question_keyboard()
            )
            return
        
        data = await state.get_data()
        current_index = data.get("current_question_index", 0)
        answers = data.get("answers", [])
        
        # Save valid link
        question = SCREENING_QUESTIONS[current_index]
        answers.append({
            "question": question["question"],
            "answer": user_answer
        })
        
        # Move to next question
        next_index = current_index + 1
        
        if next_index < len(SCREENING_QUESTIONS):
            next_question = SCREENING_QUESTIONS[next_index]
            question_text = (
                f"Вопрос {next_index + 1} из {len(SCREENING_QUESTIONS)}:\n\n"
                f"{next_question['question']}"
            )
            
            await state.update_data(
                current_question_index=next_index,
                answers=answers
            )
            
            if next_index == LINK_QUESTION_INDEX:
                await state.set_state(InterviewStates.waiting_for_link)
            else:
                await state.set_state(InterviewStates.waiting_for_answer)
            
            await message.answer(question_text, reply_markup=get_question_keyboard())
            logger.info(f"User {message.from_user.id} provided link for question {current_index + 1}, moved to {next_index + 1}")
        else:
            # All questions answered
            await state.update_data(answers=answers)
            await process_interview_complete(message, state, answers)
        
    except Exception as e:
        logger.error(f"Error processing link: {e}", exc_info=True)
        await message.answer("Ошибка при сохранении ссылки.")


async def process_interview_complete(message: Message, state: FSMContext, answers: list):
    """Process completed interview: score, save, notify"""
    try:
        await message.answer("⏳ Оцениваю ответы...")
        
        # Format answers text
        answers_text = "\n\n".join([
            f"Вопрос: {qa['question']}\nОтвет: {qa['answer']}"
            for qa in answers
        ])
        
        # Extract link from answers (question index 3)
        link = ""
        if len(answers) > LINK_QUESTION_INDEX:
            link = answers[LINK_QUESTION_INDEX].get("answer", "")
            if link == "SKIP":
                link = ""
        
        # Score candidate using LLM (run in thread pool)
        logger.info(f"Scoring candidate {message.from_user.id}")
        scoring_result = await asyncio.to_thread(score_candidate, answers_text)
        
        # Check if scoring failed
        has_error = scoring_result.get("has_error", False) or scoring_result.get("error")
        
        # Prepare data for Google Sheets
        # Create concise explanation (3-6 lines) from summary and explanations
        explanations = scoring_result.get("explanations", {})
        summary = scoring_result.get("summary", "")
        
        # Build concise explanation from summary and key points
        explanation_parts = []
        if summary:
            explanation_parts.append(summary)
        if explanations.get("ai_thinking"):
            explanation_parts.append(f"AI: {explanations['ai_thinking'][:100]}...")
        if explanations.get("practical_experience"):
            explanation_parts.append(f"Практика: {explanations['practical_experience'][:100]}...")
        
        # If error, use error message as explanation, otherwise use summary
        if has_error:
            error_msg = scoring_result.get("error", "Unknown error")
            explanation_text = f"Ошибка: {error_msg[:200]}"  # Limit error message
            # For raw_response, save only status: "failed"
            raw_response = "failed"
            # No scores on error
            score_total = ""
            score_ai_thinking = ""
            score_practical_experience = ""
            score_communication = ""
            hot_candidate = False
        else:
            explanation_text = "\n".join(explanation_parts[:6])  # Max 6 lines
            # For raw_response, save only status: "completed"
            raw_response = "completed"
            # Extract scores - ensure they are numbers, not strings
            score_total = str(scoring_result.get("total", 0))
            score_ai_thinking = str(scoring_result.get("ai_thinking", 0))
            score_practical_experience = str(scoring_result.get("practical_experience", 0))
            score_communication = str(scoring_result.get("communication", 0))
            hot_candidate = scoring_result.get("hot_candidate", False)
        
        sheet_payload = {
            "tg_user_id": str(message.from_user.id),
            "tg_username": message.from_user.username or "",
            "answers": answers_text,
            "link": link,
            "score_total": score_total,
            "score_ai_thinking": score_ai_thinking,
            "score_practical_experience": score_practical_experience,
            "score_communication": score_communication,
            "hot_candidate": hot_candidate,
            "explanation": explanation_text,
            "raw_response": raw_response  # Only "completed" or "failed"
        }
        
        # Save to Google Sheets (run in thread pool)
        logger.info(f"Saving candidate {message.from_user.id} to Google Sheets")
        try:
            await asyncio.to_thread(append_candidate_row, sheet_payload)
            logger.info(f"Successfully saved candidate {message.from_user.id} to sheets")
        except Exception as e:
            logger.error(f"Error saving to sheets: {e}", exc_info=True)
        
        # Show simple thank you message to candidate (no scoring details)
        # Detailed results are saved to Google Sheets for employer only
        if has_error:
            logger.error(f"Scoring failed for user {message.from_user.id}: {scoring_result.get('error', 'Unknown error')}")
            result_message = (
                f"Спасибо за ваши ответы!\n\n"
                f"Мы рассмотрим их и свяжемся с вами, если ваша кандидатура нас заинтересует."
            )
        else:
            result_message = (
                f"Спасибо за ваши ответы!\n\n"
                f"Мы рассмотрим их и свяжемся с вами, если ваша кандидатура нас заинтересует.\n\n"
                f"Желаем удачи! 🍀"
            )
        
        await message.answer(result_message)
        
        # Send admin alert if hot candidate (only if scoring succeeded)
        if not has_error and scoring_result.get("hot_candidate", False) and ADMIN_IDS:
            try:
                total_score = scoring_result.get("total", 0)
                admin_message = (
                    f"🔥 HOT CANDIDATE!\n\n"
                    f"👤 @{message.from_user.username or 'N/A'}\n"
                    f"🆔 ID: {message.from_user.id}\n\n"
                    f"📊 Оценки:\n"
                    f"• AI: {scoring_result.get('ai_thinking', 0)}/10\n"
                    f"• Практика: {scoring_result.get('practical_experience', 0)}/10\n"
                    f"• Коммуникация: {scoring_result.get('communication', 0)}/10\n"
                    f"• Итого: {total_score}/10\n"
                )
                
                if link:
                    admin_message += f"\n🔗 {link}\n"
                
                admin_message += f"\n📝 {scoring_result.get('summary', '')}"
                
                for admin_id in ADMIN_IDS:
                    try:
                        await bot.send_message(chat_id=admin_id, text=admin_message)
                    except Exception as e:
                        logger.error(f"Error sending to admin {admin_id}: {e}")
                
                logger.info(f"Admin alert sent for hot candidate {message.from_user.id}")
            except Exception as e:
                logger.error(f"Error sending admin alert: {e}", exc_info=True)
        
        # Clear state
        await state.clear()
        
    except Exception as e:
        logger.error(f"Error processing interview completion: {e}", exc_info=True)
        await message.answer("Произошла ошибка при обработке результатов. Попробуйте позже.")


@dp.message(Command("chatid"))
async def cmd_chatid(message: Message):
    """Handle /chatid command - return chat ID (works in private and group chats)"""
    chat_id = message.chat.id
    chat_type = message.chat.type
    
    # Reply to user
    await message.answer(f"Ваш chat_id: {chat_id}")
    
    # Print to console for debugging
    print(f"Chat ID requested - Chat ID: {chat_id}, Type: {chat_type}, User ID: {message.from_user.id}")
    logger.info(f"Chat ID requested - Chat ID: {chat_id}, Type: {chat_type}, User ID: {message.from_user.id}")


@dp.message(Command("stats"))
async def cmd_stats(message: Message):
    """Handle /stats command - show statistics (admin chat only)"""
    # Only work in admin chat (group/channel), not in private messages
    if not is_admin(message.chat.id):
        # Don't reply in private chats, only in admin chat
        if message.chat.type == "private":
            return  # Silent ignore in private chats
        await message.answer("⛔ У вас нет доступа к админ-режиму")
        return
    
    try:
        candidates = await asyncio.to_thread(get_all_candidates)
        
        # Check if empty
        if not candidates:
            await message.answer("Пока нет данных")
            return
        
        # Filter completed screenings (exclude those without scores - aborted/interrupted)
        completed = [c for c in candidates if c.get('score_total', '').strip()]
        
        # Count total completed
        total_completed = len(completed)
        
        # Calculate average total score
        scores = []
        for c in completed:
            score_str = c.get('score_total', '').strip()
            if score_str:
                try:
                    score = float(score_str)
                    scores.append(score)
                except (ValueError, TypeError):
                    pass
        
        avg_score = round(sum(scores) / len(scores), 1) if scores else 0.0
        
        # Count hot candidates (TRUE/FALSE string)
        hot_count = len([c for c in completed if c.get('hot', '').upper() == 'TRUE'])
        
        stats_text = (
            f"📊 Статистика скрининга\n\n"
            f"Всего кандидатов: {total_completed}\n"
            f"Средний балл: {avg_score}\n"
            f"Hot кандидатов: {hot_count}"
        )
        
        await message.answer(stats_text)
        logger.info(f"Stats requested by admin {message.chat.id}")
        
    except Exception as e:
        logger.error(f"Error getting stats: {e}", exc_info=True)
        await message.answer("Ошибка при получении статистики.")


@dp.message(Command("top"))
async def cmd_top(message: Message):
    """Handle /top command - show top 3 candidates (admin chat only)"""
    # Only work in admin chat (group/channel), not in private messages
    if not is_admin(message.chat.id):
        # Don't reply in private chats, only in admin chat
        if message.chat.type == "private":
            return  # Silent ignore in private chats
        await message.answer("⛔ У вас нет доступа к админ-режиму")
        return
    
    try:
        candidates = await asyncio.to_thread(get_all_candidates)
        
        # Check if empty
        if not candidates:
            await message.answer("Пока нет данных")
            return
        
        # Filter completed records with scores
        scored_candidates = []
        for c in candidates:
            if c.get('score_total', '').strip():
                try:
                    score = float(c.get('score_total', 0))
                    scored_candidates.append({
                        'username': c.get('tg_username', 'N/A'),
                        'score': score,
                        'link': c.get('link', '').strip()
                    })
                except (ValueError, TypeError):
                    continue
        
        # Sort by score descending
        scored_candidates.sort(key=lambda x: x['score'], reverse=True)
        top_3 = scored_candidates[:3]
        
        if not top_3:
            await message.answer("Пока нет данных")
            return
        
        top_text = "🏆 Топ кандидаты:\n\n"
        for i, candidate in enumerate(top_3, 1):
            username = candidate['username'] if candidate['username'] != 'N/A' else 'без username'
            top_text += f"{i}) @{username} — {candidate['score']}\n"
            if candidate['link']:
                top_text += f"🔗 {candidate['link']}\n"
            if i < len(top_3):
                top_text += "────────\n\n"
        
        await message.answer(top_text)
        logger.info(f"Top candidates requested by admin {message.chat.id}")
        
    except Exception as e:
        logger.error(f"Error getting top candidates: {e}", exc_info=True)
        await message.answer("Ошибка при получении топа кандидатов.")


@dp.message()
async def handle_other_messages(message: Message, state: FSMContext):
    """Handle other messages"""
    current_state = await state.get_state()
    
    # If user is in onboarding or no state, show start message
    if current_state == InterviewStates.onboarding or current_state is None:
        await message.answer(
            "Используйте /start чтобы начать собеседование.",
            reply_markup=get_onboarding_keyboard()
        )
    else:
        # User is in interview, but sent something unexpected
        await message.answer(
            "Пожалуйста, ответьте на вопрос текстом или используйте кнопки."
        )


async def main():
    """Main function to start the bot"""
    logger.info("Bot is starting...")
    try:
        # Delete webhook to ensure we're using polling
        await bot.delete_webhook(drop_pending_updates=True)
        logger.info("Webhook deleted, starting polling...")
        await dp.start_polling(bot, drop_pending_updates=True)
    except KeyboardInterrupt:
        logger.info("Bot stopped by user")
    except Exception as e:
        logger.error(f"Error in main: {e}", exc_info=True)
    finally:
        await bot.session.close()
        logger.info("Bot session closed")


if __name__ == "__main__":
    asyncio.run(main())
