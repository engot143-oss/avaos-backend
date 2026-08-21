"""
Memory system for AVA OS - persistent user context.

Stores conversation history, learned facts about the user (interests, goals,
past advice given), and context that AVA uses to personalize guidance. Not
the knowledge base (that's verified facts AVA teaches from) - this is what
AVA learns *about* the user.

Intentionally kept simple and file-based for now (JSON, no database) since
this is a personal system for one child, not a multi-user service. Each
conversation is appended; history is never deleted (immutable log).
"""

from __future__ import annotations

import json
from dataclasses import dataclass, asdict, field
from datetime import datetime
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class ConversationTurn:
    timestamp: str  # ISO8601
    role: str       # "user" | "assistant"
    text: str
    topic: str = ""  # "school" | "finance" | "life_skills" | etc.
    flagged_for_notification: bool = False


@dataclass(frozen=True)
class UserProfile:
    name: str
    age: int
    interests: tuple[str, ...] = field(default_factory=tuple)
    goals: tuple[str, ...] = field(default_factory=tuple)
    known_facts: dict[str, Any] = field(default_factory=dict)
    date_of_birth: str | None = None  # ISO format YYYY-MM-DD


class Memory:
    """Persistent memory for one user (the daughter)."""

    def __init__(self, memory_dir: Path):
        self.memory_dir = Path(memory_dir)
        self.memory_dir.mkdir(parents=True, exist_ok=True)
        self._profile_path = self.memory_dir / "profile.json"
        self._history_path = self.memory_dir / "conversation_history.jsonl"

    def load_or_create_profile(self, name: str, age: int, date_of_birth: str | None = None) -> UserProfile:
        """Load existing profile or create a new one."""
        if self._profile_path.exists():
            data = json.loads(self._profile_path.read_text())
            return UserProfile(
                name=data["name"],
                age=data["age"],
                interests=tuple(data.get("interests", [])),
                goals=tuple(data.get("goals", [])),
                known_facts=data.get("known_facts", {}),
                date_of_birth=data.get("date_of_birth"),
            )
        profile = UserProfile(name=name, age=age, date_of_birth=date_of_birth)
        self._save_profile(profile)
        return profile

    def _save_profile(self, profile: UserProfile) -> None:
        self._profile_path.write_text(
            json.dumps(
                {
                    "name": profile.name,
                    "age": profile.age,
                    "interests": list(profile.interests),
                    "goals": list(profile.goals),
                    "known_facts": profile.known_facts,
                    "date_of_birth": profile.date_of_birth,
                },
                indent=2,
            )
        )

    def update_profile(
        self, interests: tuple[str, ...] | None = None,
        goals: tuple[str, ...] | None = None,
        age: int | None = None,
        date_of_birth: str | None = None,
    ) -> UserProfile:
        """Update user profile (interests, goals, age, date of birth)."""
        data = json.loads(self._profile_path.read_text())
        if interests:
            data["interests"] = list(interests)
        if goals:
            data["goals"] = list(goals)
        if age is not None:
            data["age"] = age
        if date_of_birth:
            data["date_of_birth"] = date_of_birth
        self._profile_path.write_text(json.dumps(data, indent=2))
        return self.load_or_create_profile(data["name"], data["age"], data.get("date_of_birth"))

    def append_turn(self, turn: ConversationTurn) -> None:
        """Append a conversation turn to the immutable history log."""
        with open(self._history_path, "a") as f:
            f.write(json.dumps(asdict(turn)) + "\n")

    def load_history(self, limit: int | None = None) -> list[ConversationTurn]:
        """Load recent conversation history (newest first if limit is small)."""
        if not self._history_path.exists():
            return []
        lines = self._history_path.read_text().splitlines()
        turns = [ConversationTurn(**json.loads(line)) for line in lines if line.strip()]
        if limit:
            turns = turns[-limit:]  # most recent N turns
        return turns

    def recent_context(self, num_turns: int = 10) -> str:
        """Format recent conversation for context (for the chat interface
        to pass to the LLM)."""
        turns = self.load_history(limit=num_turns)
        if not turns:
            return ""
        lines = []
        for turn in turns:
            role = turn.role.capitalize()
            lines.append(f"{role}: {turn.text}")
        return "\n".join(lines)
