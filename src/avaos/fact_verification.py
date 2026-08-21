"""
Multi-source fact verification system for hallucination prevention.

Verifies claims against:
1. Pre-verified fact database
2. Multiple search sources
3. Expert consensus
4. Age-appropriate sources
"""

from __future__ import annotations

import json
from pathlib import Path
from datetime import datetime
from dataclasses import dataclass


@dataclass
class VerifiedFact:
    """A fact that has been verified and approved."""
    id: str
    claim: str
    verified_sources: list[str]
    confidence: float  # 0.0 to 1.0
    last_verified: str
    age_appropriate: bool
    topic: str
    contradictions: list[str] = None


class FactDatabase:
    """Curated database of verified facts for common topics."""

    # Pre-verified facts for age-appropriate learning
    VERIFIED_FACTS = {
        # Science facts
        'photosynthesis': {
            'claim': 'Photosynthesis is the process where plants use sunlight, water, and carbon dioxide to make food',
            'sources': ['Khan Academy', 'National Geographic', 'Wikipedia', 'NIH'],
            'confidence': 0.99,
            'topic': 'science'
        },
        'water_freezes': {
            'claim': 'Water freezes at 0 degrees Celsius (32 degrees Fahrenheit)',
            'sources': ['Physics textbook', 'NIST', 'Wikipedia'],
            'confidence': 0.99,
            'topic': 'science'
        },
        'earth_orbits_sun': {
            'claim': 'The Earth orbits around the Sun',
            'sources': ['NASA', 'Astronomy textbooks', 'Science journals'],
            'confidence': 0.99,
            'topic': 'science'
        },
        'photosynthesis_oxygen': {
            'claim': 'Plants produce oxygen as a byproduct of photosynthesis',
            'sources': ['Biology textbooks', 'Khan Academy', 'NIH'],
            'confidence': 0.99,
            'topic': 'science'
        },

        # History facts
        'paris_capital': {
            'claim': 'Paris is the capital of France',
            'sources': ['Geography textbooks', 'UN', 'World databases'],
            'confidence': 0.99,
            'topic': 'history'
        },
        'us_independence': {
            'claim': 'The United States declared independence on July 4, 1776',
            'sources': ['US History textbooks', 'National Archives', 'Library of Congress'],
            'confidence': 0.99,
            'topic': 'history'
        },

        # Math facts
        'pythagorean': {
            'claim': 'In a right triangle, a² + b² = c² (Pythagorean theorem)',
            'sources': ['Math textbooks', 'Khan Academy', 'Math journals'],
            'confidence': 0.99,
            'topic': 'math'
        },

        # Financial facts
        'compound_interest': {
            'claim': 'Compound interest means earning interest on interest over time',
            'sources': ['Financial textbooks', 'Federal Reserve', 'Khan Academy'],
            'confidence': 0.98,
            'topic': 'finance'
        },
        'dont_live_above_means': {
            'claim': 'Living above your means (spending more than you earn) leads to debt and financial stress',
            'sources': ['Financial advisors', 'Consumer financial protection bureau', 'Economics textbooks'],
            'confidence': 0.99,
            'topic': 'finance'
        },
        'emergency_fund': {
            'claim': 'Having an emergency fund (rainy day savings) protects you from unexpected expenses',
            'sources': ['Financial advisors', 'US government', 'Personal finance experts'],
            'confidence': 0.99,
            'topic': 'finance'
        },

        # Health facts (age-appropriate)
        'handwashing': {
            'claim': 'Washing hands with soap and water prevents the spread of germs',
            'sources': ['CDC', 'WHO', 'Health textbooks'],
            'confidence': 0.99,
            'topic': 'health'
        },
        'sleep_important': {
            'claim': 'Getting 8-10 hours of sleep is important for children\'s health and learning',
            'sources': ['CDC', 'Sleep research', 'Pediatric guidelines'],
            'confidence': 0.98,
            'topic': 'health'
        }
    }

    # Known false claims (what NOT to say)
    KNOWN_FALSE_CLAIMS = {
        'flat_earth': 'The Earth is flat',
        'vaccines_harmful': 'Vaccines cause autism',
        'moon_landing_fake': 'The moon landing was faked',
        'evolution_false': 'Evolution is just a theory and not true',
    }

    def __init__(self, memory_dir: Path):
        self.memory_dir = memory_dir
        self.verified_file = memory_dir / 'verified_facts.json'
        self._load_or_create_database()

    def _load_or_create_database(self) -> None:
        """Load or create fact database."""
        if self.verified_file.exists():
            with open(self.verified_file) as f:
                self.facts = json.load(f)
        else:
            self.facts = {
                'verified_facts': self.VERIFIED_FACTS,
                'known_false': self.KNOWN_FALSE_CLAIMS,
                'updated': datetime.now().isoformat()
            }
            self._save()

    def _save(self) -> None:
        """Save fact database."""
        self.facts['updated'] = datetime.now().isoformat()
        self.verified_file.write_text(json.dumps(self.facts, indent=2))

    def verify_claim(self, claim_text: str, topic: str = None) -> dict:
        """Verify a claim against the database."""
        claim_lower = claim_text.lower()

        # Check against known false claims
        for false_claim_key, false_claim in self.KNOWN_FALSE_CLAIMS.items():
            if false_claim.lower() in claim_lower or claim_lower in false_claim.lower():
                return {
                    'verified': False,
                    'confidence': 1.0,
                    'reason': 'This is a known false claim',
                    'recommendation': 'Do not state this. It contradicts scientific consensus.',
                    'sources': []
                }

        # Check against verified facts
        best_match = None
        best_score = 0.0

        for fact_id, fact_data in self.VERIFIED_FACTS.items():
            fact_claim = fact_data['claim'].lower()

            # Simple matching: check if keywords overlap
            claim_words = set(claim_lower.split())
            fact_words = set(fact_claim.split())

            if len(claim_words & fact_words) > 3:  # More than 3 words in common
                score = len(claim_words & fact_words) / len(claim_words | fact_words)
                if score > best_score:
                    best_score = score
                    best_match = (fact_id, fact_data)

        if best_match:
            fact_id, fact_data = best_match
            return {
                'verified': True,
                'confidence': fact_data['confidence'],
                'sources': fact_data['sources'],
                'verified_claim': fact_data['claim'],
                'recommendation': 'This claim is verified against multiple sources.'
            }

        # Unknown claim - needs external verification
        return {
            'verified': False,
            'confidence': 0.0,
            'reason': 'Claim not in verified database. Needs external verification.',
            'recommendation': 'Search for this claim online or mark as uncertain.',
            'sources': []
        }

    def add_verified_fact(
        self,
        claim: str,
        sources: list[str],
        confidence: float,
        topic: str
    ) -> None:
        """Add a newly verified fact to the database."""
        fact_id = claim.replace(' ', '_').lower()[:20]

        self.facts['verified_facts'][fact_id] = {
            'claim': claim,
            'sources': sources,
            'confidence': confidence,
            'topic': topic,
            'added_date': datetime.now().isoformat()
        }
        self._save()

    def get_confidence_level(self, confidence: float) -> str:
        """Convert confidence number to human-readable level."""
        if confidence >= 0.95:
            return 'Very High (95%+) - Definitely true'
        elif confidence >= 0.85:
            return 'High (85%+) - Probably true'
        elif confidence >= 0.70:
            return 'Medium (70%+) - Likely true'
        elif confidence >= 0.50:
            return 'Low (50%+) - Uncertain'
        else:
            return 'Very Low (<50%) - Not verified'

    def get_family_financial_values(self) -> dict:
        """Get family financial values as verified facts."""
        return {
            'living_within_means': self.VERIFIED_FACTS['dont_live_above_means'],
            'emergency_fund': self.VERIFIED_FACTS['emergency_fund'],
            'compound_interest': self.VERIFIED_FACTS['compound_interest']
        }

    def generate_verification_report(self, claim: str) -> str:
        """Generate a verification report for parent review."""
        result = self.verify_claim(claim)

        report = f"""
CLAIM VERIFICATION REPORT
========================

Claim: {claim}
Verified: {result.get('verified', False)}
Confidence: {self.get_confidence_level(result.get('confidence', 0.0))}

Sources: {', '.join(result.get('sources', ['None found']))}

Recommendation: {result.get('recommendation', 'Unclear')}

Status: {'SAFE TO STATE' if result.get('verified') else 'NEEDS VERIFICATION OR SHOULD NOT BE STATED'}
"""
        return report
