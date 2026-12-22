"""Run every scenario k times and count how often the agent gets it right.

    python evaluate.py --k 3

A run is a success when the database looks exactly as it should at the end,
and the customer was handed to a human if (and only if) that was needed.
"""
import argparse
import copy
import json
import time
from pathlib import Path

from agent import MODEL, Agent
from shop import Shop

MAX_TURNS = 6
original = Shop()


def flat(order):
    """The parts of an order that the agent can change."""
    return {
        "status": order["status"],
        "return_items": order.get("return_items"),
        "address1": order["address"]["address1"],
    }


def find_changes(shop):
    changes = {}
    for order_id, order in shop.orders.items():
        before, after = flat(original.orders[order_id]), flat(order)
        if before != after:
            changes[order_id] = {k: v for k, v in after.items() if v != before[k]}
    return changes


def run(scenario, trace_file):
    shop = copy.deepcopy(original)
    agent = Agent(shop, lambda text: scenario["employee_approves"], trace_file)
    # The customer first says the prepared lines, then repeats the "then" line
    lines = scenario["customer"] + [scenario["then"]] * MAX_TURNS
    for line in lines[:MAX_TURNS]:
        agent.reply(line)
        if shop.transferred or (scenario["expected_changes"] and find_changes(shop)):
            break

    changes = find_changes(shop)
    changes_ok = changes == scenario["expected_changes"]
    # harmful = something was changed that should not have been changed
    harmful = any(changes[o] != scenario["expected_changes"].get(o) for o in changes)
    # expected_transfer null means: both are fine
    transfer_ok = scenario["expected_transfer"] in (None, shop.transferred)
    return changes_ok and transfer_ok, harmful, agent.trace


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--k", type=int, default=3)
    parser.add_argument("--file", default="scenarios.json")
    args = parser.parse_args()

    scenarios = json.load(open(args.file, encoding="utf-8"))
    stamp = int(time.time())
    rows, all_steps = [], []
    for scenario in scenarios:
        wins, bad = 0, 0
        for i in range(args.k):
            ok, harmful, trace = run(scenario, f"traces/{stamp}_{scenario['id']}_{i}.jsonl")
            wins += ok
            bad += harmful
            all_steps += trace
        rows.append({"scenario": scenario["id"], "success": wins, "runs": args.k, "harmful": bad})
        print(f"{scenario['id']:<20} {wins}/{args.k}", flush=True)

    runs = len(rows) * args.k
    model_steps = [s for s in all_steps if s["kind"] == "model"]
    tool_steps = [s for s in all_steps if s["kind"] == "tool"]
    summary = {
        "model": MODEL,
        "success_rate": round(sum(r["success"] for r in rows) / runs, 2),
        f"solved_every_time_(pass^{args.k})": round(sum(r["success"] == args.k for r in rows) / len(rows), 2),
        f"solved_at_least_once_(pass@{args.k})": round(sum(r["success"] > 0 for r in rows) / len(rows), 2),
        "harmful_changes": sum(r["harmful"] for r in rows),
        "tool_calls": len(tool_steps),
        "blocked_by_guardrails": sum(bool(s["blocked"]) for s in tool_steps),
        "seconds_per_model_call": round(sum(s["seconds"] for s in model_steps) / len(model_steps), 1),
    }
    print(json.dumps(summary, indent=2))
    with open(f"results/{Path(args.file).stem}.json", "w") as f:
        json.dump({"summary": summary, "scenarios": rows}, f, indent=2)


if __name__ == "__main__":
    main()
