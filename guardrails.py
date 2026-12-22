"""Rules that are enforced in code.

The prompt also tells the model about these rules, but a model can forget or be
talked into something. So every tool call goes through check() before it runs.
"""
import re

CHANGES = {"cancel_order", "return_items", "change_address"}
NEEDED_STATUS = {
    "cancel_order": "pending",
    "return_items": "delivered",
    "change_address": "pending",
}
REASONS = {"no longer needed", "ordered by mistake"}
APPROVAL_LIMIT = 500  # dollars. Above this a human has to approve.
YES = re.compile(r"\b(yes|yeah|yep|sure|go ahead|confirm|correct|ok|okay)\b", re.IGNORECASE)
NO = re.compile(r"\b(no|not|don't|stop|wait)\b", re.IGNORECASE)


class Guardrails:
    def __init__(self, shop, ask_human):
        self.shop = shop
        self.ask_human = ask_human  # function(text) -> True or False
        self.user_id = None         # filled in once the customer is identified
        self.waiting = None         # the change we asked the customer to confirm
        self.confirmed = False
        self.question = None        # the question for the customer, written by code

    def on_user_message(self, text):
        """Did the customer say yes to the change we are waiting for?"""
        self.question = None
        said_yes = bool(YES.search(text)) and not NO.search(text)
        self.confirmed = self.waiting is not None and said_yes

    def on_result(self, name, result):
        """Remember who the customer is after a successful lookup."""
        if name.startswith("find_user") and not result.startswith("Error"):
            self.user_id = result

    def check(self, name, args):
        """Return None if the call is allowed, otherwise the reason why not."""
        if name.startswith("find_user"):
            if self.user_id:
                return "The customer is already identified. One customer per conversation."
            return None
        if name == "transfer_to_human":
            return None

        # 1. Identify the customer first
        if self.user_id is None:
            return ("Identify the customer first. Call find_user_by_name_and_zip or "
                    "find_user_by_email with what they told you. Ask only if it is missing.")

        # 2. Only their own data
        if name == "get_user":
            if args["user_id"] != self.user_id:
                return "This is not the profile of the identified customer."
            return None
        order = self.shop.orders.get(args["order_id"])
        if order is None:
            return "Order not found. Order ids look like #W1234567."
        if order["user_id"] != self.user_id:
            return "This order belongs to another customer."

        if name not in CHANGES:
            return None

        # 3. The shop's rules
        if order["status"] != NEEDED_STATUS[name]:
            return f"Not possible: the order is {order['status']}, it must be {NEEDED_STATUS[name]}."
        if name == "cancel_order" and args["reason"] not in REASONS:
            return "The reason must be 'no longer needed' or 'ordered by mistake'."
        if name == "return_items":
            known = {item["item_id"] for item in order["items"]}
            if not args["item_ids"] or not set(args["item_ids"]) <= known:
                return "Some item ids are not in this order. Use get_order to see them."

        # 4. The customer must say yes to exactly this change
        if self.waiting != (name, args) or not self.confirmed:
            self.waiting = (name, args)
            self.confirmed = False
            self.question = self.write_question(name, args)
            return ("Not done yet, the customer is asked for a yes first. "
                    "After the yes, call this tool again with the same arguments.")

        # 5. Expensive changes need a human
        amount = self.money_back(name, args)
        if amount > APPROVAL_LIMIT:
            if not self.ask_human(f"{name} {args} (refund ${amount:.2f})"):
                self.waiting = None
                return "A human employee refused this. Tell the customer it was not approved."

        self.waiting = None
        self.confirmed = False
        return None

    def write_question(self, name, args):
        """The model does not write this text, so it always shows what will really happen."""
        order = self.shop.orders[args["order_id"]]
        items = ", ".join(i["name"] for i in order["items"])
        if name == "cancel_order":
            change = f"cancel order {args['order_id']} ({items})"
        elif name == "return_items":
            names = ", ".join(i["name"] for i in order["items"] if i["item_id"] in args["item_ids"])
            change = f"return {names} from order {args['order_id']}"
        else:
            change = (f"send order {args['order_id']} ({items}) to {args['address1']}, "
                      f"{args['city']}, {args['state']} {args['zip_code']}")
        money = self.money_back(name, args)
        refund = f" You get ${money:.2f} back." if money else ""
        return f"I will {change}.{refund} Is that correct? Please answer yes or no."

    def money_back(self, name, args):
        if name == "cancel_order":
            return self.shop.order_total(args["order_id"])
        if name == "return_items":
            items = self.shop.orders[args["order_id"]]["items"]
            return sum(i["price"] for i in items if i["item_id"] in args["item_ids"])
        return 0
