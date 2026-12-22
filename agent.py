"""The agent: a loop of think -> use a tool -> look at the result -> think again."""
import json
import os
import time

from openai import OpenAI

from guardrails import Guardrails
from tools import TOOLS

MODEL = os.getenv("LLM_MODEL", "qwen2.5:7b")
client = OpenAI(
    base_url=os.getenv("LLM_BASE_URL", "http://localhost:11434/v1"),
    api_key=os.getenv("LLM_API_KEY", "ollama"),
)
TOOL_NAMES = {t["function"]["name"] for t in TOOLS}
MAX_STEPS = 10  # per customer message, so the agent can't run forever

SYSTEM = """You are a customer support agent of an online shop. You can cancel pending
orders, change the address of pending orders and return items of delivered orders.

Rules:
- First identify the customer by email, or by name and zip code. If they already gave
  these details, use them right away and don't ask again.
- If the customer doesn't know the order id, use get_user to see all their orders and
  find the one with the right item.
- Look at the order with get_order before you change anything.
- You don't have to ask "are you sure". The system does that when you call a tool that
  changes something. After the customer said yes, call the same tool again.
- Never say something is done unless the tool said so.
- Only use information from the tools and the customer. Do not guess.
- If the customer wants something your tools can't do, use transfer_to_human.
Keep your answers short and friendly."""


class Agent:
    def __init__(self, shop, ask_human, trace_file=None):
        self.shop = shop
        self.guard = Guardrails(shop, ask_human)
        self.messages = [{"role": "system", "content": SYSTEM}]
        self.trace_file = trace_file
        self.trace = []

    def log(self, kind, **data):
        """Save every step, so we can see later what happened and why."""
        step = {"step": len(self.trace), "kind": kind, **data}
        self.trace.append(step)
        if self.trace_file:
            with open(self.trace_file, "a", encoding="utf-8") as f:
                f.write(json.dumps(step, ensure_ascii=False) + "\n")

    def run_tool(self, name, args):
        problem = None
        try:
            if name not in TOOL_NAMES:
                raise KeyError(name)
            # The model sometimes calls get_user with a name or email instead of an id
            if name == "get_user" and "user_id" not in args:
                name = "find_user_by_email" if "email" in args else "find_user_by_name_and_zip"
            if "order_id" in args:  # the model often forgets the #
                args["order_id"] = "#" + args["order_id"].strip().lstrip("#")
            problem = self.guard.check(name, args)
            result = f"Error: {problem}" if problem else getattr(self.shop, name)(**args)
        except (KeyError, TypeError, AttributeError) as error:
            problem = result = f"Error: wrong tool call ({error})"
        if not isinstance(result, str):
            result = json.dumps(result)
        self.guard.on_result(name, result)
        self.log("tool", name=name, args=args, blocked=problem, result=result[:500])
        return result

    def reply(self, text):
        """Handle one message from the customer and return the answer."""
        self.guard.on_user_message(text)
        self.messages.append({"role": "user", "content": text})
        self.log("customer", text=text)

        for _ in range(MAX_STEPS):
            start = time.time()
            response = client.chat.completions.create(
                model=MODEL, messages=self.messages, tools=TOOLS, temperature=0.2
            )
            message = response.choices[0].message
            self.log("model", seconds=round(time.time() - start, 2),
                     tokens=response.usage.total_tokens)
            self.messages.append(message.model_dump(exclude_none=True))

            if not message.tool_calls:
                self.log("agent", text=message.content)
                return message.content

            for call in message.tool_calls:
                try:
                    args = json.loads(call.function.arguments)
                except json.JSONDecodeError:
                    args = {}
                result = self.run_tool(call.function.name, args)
                self.messages.append({"role": "tool", "tool_call_id": call.id, "content": result})

            if self.guard.question:
                self.messages.append({"role": "assistant", "content": self.guard.question})
                self.log("agent", text=self.guard.question)
                return self.guard.question

            if self.shop.transferred:
                answer = "I am transferring you to a colleague. Please hold on."
                self.log("agent", text=answer)
                return answer

        self.shop.transfer_to_human("The agent was stuck")
        self.log("stuck")
        return "Sorry, I can't solve this. I am transferring you to a colleague."
