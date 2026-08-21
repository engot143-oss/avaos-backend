"""
Enhanced claim extraction and grounding for hallucination detection.

Extracts factual claims from text and verifies them against known sources.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from enum import Enum


class ClaimType(Enum):
    """Types of claims that need verification."""
    FACTUAL = 'factual'  # Can be true/false (Paris is capital of France)
    DEFINITION = 'definition'  # Word definitions (photosynthesis is...)
    PROCESS = 'process'  # How things work (to make pasta you...)
    OPINION = 'opinion'  # Subjective (chocolate is delicious)
    INSTRUCTION = 'instruction'  # How-to (to tie shoes, you...)


class VerificationLevel(Enum):
    """How critical it is to verify."""
    CRITICAL = 'critical'  # Medical, safety, financial advice
    HIGH = 'high'  # Historical facts, science facts
    MEDIUM = 'medium'  # General knowledge
    LOW = 'low'  # Opinions, subjective


@dataclass
class Claim:
    """A single factual claim extracted from text."""
    text: str
    claim_type: ClaimType
    verification_level: VerificationLevel
    subject: str  # What it's about (e.g., "photosynthesis", "Paris")
    is_verified: bool = False
    verification_sources: list[str] = None
    confidence: float = 0.0  # 0.0 to 1.0


class ClaimExtractor:
    """Extract factual claims from text for verification."""

    # Patterns for different claim types
    FACTUAL_INDICATORS = {
        'is': r'\b(\w+)\s+is\s+(.+?)(?:\.|,|;)',
        'are': r'\b(\w+)\s+are\s+(.+?)(?:\.|,|;)',
        'called': r'\b(.+?)\s+is\s+called\s+(\w+)',
        'means': r'\b(\w+)\s+means\s+(.+?)(?:\.|,|;)',
        'located': r'\b(.+?)\s+is\s+located\s+in\s+(.+?)(?:\.|,|;)',
        'capital': r'\bthe\s+capital\s+of\s+(\w+)\s+is\s+(\w+)',
        'discovered': r'\b(\w+)\s+discovered\s+(.+?)(?:\.|,|;)',
        'invented': r'\b(.+?)\s+was\s+invented\s+by\s+(.+?)(?:\.|,|;)',
        'temperature': r'\b(\w+)\s+freezes\s+at\s+(-?\d+)\s*°?([CF])',
        'measurement': r'\b(\d+)\s+(meters|feet|miles|kilometers)\s+equals\s+(\d+)\s+(\w+)',
    }

    # Critical topics requiring high verification
    CRITICAL_TOPICS = {
        'medical', 'health', 'medicine', 'disease', 'symptom', 'treatment',
        'safety', 'dangerous', 'toxic', 'poison', 'legal', 'law', 'illegal',
        'financial', 'money', 'investment', 'credit', 'loan', 'debt',
        'emotional', 'mental', 'suicide', 'depression', 'therapy'
    }

    def __init__(self):
        self.extracted_claims = []

    def extract_claims(self, text: str) -> list[Claim]:
        """Extract all factual claims from text."""
        claims = []

        # Extract factual claims using patterns
        for claim_type, pattern in self.FACTUAL_INDICATORS.items():
            matches = re.finditer(pattern, text, re.IGNORECASE)
            for match in matches:
                claim_text = match.group(0)
                subject = match.group(1) if match.groups() else 'unknown'

                # Determine verification level
                verification_level = self._determine_verification_level(text, subject)

                claim = Claim(
                    text=claim_text,
                    claim_type=ClaimType.FACTUAL,
                    verification_level=verification_level,
                    subject=subject
                )
                claims.append(claim)

        # Extract process/instruction claims
        process_claims = self._extract_processes(text)
        claims.extend(process_claims)

        # Extract definitions
        definition_claims = self._extract_definitions(text)
        claims.extend(definition_claims)

        self.extracted_claims = claims
        return claims

    def _determine_verification_level(self, text: str, subject: str) -> VerificationLevel:
        """Determine how critical it is to verify this claim."""
        text_lower = text.lower()
        subject_lower = subject.lower()

        # Check for critical keywords
        if any(keyword in text_lower for keyword in self.CRITICAL_TOPICS):
            return VerificationLevel.CRITICAL

        # Medical/health claims are always critical
        if any(word in subject_lower for word in ['health', 'medical', 'disease', 'medicine']):
            return VerificationLevel.CRITICAL

        # Financial claims are high priority
        if any(word in subject_lower for word in ['money', 'finance', 'investment', 'price']):
            return VerificationLevel.HIGH

        # Scientific facts are high priority
        if any(word in subject_lower for word in ['science', 'chemistry', 'physics', 'biology']):
            return VerificationLevel.HIGH

        # Historical facts are high priority
        if any(word in subject_lower for word in ['history', 'war', 'century', 'invented']):
            return VerificationLevel.HIGH

        return VerificationLevel.MEDIUM

    def _extract_processes(self, text: str) -> list[Claim]:
        """Extract process/how-to claims."""
        claims = []

        # Patterns: "To do X, you..." or "To make X, you..."
        process_pattern = r'to\s+(\w+)\s+(.+?),\s+you\s+(.+?)(?:\.|;)'
        matches = re.finditer(process_pattern, text, re.IGNORECASE)

        for match in matches:
            action = match.group(1)
            claim_text = match.group(0)

            claim = Claim(
                text=claim_text,
                claim_type=ClaimType.PROCESS,
                verification_level=VerificationLevel.MEDIUM,
                subject=f"how to {action}"
            )
            claims.append(claim)

        return claims

    def _extract_definitions(self, text: str) -> list[Claim]:
        """Extract definition claims."""
        claims = []

        # Patterns: "A X is a Y that..." or "X refers to..."
        def_pattern = r'\b(\w+)\s+(?:is\s+)?(?:a\s+)?(?:type\s+of\s+)?(.+?)(?:that|which)\s+(.+?)(?:\.|;)'
        matches = re.finditer(def_pattern, text, re.IGNORECASE)

        for match in matches:
            term = match.group(1)
            definition = match.group(2)
            claim_text = match.group(0)

            claim = Claim(
                text=claim_text,
                claim_type=ClaimType.DEFINITION,
                verification_level=VerificationLevel.MEDIUM,
                subject=term
            )
            claims.append(claim)

        return claims

    def assess_claim_rigor(self, claim: Claim) -> dict:
        """Assess how rigorous the verification needs to be."""
        rigor_scores = {
            VerificationLevel.CRITICAL: 95,  # Need 95%+ confidence
            VerificationLevel.HIGH: 85,      # Need 85%+ confidence
            VerificationLevel.MEDIUM: 75,    # Need 75%+ confidence
            VerificationLevel.LOW: 60        # Need 60%+ confidence
        }

        return {
            'claim': claim.text,
            'required_confidence': rigor_scores[claim.verification_level],
            'verification_level': claim.verification_level.value,
            'needs_manual_review': claim.verification_level in [VerificationLevel.CRITICAL, VerificationLevel.HIGH]
        }

    def flag_unverifiable_claims(self) -> list[Claim]:
        """Flag claims that cannot be verified (opinions, vague claims)."""
        unverifiable = []

        # Vague claims (too general)
        vague_patterns = [
            r'\b(maybe|perhaps|possibly|probably|likely)\s+',
            r'\b(some\s+people|many|a lot)\s+',
            r'\b(in my opinion|i think|i believe)\s+'
        ]

        for claim in self.extracted_claims:
            for pattern in vague_patterns:
                if re.search(pattern, claim.text, re.IGNORECASE):
                    unverifiable.append(claim)
                    break

        return unverifiable
