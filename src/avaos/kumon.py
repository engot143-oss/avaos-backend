"""
Kumon-structured learning system for AVA OS.

Tracks:
- Daily concept selection (rotates through subjects)
- Mastery progress per concept (0-100%)
- Prerequisites and unlocking
- Spaced repetition scheduling
- Learning streaks
"""

from __future__ import annotations

import json
from dataclasses import dataclass, asdict
from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional


@dataclass
class ConceptProgress:
    """Track progress on a single concept."""
    concept_id: str
    subject: str
    name: str
    mastery_percent: float = 0.0
    attempts: int = 0
    correct_answers: int = 0
    last_practiced: Optional[str] = None
    unlocked: bool = False
    mastered: bool = False
    mastery_date: Optional[str] = None
    streak: int = 0
    days_since_practice: int = 0


@dataclass
class DailyTopic:
    """Today's selected concept for practice."""
    date: str
    concept_id: str
    subject: str
    concept_name: str
    difficulty_level: str
    estimated_time_min: int = 20
    status: str = "not_started"  # not_started, in_progress, completed
    score: float = 0.0


class KumonTracker:
    """Manages Kumon curriculum progress and daily topic selection."""

    def __init__(self, memory_dir: Path, curriculum_path: Path):
        self.memory_dir = memory_dir
        self.curriculum_path = curriculum_path
        self.progress_file = memory_dir / "kumon_progress.json"
        self.daily_topic_file = memory_dir / "kumon_daily.json"
        self.streak_file = memory_dir / "kumon_streak.json"

        self.curriculum = self._load_curriculum()
        self.progress = self._load_or_create_progress()
        self.streak_data = self._load_or_create_streak()

    def _load_curriculum(self) -> dict:
        """Load the Kumon curriculum."""
        with open(self.curriculum_path) as f:
            return json.load(f)

    def _load_or_create_progress(self) -> dict:
        """Load or initialize progress tracking."""
        if self.progress_file.exists():
            with open(self.progress_file) as f:
                return json.load(f)
        else:
            # Initialize all concepts as not started
            progress = {}
            for subject, info in self.curriculum["subjects"].items():
                for concept in info["concepts"]:
                    concept_id = concept["id"]
                    progress[concept_id] = {
                        "concept_id": concept_id,
                        "subject": subject,
                        "name": concept["name"],
                        "mastery_percent": 0.0,
                        "attempts": 0,
                        "correct_answers": 0,
                        "last_practiced": None,
                        "unlocked": len(concept["prerequisites"]) == 0,
                        "mastered": False,
                        "mastery_date": None,
                        "streak": 0,
                    }
            self._save_progress(progress)
            return progress

    def _load_or_create_streak(self) -> dict:
        """Load or initialize streak data."""
        if self.streak_file.exists():
            with open(self.streak_file) as f:
                return json.load(f)
        else:
            streak = {
                "current_streak": 0,
                "last_practice_date": None,
                "longest_streak": 0,
                "days_active": 0,
            }
            self._save_streak(streak)
            return streak

    def _save_progress(self, progress: dict = None) -> None:
        """Save progress to disk."""
        if progress is None:
            progress = self.progress
        self.progress_file.write_text(json.dumps(progress, indent=2))

    def _save_streak(self, streak: dict = None) -> None:
        """Save streak data to disk."""
        if streak is None:
            streak = self.streak_data
        self.streak_file.write_text(json.dumps(streak, indent=2))

    def get_next_unlocked_concept(self) -> Optional[dict]:
        """Get the next concept that should be practiced."""
        for subject, info in self.curriculum["subjects"].items():
            for concept in info["concepts"]:
                concept_id = concept["id"]
                if self.progress[concept_id]["unlocked"] and not self.progress[concept_id]["mastered"]:
                    return concept

        # If all mastered, return first concept for spaced repetition
        for subject, info in self.curriculum["subjects"].items():
            for concept in info["concepts"]:
                if self.progress[concept["id"]]["mastered"]:
                    return concept

        return None

    def select_daily_topic(self) -> Optional[DailyTopic]:
        """Select today's concept for practice."""
        today = datetime.now().date().isoformat()

        # Check if today's topic already selected
        if self.daily_topic_file.exists():
            with open(self.daily_topic_file) as f:
                daily = json.load(f)
                if daily["date"] == today:
                    return DailyTopic(**daily)

        # Select next unlocked concept
        concept = self.get_next_unlocked_concept()
        if not concept:
            return None

        # Find subject for this concept
        subject = None
        for subj, info in self.curriculum["subjects"].items():
            for c in info["concepts"]:
                if c["id"] == concept["id"]:
                    subject = subj
                    break

        daily_topic = DailyTopic(
            date=today,
            concept_id=concept["id"],
            subject=subject,
            concept_name=concept["name"],
            difficulty_level=concept["level"],
            estimated_time_min=concept["estimated_days"] * 20 // 7,
        )

        # Save daily topic
        self.daily_topic_file.write_text(json.dumps(asdict(daily_topic), indent=2))
        return daily_topic

    def record_attempt(self, concept_id: str, correct: bool, score: float) -> dict:
        """Record an attempt on a concept."""
        progress = self.progress[concept_id]
        progress["attempts"] += 1

        if correct:
            progress["correct_answers"] += 1

        # Calculate mastery percentage
        progress["mastery_percent"] = (progress["correct_answers"] / progress["attempts"]) * 100

        # Check if mastery threshold reached
        concept_info = self._get_concept_info(concept_id)
        if progress["mastery_percent"] >= concept_info["mastery_threshold"] and progress["attempts"] >= 5:
            progress["mastered"] = True
            progress["mastery_date"] = datetime.now().isoformat()
            self._unlock_dependent_concepts(concept_id)

        progress["last_practiced"] = datetime.now().isoformat()

        # Update streak
        self._update_streak()

        self._save_progress()
        return progress

    def _update_streak(self) -> None:
        """Update learning streak."""
        today = datetime.now().date()
        last_date_str = self.streak_data.get("last_practice_date")

        if last_date_str:
            last_date = datetime.fromisoformat(last_date_str).date()
            days_since = (today - last_date).days

            if days_since == 0:
                # Same day, no change
                pass
            elif days_since == 1:
                # Consecutive day, increment streak
                self.streak_data["current_streak"] += 1
                self.streak_data["days_active"] += 1
            else:
                # Streak broken, reset
                self.streak_data["current_streak"] = 1
                self.streak_data["days_active"] += 1
        else:
            # First practice
            self.streak_data["current_streak"] = 1
            self.streak_data["days_active"] = 1

        # Track longest streak
        if self.streak_data["current_streak"] > self.streak_data["longest_streak"]:
            self.streak_data["longest_streak"] = self.streak_data["current_streak"]

        self.streak_data["last_practice_date"] = today.isoformat()
        self._save_streak()

    def _unlock_dependent_concepts(self, concept_id: str) -> None:
        """Unlock concepts that depend on this one."""
        concept_info = self._get_concept_info(concept_id)

        for subject, info in self.curriculum["subjects"].items():
            for concept in info["concepts"]:
                if concept_id in concept.get("unlocks", []):
                    self.progress[concept["id"]]["unlocked"] = True

        self._save_progress()

    def _get_concept_info(self, concept_id: str) -> dict:
        """Get concept metadata from curriculum."""
        for subject, info in self.curriculum["subjects"].items():
            for concept in info["concepts"]:
                if concept["id"] == concept_id:
                    concept["subject"] = subject
                    return concept
        return {}

    def get_subject_progress(self, subject: str) -> dict:
        """Get overall progress for a subject."""
        subject_info = self.curriculum["subjects"].get(subject, {})
        concepts = subject_info.get("concepts", [])

        total_mastery = 0
        mastered_count = 0
        unlocked_count = 0

        for concept in concepts:
            concept_id = concept["id"]
            progress = self.progress.get(concept_id, {})

            if progress.get("mastered"):
                mastered_count += 1
            if progress.get("unlocked"):
                unlocked_count += 1

            total_mastery += progress.get("mastery_percent", 0)

        avg_mastery = total_mastery / len(concepts) if concepts else 0

        return {
            "subject": subject,
            "total_concepts": len(concepts),
            "mastered_concepts": mastered_count,
            "unlocked_concepts": unlocked_count,
            "average_mastery_percent": avg_mastery,
            "progress_percent": (mastered_count / len(concepts) * 100) if concepts else 0,
        }

    def get_all_progress(self) -> dict:
        """Get comprehensive progress report."""
        subject_progress = {}
        total_concepts = 0
        mastered_concepts = 0

        for subject in self.curriculum["subjects"].keys():
            subject_progress[subject] = self.get_subject_progress(subject)
            total_concepts += subject_progress[subject]["total_concepts"]
            mastered_concepts += subject_progress[subject]["mastered_concepts"]

        return {
            "generated_at": datetime.now().isoformat(),
            "total_concepts": total_concepts,
            "mastered_concepts": mastered_concepts,
            "overall_mastery_percent": (mastered_concepts / total_concepts * 100) if total_concepts > 0 else 0,
            "subjects": subject_progress,
            "streak": self.streak_data,
        }

    def get_mastery_report(self) -> list[dict]:
        """Get detailed mastery report for each concept."""
        report = []
        for concept_id, progress in self.progress.items():
            report.append({
                "concept_id": concept_id,
                "name": progress["name"],
                "subject": progress["subject"],
                "mastery_percent": progress["mastery_percent"],
                "mastered": progress["mastered"],
                "unlocked": progress["unlocked"],
                "attempts": progress["attempts"],
                "accuracy": (progress["correct_answers"] / progress["attempts"] * 100) if progress["attempts"] > 0 else 0,
            })
        return sorted(report, key=lambda x: x["mastery_percent"], reverse=True)
