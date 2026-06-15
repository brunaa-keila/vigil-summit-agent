"""
Vigil Agent — Main agent orchestration using Groq (Llama) with tool use.
"""
import json
import logging
import os
from typing import Any

from groq import Groq
from sqlalchemy.orm import Session

from backend.agent.prompts import SYSTEM_PROMPT
from backend.agent.tools import AGENT_TOOLS
from backend.database.models import AgentConversation

logger = logging.getLogger(__name__)

MODEL = os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile")
MAX_TOKENS = int(os.getenv("AGENT_MAX_TOKENS", "4096"))
MAX_TOOL_ITERATIONS = 10


class VigilAgent:
    """
    Autonomous AI agent for Vigil Summit lead funnel management.
    Uses Groq (Llama 3.3 70B) with tool_use for structured decision-making and actions.
    """

    def __init__(self, db: Session):
        self.db = db
        self.client = Groq(api_key=os.getenv("GROQ_API_KEY"))
        self._tool_executor = None  # Set externally after services are initialized

    def set_tool_executor(self, executor):
        """Inject the tool executor (ToolExecutor instance)."""
        self._tool_executor = executor

    def _get_conversation_history(self, session_id: str) -> list[dict]:
        """Retrieve conversation history from database for context memory."""
        history = (
            self.db.query(AgentConversation)
            .filter(AgentConversation.session_id == session_id)
            .order_by(AgentConversation.created_at.asc())
            .all()
        )
        return [{"role": h.role, "content": h.content} for h in history]

    def _save_turn(self, session_id: str, role: str, content: str, lead_id: int | None = None):
        """Persist a conversation turn to the database."""
        turn = AgentConversation(
            session_id=session_id,
            lead_id=lead_id,
            role=role,
            content=content,
        )
        self.db.add(turn)
        self.db.commit()

    def _execute_tool(self, tool_name: str, tool_input: dict[str, Any]) -> str:
        """Route tool calls to the appropriate service method."""
        if self._tool_executor is None:
            return json.dumps({"error": "Tool executor not configured."})

        try:
            result = self._tool_executor.execute(tool_name, tool_input)
            return json.dumps(result, ensure_ascii=False, default=str)
        except Exception as e:
            logger.exception(f"Tool execution failed: {tool_name}")
            return json.dumps({"error": str(e)})

    def chat(
        self,
        user_message: str,
        session_id: str,
        lead_id: int | None = None,
    ) -> str:
        """
        Process a user message and return the agent's response.
        Maintains multi-turn conversation context per session_id.
        Autonomously executes tool calls in a loop until a final answer is produced.
        """
        history = self._get_conversation_history(session_id)
        history.append({"role": "user", "content": user_message})
        self._save_turn(session_id, "user", user_message, lead_id)

        messages = [{"role": "system", "content": SYSTEM_PROMPT}] + list(history)
        iterations = 0

        while iterations < MAX_TOOL_ITERATIONS:
            iterations += 1
            response = self.client.chat.completions.create(
                model=MODEL,
                max_tokens=MAX_TOKENS,
                tools=AGENT_TOOLS,
                tool_choice="auto",
                messages=messages,
            )

            message = response.choices[0].message
            finish_reason = response.choices[0].finish_reason

            if finish_reason == "stop" or not message.tool_calls:
                final_text = (message.content or "").strip()
                self._save_turn(session_id, "assistant", final_text, lead_id)
                return final_text

            if finish_reason == "tool_calls" or message.tool_calls:
                # Append assistant message with tool calls
                messages.append(message)

                # Execute each tool call and append results
                for tool_call in message.tool_calls:
                    tool_name = tool_call.function.name
                    try:
                        tool_input = json.loads(tool_call.function.arguments)
                    except json.JSONDecodeError:
                        tool_input = {}
                    logger.info(f"Agent calling tool: {tool_name} with {tool_input}")
                    result_content = self._execute_tool(tool_name, tool_input)
                    messages.append({
                        "role": "tool",
                        "tool_call_id": tool_call.id,
                        "content": result_content,
                    })
                continue

            # Unexpected finish reason
            final_text = (message.content or "Não foi possível processar a solicitação.").strip()
            self._save_turn(session_id, "assistant", final_text, lead_id)
            return final_text

        final_text = "Limite de iterações atingido. Por favor, reformule a solicitação."
        self._save_turn(session_id, "assistant", final_text, lead_id)
        return final_text

    def run_autonomous_task(self, task_description: str) -> str:
        """
        Run a one-shot autonomous task without conversational history.
        Used by the scheduler for automated funnel actions.
        """
        import uuid
        session_id = f"auto_{uuid.uuid4().hex[:8]}"
        return self.chat(task_description, session_id)
