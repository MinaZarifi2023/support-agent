"""The shop: a small in-memory database and the actions the agent can take."""
import json


class Shop:
    def __init__(self, path="data/db.json"):
        with open(path, encoding="utf-8") as f:
            db = json.load(f)
        self.users = db["users"]
        self.orders = db["orders"]
        self.transferred = False

    # --- reading ---

    def find_user_by_email(self, email):
        for user_id, user in self.users.items():
            if user["email"].lower() == email.lower():
                return user_id
        return "Error: user not found"

    def find_user_by_name_and_zip(self, first_name, last_name, zip_code):
        for user_id, user in self.users.items():
            name = user["name"]
            if (
                name["first_name"].lower() == first_name.lower()
                and name["last_name"].lower() == last_name.lower()
                and user["address"]["zip"] == str(zip_code)
            ):
                return user_id
        return "Error: user not found"

    def get_user(self, user_id):
        """The profile, plus a short overview of the orders so the agent doesn't have to guess."""
        user = dict(self.users[user_id])
        user["orders"] = [
            {
                "order_id": order_id,
                "status": self.orders[order_id]["status"],
                "items": [item["name"] for item in self.orders[order_id]["items"]],
            }
            for order_id in user["orders"]
        ]
        return user

    def get_order(self, order_id):
        return self.orders.get(order_id, "Error: order not found")

    # --- changing ---

    def cancel_order(self, order_id, reason):
        self.orders[order_id]["status"] = "cancelled"
        self.orders[order_id]["cancel_reason"] = reason
        return f"Order {order_id} is cancelled. Refund: ${self.order_total(order_id):.2f}"

    def return_items(self, order_id, item_ids):
        order = self.orders[order_id]
        order["status"] = "return requested"
        order["return_items"] = sorted(item_ids)
        return f"Return requested for {len(item_ids)} item(s) of {order_id}."

    def change_address(self, order_id, address1, city, state, zip_code):
        self.orders[order_id]["address"].update(
            address1=address1, address2="", city=city, state=state, zip=str(zip_code)
        )
        return f"The shipping address of {order_id} is updated."

    def transfer_to_human(self, summary):
        self.transferred = True
        return "The customer is transferred to a human."

    # --- helpers ---

    def order_total(self, order_id):
        return sum(item["price"] for item in self.orders[order_id]["items"])
