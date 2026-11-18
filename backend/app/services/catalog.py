from sqlalchemy.orm import Session

from app.models.tables import Category, Subcategory

CATALOG = {
    "Food & Groceries": ["Dining Out", "Groceries"],
    "Home & Living": ["Maintenance", "Rent", "Shopping"],
    "Household Help": ["Cook", "Driver", "Gardener", "Housekeeper"],
    "Transport": ["Fuel", "Public Transport"],
    "Utilities": ["Electricity", "Gas", "Internet", "Water"],
}


def seed_catalog(db: Session, household_id):
    for name, children in CATALOG.items():
        category = Category(household_id=household_id, name=name)
        db.add(category)
        db.flush()
        for child in children:
            db.add(Subcategory(household_id=household_id, category_id=category.id, name=child))
