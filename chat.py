"""Talk to the agent in the terminal. You also play the human who approves big refunds."""
import time

from agent import Agent
from shop import Shop


def ask_human(text):
    return input(f"\n[EMPLOYEE] Approve this? {text} (y/n) ").strip().lower() == "y"


agent = Agent(Shop(), ask_human, trace_file=f"traces/chat_{int(time.time())}.jsonl")
print("Write a message (empty line to stop).")
while text := input("\nYou: ").strip():
    print("Agent:", agent.reply(text))
