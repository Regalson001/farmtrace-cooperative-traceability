
from app.database import init_db, SessionLocal
from app.models import Farmer


SAMPLE_FARMERS = [

    {
        "farmer_code": "KIR-001",
        "full_name": "Mary Wanjiku",
        "phone": "+254700000001",
        "cooperative": "Highland Avocado Cooperative",
        "farm_name": "Kiamwangi Plot 01",
        "latitude": -0.4201,
        "longitude": 37.0501,
    },

    {
        "farmer_code": "KIR-002",
        "full_name": "Peter Mwangi",
        "phone": "+254700000002",
        "cooperative": "Highland Avocado Cooperative",
        "farm_name": "Kiamwangi Plot 02",
        "latitude": -0.4251,
        "longitude": 37.0551,
    },

    {
        "farmer_code": "EMB-001",
        "full_name": "Jane Njeri",
        "phone": "+254700000003",
        "cooperative": "Mount Kenya Growers",
        "farm_name": "Runyenjes Farm",
        "latitude": -0.4167,
        "longitude": 37.5667,
    },

    {
        "farmer_code": "MER-001",
        "full_name": "James Mutua",
        "phone": "+254700000004",
        "cooperative": "Meru Export Farmers",
        "farm_name": "Imenti Farm",
        "latitude": 0.0500,
        "longitude": 37.6500,
    },

    {
        "farmer_code": "KIR-003",
        "full_name": "Grace Wambui",
        "phone": "+254700000005",
        "cooperative": "Highland Avocado Cooperative",
        "farm_name": "Kiamwangi Plot 03",
        "latitude": -0.4301,
        "longitude": 37.0601,
    },

]


def seed_database():

    init_db()

    db = SessionLocal()

    try:

        created = 0

        for farmer_data in SAMPLE_FARMERS:

            existing = (
                db.query(Farmer)
                .filter_by(
                    farmer_code=farmer_data["farmer_code"]
                )
                .first()
            )

            if existing:
                continue

            farmer = Farmer(**farmer_data)

            db.add(farmer)

            created += 1

        db.commit()

        print("--------------------------------")
        print("FARMTRACE DATABASE INITIALIZED")
        print("--------------------------------")
        print(f"New farmers added: {created}")
        print("Sample data is ready.")

    except Exception as error:

        db.rollback()

        print(f"Database seeding failed: {error}")

        raise

    finally:

        db.close()


if __name__ == "__main__":
    seed_database()
