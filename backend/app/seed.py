"""Minimal seeding helper to create a demo project."""

from app.db.session import SessionLocal
from app.db import models


def seed():
    db = SessionLocal()
    try:
        project = models.Project(name="EnergyGuard Demo Project", description="Sample project for AI Act flow")
        db.add(project)
        db.commit()
        db.refresh(project)
        print(f"Created project: {project.id}")
    finally:
        db.close()


if __name__ == "__main__":
    seed()
