
from app.database import SessionLocal
from app.models.entities import Task, User

db = SessionLocal()

try:
    rows = (
        db.query(Task, User)
        .outerjoin(User, Task.assigned_to == User.id)
        .filter(Task.title == "Implement User Authentication")
        .all()
    )

    print("\n========== TASK ASSIGNMENT CHECK ==========")
    print("Matching tasks:", len(rows))

    for task, user in rows:
        print("Task:", task.title)
        print("Status:", task.status)
        print("Assigned Developer:", user.full_name if user else "NOT FOUND")
        print("Developer Email:", user.email if user else "N/A")
        print("Assigned ID:", task.assigned_to)
        print("-------------------------------------------")

finally:
    db.close()
