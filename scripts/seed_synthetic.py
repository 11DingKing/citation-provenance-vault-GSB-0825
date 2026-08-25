import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.db import SessionLocal
from app.seed import seed_synthetic


def main() -> None:
    db = SessionLocal()
    try:
        result = seed_synthetic(db)
        print(result)
    finally:
        db.close()


if __name__ == "__main__":
    main()
