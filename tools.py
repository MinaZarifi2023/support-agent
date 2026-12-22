"""Description of the tools. This is what the model sees."""


def tool(name, description, **params):
    properties = {}
    for key, text in params.items():
        if key == "item_ids":
            properties[key] = {"type": "array", "items": {"type": "string"}, "description": text}
        else:
            properties[key] = {"type": "string", "description": text}
    return {
        "type": "function",
        "function": {
            "name": name,
            "description": description,
            "parameters": {
                "type": "object",
                "properties": properties,
                "required": list(params),
            },
        },
    }


TOOLS = [
    tool("find_user_by_email", "Find the user id of the customer by email.", email="Email address"),
    tool(
        "find_user_by_name_and_zip",
        "Find the user id of the customer by name and zip code.",
        first_name="First name", last_name="Last name", zip_code="Zip code",
    ),
    tool("get_user", "Get the profile of the customer and a list of their orders with status and item names.", user_id="User id"),
    tool("get_order", "Get the items, item ids, prices and status of an order.", order_id="Order id, starts with #"),
    tool(
        "cancel_order", "Cancel a pending order.",
        order_id="Order id, starts with #",
        reason="Either 'no longer needed' or 'ordered by mistake'",
    ),
    tool(
        "return_items", "Return items of a delivered order.",
        order_id="Order id, starts with #", item_ids="Item ids to return (from get_order)",
    ),
    tool(
        "change_address", "Change the shipping address of a pending order.",
        order_id="Order id, starts with #", address1="Street and number",
        city="City", state="State, two letters", zip_code="Zip code",
    ),
    tool("transfer_to_human", "Hand the conversation to a human employee.", summary="Short summary of the problem"),
]
