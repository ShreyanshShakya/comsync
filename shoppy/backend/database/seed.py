"""Demo data seeding for Shoppy."""

from backend.database.db import get_database

DEMO_PRODUCTS = [
    {
        "name": "Aata",
        "hindi_name": "आटा",
        "category": "Grains",
        "quantity": 20.0,
        "unit": "kg",
        "low_stock_threshold": 5.0,
        "selling_price": 40.0,
    },
    {
        "name": "Rice",
        "hindi_name": "चावल",
        "category": "Grains",
        "quantity": 30.0,
        "unit": "kg",
        "low_stock_threshold": 5.0,
        "selling_price": 60.0,
    },
    {
        "name": "Sugar",
        "hindi_name": "चीनी",
        "category": "Grocery",
        "quantity": 15.0,
        "unit": "kg",
        "low_stock_threshold": 5.0,
        "selling_price": 45.0,
    },
    {
        "name": "Milk",
        "hindi_name": "दूध",
        "category": "Dairy",
        "quantity": 25.0,
        "unit": "litre",
        "low_stock_threshold": 5.0,
        "selling_price": 60.0,
    },
    {
        "name": "Maggi",
        "hindi_name": "मैगी",
        "category": "Packaged Food",
        "quantity": 40.0,
        "unit": "packet",
        "low_stock_threshold": 10.0,
        "selling_price": 15.0,
    },
    {
        "name": "Biscuit",
        "hindi_name": "बिस्किट",
        "category": "Snacks",
        "quantity": 30.0,
        "unit": "packet",
        "low_stock_threshold": 8.0,
        "selling_price": 10.0,
    },
    {
        "name": "Oil",
        "hindi_name": "तेल",
        "category": "Grocery",
        "quantity": 12.0,
        "unit": "litre",
        "low_stock_threshold": 3.0,
        "selling_price": 140.0,
    },
    {
        "name": "Salt",
        "hindi_name": "नमक",
        "category": "Grocery",
        "quantity": 20.0,
        "unit": "kg",
        "low_stock_threshold": 5.0,
        "selling_price": 20.0,
    },
    {
        "name": "Tea",
        "hindi_name": "चाय",
        "category": "Beverages",
        "quantity": 8.0,
        "unit": "kg",
        "low_stock_threshold": 2.0,
        "selling_price": 250.0,
    },
    {
        "name": "Soap",
        "hindi_name": "साबुन",
        "category": "Personal Care",
        "quantity": 15.0,
        "unit": "piece",
        "low_stock_threshold": 5.0,
        "selling_price": 35.0,
    },
]

# Transliterated Hindi names for fuzzy matching
TRANSLITERATED_NAMES = {
    "Rice": ["chawal", "chaawal", "chaaval"],
    "Aata": ["aata", "atta"],
    "Sugar": ["cheeni", "chini"],
    "Milk": ["doodh", "dudh"],
    "Maggi": ["maggi"],
    "Biscuit": ["biscuit", "biskit"],
    "Oil": ["tel", "teil"],
    "Salt": ["namak"],
    "Tea": ["chai", "chaay"],
    "Soap": ["sabun", "saabun"],
}


async def seed_demo_data() -> None:
    """Insert demo products into empty database."""
    db = get_database()

    # Check if already seeded
    count = await db.fetchone("SELECT COUNT(*) as cnt FROM products")
    if count and count["cnt"] > 0:
        return

    for product in DEMO_PRODUCTS:
        await db.execute(
            """
            INSERT INTO products (name, hindi_name, category, quantity, unit, low_stock_threshold, selling_price)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                product["name"],
                product["hindi_name"],
                product["category"],
                product["quantity"],
                product["unit"],
                product["low_stock_threshold"],
                product["selling_price"],
            ),
        )
