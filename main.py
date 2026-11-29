from typing import Any, Literal, Optional

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, ConfigDict, EmailStr, Field, StrictBool

app = FastAPI(
    title="NaijaChop API",
    description="Manage meals and customer orders for NaijaChop.",
    version="1.0.0",
)



# 1. PYDANTIC MODELS
#    These describe the data the API accepts and returns. Pydantic
#    checks the data automatically and rejects anything invalid (422).


# Error responses listed in the Swagger docs (they do not change how the API works).
NOT_FOUND: dict[int | str, dict[str, Any]] = {
    404: {"description": "Meal or order not found"}
}
BAD_REQUEST_OR_NOT_FOUND: dict[int | str, dict[str, Any]] = {
    400: {"description": "Meal unavailable, or the order cannot be changed"},
    404: {"description": "Meal or order not found"},
}

# The only values allowed for an order's status and payment method.
OrderStatus = Literal["pending", "processing", "completed", "cancelled"]
PaymentMethod = Literal["cash", "bank transfer", "card"]


# ---------- Meal models ----------

class MealCreate(BaseModel):
    """Data needed to add a new meal."""

    # Remove spaces at the start/end, so a name or description made of
    # only spaces counts as empty and is rejected.
    model_config = ConfigDict(str_strip_whitespace=True)

    name: str = Field(min_length=2)              # at least 2 characters
    description: str = Field(min_length=1)       # must not be empty
    price: float = Field(gt=0)                   # must be greater than zero
    category: str = Field(min_length=1)          # e.g. local, continental, snacks
    is_available: StrictBool = True              # must be true or false


class MealUpdate(BaseModel):
    """Data for updating a meal. Every field is optional: send only what changes."""

    model_config = ConfigDict(str_strip_whitespace=True)

    name: Optional[str] = Field(default=None, min_length=2)
    description: Optional[str] = Field(default=None, min_length=1)
    price: Optional[float] = Field(default=None, gt=0)
    category: Optional[str] = Field(default=None, min_length=1)
    is_available: Optional[StrictBool] = None


class MealResponse(MealCreate):
    """A meal as returned by the API (the meal data plus its id)."""

    id: int


# ---------- Order models (nested inside an order) ----------

class Customer(BaseModel):
    """Customer information."""

    model_config = ConfigDict(str_strip_whitespace=True)

    name: str = Field(min_length=1)              # must not be empty
    email: EmailStr                              # must be a valid email address
    phone: str = Field(min_length=7)


class DeliveryAddress(BaseModel):
    """Where the order should be delivered."""

    model_config = ConfigDict(str_strip_whitespace=True)

    street: str = Field(min_length=1)
    city: str = Field(min_length=1)
    state: str = Field(min_length=1)


class OrderedMeal(BaseModel):
    """One line of an order: which meal, and how many portions."""

    meal_id: int
    quantity: int = Field(gt=0)                  # must be greater than zero


# ---------- Order models ----------

class OrderCreate(BaseModel):
    """Data needed to place a new order."""

    customer: Customer
    delivery_address: DeliveryAddress
    items: list[OrderedMeal] = Field(min_length=1)    # at least one meal
    payment_method: PaymentMethod


class OrderUpdate(BaseModel):
    """Data for updating an order. Every field is optional: send only what changes."""

    customer: Optional[Customer] = None
    delivery_address: Optional[DeliveryAddress] = None
    items: Optional[list[OrderedMeal]] = Field(default=None, min_length=1)
    payment_method: Optional[PaymentMethod] = None
    status: Optional[OrderStatus] = None


class OrderResponse(BaseModel):
    """An order as returned by the API."""

    order_id: int
    customer: Customer
    delivery_address: DeliveryAddress
    items: list[OrderedMeal]
    total_amount: float
    payment_method: PaymentMethod
    status: OrderStatus



# 2. IN-MEMORY STORAGE
#    Plain Python lists of dictionaries. No database.


# A few starter meals so the API has something to show straight away.
# "Meat Pie" is unavailable so you can test the unavailable-meal rule.
meals = [
    {"id": 1, "name": "Jollof Rice", "description": "Smoky party-style jollof rice with fried plantain",
     "price": 2500.0, "category": "local", "is_available": True},
    {"id": 2, "name": "Egusi Soup with Pounded Yam", "description": "Rich melon seed soup with assorted meat",
     "price": 3500.0, "category": "local", "is_available": True},
    {"id": 3, "name": "Suya", "description": "Spicy grilled beef skewers with onions and yaji",
     "price": 1500.0, "category": "snacks", "is_available": True},
    {"id": 4, "name": "Grilled Chicken Burger", "description": "Juicy grilled chicken in a toasted bun with fries",
     "price": 3000.0, "category": "continental", "is_available": True},
    {"id": 5, "name": "Meat Pie", "description": "Flaky pastry filled with minced meat and potatoes",
     "price": 800.0, "category": "snacks", "is_available": False},
]

orders = []

# The next ID to hand out. Using counters means IDs are never reused,
# even after something is deleted.
next_ids = {"meal": 6, "order": 1}



# 3. HELPER FUNCTIONS
#    Small functions used by several endpoints.


def find_meal(meal_id: int) -> dict:
    """Return the meal with this id, or raise a 404 error if it does not exist."""
    for meal in meals:
        if meal["id"] == meal_id:
            return meal
    raise HTTPException(status_code=404, detail=f"Meal with id {meal_id} was not found.")


def find_order(order_id: int) -> dict:
    """Return the order with this id, or raise a 404 error if it does not exist."""
    for order in orders:
        if order["order_id"] == order_id:
            return order
    raise HTTPException(status_code=404, detail=f"Order with id {order_id} was not found.")


def calculate_total(items: list[OrderedMeal]) -> float:
    """
    Check every ordered meal and work out the order total.
    Raises an error if a meal does not exist or is not available.
    """
    total = 0.0

    for item in items:
        meal = find_meal(item.meal_id)       # 404 if the meal does not exist

        if not meal["is_available"]:
            raise HTTPException(
                status_code=400,
                detail=f"'{meal['name']}' (id {meal['id']}) is currently unavailable.",
            )

        total += meal["price"] * item.quantity    # price x number of portions

    return round(total, 2)



# 4. GENERAL ENDPOINTS


@app.get("/", tags=["General"])
def welcome():
    """Return a welcome message."""
    return {"message": "Welcome to the NaijaChop API. Visit /docs to try it out."}


@app.get("/health", tags=["General"])
def health_check():
    """Return the API status."""
    return {"status": "ok"}



# 5. MEAL ENDPOINTS


@app.get("/meals", response_model=list[MealResponse], tags=["Meals"])
def get_meals(
    category: Optional[str] = None,
    is_available: Optional[bool] = None,
    search: Optional[str] = None,
):
    """
    Get all meals. Optional filters:
    - category: only meals in this category
    - is_available: true or false
    - search: part of the meal name
    """
    results = meals

    if category is not None:
        results = [m for m in results if m["category"].lower() == category.lower()]

    if is_available is not None:
        results = [m for m in results if m["is_available"] == is_available]

    if search is not None:
        results = [m for m in results if search.lower() in m["name"].lower()]

    return results


@app.get("/meals/{meal_id}", response_model=MealResponse, responses=NOT_FOUND, tags=["Meals"])
def get_meal(meal_id: int):
    """Get one meal by its id."""
    return find_meal(meal_id)


@app.post("/meals", response_model=MealResponse, status_code=201, tags=["Meals"])
def create_meal(new_meal: MealCreate):
    """Add a new meal."""
    meal = {"id": next_ids["meal"], **new_meal.model_dump()}
    next_ids["meal"] += 1
    meals.append(meal)
    return meal


@app.put("/meals/{meal_id}", response_model=MealResponse, responses=NOT_FOUND, tags=["Meals"])
def update_meal(meal_id: int, changes: MealUpdate):
    """Update an existing meal. Only the fields you send are changed."""
    meal = find_meal(meal_id)
    meal.update(changes.model_dump(exclude_none=True))
    return meal


@app.delete("/meals/{meal_id}", responses=NOT_FOUND, tags=["Meals"])
def delete_meal(meal_id: int):
    """Delete a meal."""
    meal = find_meal(meal_id)
    meals.remove(meal)
    return {"message": f"Meal '{meal['name']}' was deleted."}



# 6. ORDER ENDPOINTS


@app.get("/orders", response_model=list[OrderResponse], tags=["Orders"])
def get_orders(
    status: Optional[OrderStatus] = None,
    customer_email: Optional[str] = None,
):
    """
    Get all orders. Optional filters:
    - status: pending, processing, completed or cancelled
    - customer_email: only orders placed with this email address
    """
    results = orders

    if status is not None:
        results = [o for o in results if o["status"] == status]

    if customer_email is not None:
        results = [o for o in results if o["customer"]["email"].lower() == customer_email.lower()]

    return results


@app.get("/orders/{order_id}", response_model=OrderResponse, responses=NOT_FOUND, tags=["Orders"])
def get_order(order_id: int):
    """Get one order by its id."""
    return find_order(order_id)


@app.post("/orders", response_model=OrderResponse, status_code=201,
          responses=BAD_REQUEST_OR_NOT_FOUND, tags=["Orders"])
def create_order(new_order: OrderCreate):
    """
    Place a new order.
    Every meal must exist and be available. The total is calculated for you
    and the status starts as 'pending'.
    """
    total = calculate_total(new_order.items)

    order = {
        "order_id": next_ids["order"],
        "customer": new_order.customer.model_dump(),
        "delivery_address": new_order.delivery_address.model_dump(),
        "items": [item.model_dump() for item in new_order.items],
        "total_amount": total,
        "payment_method": new_order.payment_method,
        "status": "pending",
    }
    next_ids["order"] += 1
    orders.append(order)
    return order


@app.put("/orders/{order_id}", response_model=OrderResponse,
         responses=BAD_REQUEST_OR_NOT_FOUND, tags=["Orders"])
def update_order(order_id: int, changes: OrderUpdate):
    """Update an existing order. Only the fields you send are changed."""
    order = find_order(order_id)

    if order["status"] == "cancelled":
        raise HTTPException(status_code=400, detail="A cancelled order cannot be updated.")

    update_data = changes.model_dump(exclude_none=True)

    # If the meals changed, check them again and recalculate the total.
    if changes.items is not None:
        update_data["total_amount"] = calculate_total(changes.items)

    order.update(update_data)
    return order


@app.delete("/orders/{order_id}", response_model=OrderResponse,
            responses=BAD_REQUEST_OR_NOT_FOUND, tags=["Orders"])
def cancel_order(order_id: int):
    """Cancel an order. The order is kept, but its status becomes 'cancelled'."""
    order = find_order(order_id)

    if order["status"] == "cancelled":
        raise HTTPException(status_code=400, detail="This order is already cancelled.")

    order["status"] = "cancelled"
    return order
