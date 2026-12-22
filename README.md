# Support agent

An agent for an online shop. It can look up orders, cancel them, change the address and return items. The language model decides what to do, but it can't do anything dangerous by itself, because every action goes through checks in normal Python code.

```
You: Hi, this is Fatima Anderson from zip 32100. I ordered a skateboard and I don't
     need it anymore. Can you cancel that order? I don't remember the number.
Agent: I will cancel order #W2974929 (Skateboard). You get $182.03 back.
       Is that correct? Please answer yes or no.
You: Yes, that is correct.
Agent: Order #W2974929 has been cancelled, and you will receive a refund of $182.03.
```

## The checks

Every tool call goes through `guardrails.py` first:

1. The customer has to be identified.
2. They can only see and change their own orders.
3. The order must have the right status. A delivered order can't be cancelled.
4. The customer has to say yes to this exact change. If the model changes any detail afterwards, the yes doesn't count anymore.
5. Refunds above $500 need an employee.

The prompt mentions some of these rules too, but a prompt is only a request. The code is what stops things.

## Results

12 situations, 3 tries each, with `qwen2.5:7b` on a CPU. A try counts as solved when the database looks exactly like it should at the end. A nice answer is not enough.

| | First version | Now |
|---|---|---|
| Tries solved | 67% | 100% |
| Situations solved in all 3 tries | 8 of 12 | 12 of 12 |
| Wrong changes | 3 | 0 |

I fixed the agent with these 12 situations, so the second column is a bit flattering. After that I wrote 4 new ones that I had not used before, and it solved those too (12 of 12 tries).

100% doesn't mean the agent is finished. It means these tests only check the database. Reading the conversations, I still see problems:

- When it has to refuse, it is safe but not helpful. It sometimes asks for the same detail five times instead of explaining the problem.
- In one try the customer gave a name and zip code and the agent only kept asking for an email address. Nothing should change in that situation, so my test counted it as solved.
- After a refused refund it said "a human employee will review this further", but it never called the transfer tool. My test didn't notice that either. The next step is a check for promises like this.

## What the traces showed

Every step is saved in `traces/`. Without that I would have blamed the model for all of this.

- **One missing character.** Four situations failed every time, and in three of them the reason was the same: the model wrote `W7303089` instead of `#W7303089`, got "order not found", and kept asking the customer for the right number. Now the code adds the `#`.
- **The wrong order was cancelled.** One customer didn't know the order number. The agent guessed, asked "is that okay?" without saying what was in the order, the customer said yes, and an order of $3,439 was gone. The checks were all passed. Now the agent sees the items of every order, and the question for the customer is written by code with the items and the amount in it.
- **Asking itself in circles.** In one version the model called the same tool again and again instead of asking the customer. That's the other reason why code now asks the question.
- **Asking for a name it already had.** All tests passed, then I chatted with it myself. I gave my name and zip code and it asked for my name again. It had called `get_user` with the name instead of the search tool and got an error. Now the code sends that call to the right tool.

## Run it

Python 3.10+ and [Ollama](https://ollama.com).

```
pip install -r requirements.txt
ollama pull qwen2.5:7b
OLLAMA_CONTEXT_LENGTH=8192 ollama serve
python download_data.py

python chat.py
python evaluate.py --k 3
python evaluate.py --k 3 --file scenarios_new.json
pytest
```

In `chat.py` you are the customer and also the employee who approves big refunds. A customer to try: Yusuf Rossi, zip 19122, order #W6247578.

## Files

- `agent.py`: the loop. Ask the model, run the tool, show it the result, repeat
- `guardrails.py`: the checks
- `shop.py`, `tools.py`: the shop and the description of the tools for the model
- `scenarios.json`, `scenarios_new.json`, `evaluate.py`: the tests

## Limits

- The customers in the tests follow a script. Real ones are less predictable.
- 16 situations are not many, and they are quite clear ones.
- A yes is found by looking for words. In a real product I would use a button.

The shop data comes from [tau2-bench](https://github.com/sierra-research/tau2-bench) (MIT). I use only the data and my own test cases, so the results can't be compared with their leaderboard.
