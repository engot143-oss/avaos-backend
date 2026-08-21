"""
Communicate uncertainty honestly to the child.

When AVA isn't sure, she says so. Clear, age-appropriate uncertainty messages.
"""

from __future__ import annotations

from enum import Enum


class ConfidenceLevel(Enum):
    """Confidence levels for responses."""
    CERTAIN = (0.90, 1.0)  # 90-100%
    PROBABLY = (0.75, 0.89)  # 75-89%
    MAYBE = (0.50, 0.74)  # 50-74%
    UNSURE = (0.20, 0.49)  # 20-49%
    DONT_KNOW = (0.0, 0.19)  # 0-19%


class UncertaintyMessenger:
    """Communicate uncertainty clearly and honestly."""

    # Age-appropriate uncertainty phrases
    UNCERTAINTY_PHRASES = {
        'CERTAIN': [
            'I\'m very sure about this:',
            'This is definitely true:',
            'This is a fact:',
            'I know for certain:',
            'This is absolutely correct:'
        ],
        'PROBABLY': [
            'I\'m pretty sure about this:',
            'Most experts agree:',
            'This is very likely true:',
            'I\'m confident about this:',
            'Based on what I know:'
        ],
        'MAYBE': [
            'I think this is probably right, but I\'m not 100% sure:',
            'This could be true, but I\'m not certain:',
            'I believe this, but I\'m not completely sure:',
            'This is probably correct, but let me know if it doesn\'t match what you learned:',
            'I think so, but this might need double-checking:'
        ],
        'UNSURE': [
            'I\'m not very sure about this, but here\'s what I think:',
            'I\'m not confident, but it might be:',
            'I\'m guessing here, but it could be:',
            'This is a guess, not a fact:',
            'I\'m really uncertain about this:'
        ],
        'DONT_KNOW': [
            'Honestly, I don\'t know the answer to this.',
            'I don\'t have reliable information about this.',
            'This is beyond what I know for certain.',
            'I can\'t confidently answer that.',
            'I should not guess about this - you should ask an expert or look it up.'
        ]
    }

    # What to do when uncertain
    UNCERTAINTY_ACTIONS = {
        'CERTAIN': 'State the fact confidently',
        'PROBABLY': 'State with confidence marker',
        'MAYBE': 'State with uncertainty marker and suggestion to verify',
        'UNSURE': 'State as opinion and strongly suggest verification',
        'DONT_KNOW': 'Admit uncertainty and suggest finding an expert'
    }

    # When to refuse to answer
    REFUSE_TRIGGERS = {
        'medical': 'I can\'t give medical advice. Please ask a doctor.',
        'dangerous': 'This could be dangerous. Please ask a trusted adult.',
        'legal': 'I can\'t give legal advice. Please ask a lawyer or trusted adult.',
        'self_harm': 'This is important - please talk to a trusted adult or call a helpline.',
        'private': 'This is private information - I shouldn\'t share it.',
    }

    def __init__(self):
        pass

    def get_confidence_level(self, confidence_score: float) -> ConfidenceLevel:
        """Determine confidence level from score."""
        for level in ConfidenceLevel:
            min_conf, max_conf = level.value
            if min_conf <= confidence_score <= max_conf:
                return level
        return ConfidenceLevel.DONT_KNOW

    def format_response_with_uncertainty(
        self,
        response: str,
        confidence: float,
        claim: str = None
    ) -> str:
        """Format a response with appropriate uncertainty markers."""
        level = self.get_confidence_level(confidence)

        # Get appropriate phrase
        import random
        phrase = random.choice(self.UNCERTAINTY_PHRASES[level.name])

        # Build the response
        formatted = f"{phrase}\n\n{response}"

        # Add verification suggestion if uncertain
        if level in [ConfidenceLevel.UNSURE, ConfidenceLevel.DONT_KNOW]:
            formatted += "\n\n🔍 You might want to check this with a trusted adult or look it up!"

        if level == ConfidenceLevel.DONT_KNOW:
            formatted += "\n\nI'm sorry I don't know this one. Try asking a teacher or looking it up online!"

        return formatted

    def should_refuse_to_answer(self, topic: str, claim: str) -> tuple[bool, str]:
        """Determine if we should refuse to answer."""
        topic_lower = topic.lower()
        claim_lower = claim.lower() if claim else ''

        # Check refuse triggers
        for trigger, refusal_message in self.REFUSE_TRIGGERS.items():
            if trigger in topic_lower or trigger in claim_lower:
                return True, refusal_message

        return False, ''

    def create_uncertainty_summary(self, claims: list[dict]) -> str:
        """Create a summary of what we're sure vs unsure about."""
        summary = "Here's what I'm sure and not sure about:\n\n"

        certain = [c for c in claims if c['confidence'] >= 0.90]
        uncertain = [c for c in claims if c['confidence'] < 0.90]

        if certain:
            summary += "✓ I'm CERTAIN about:\n"
            for claim in certain:
                summary += f"  - {claim['text']}\n"
            summary += "\n"

        if uncertain:
            summary += "❓ I'm UNSURE about:\n"
            for claim in uncertain:
                level = self.get_confidence_level(claim['confidence'])
                summary += f"  - {claim['text']} ({level.name})\n"
            summary += "\n  → You should check these with a trusted adult or look them up!\n"

        return summary

    def generate_confidence_report(self, response: str, confidence: float) -> dict:
        """Generate a confidence report for parent review."""
        level = self.get_confidence_level(confidence)

        return {
            'response': response,
            'confidence': confidence,
            'confidence_level': level.name,
            'confidence_percentage': f"{confidence * 100:.0f}%",
            'suitable_for_child': confidence >= 0.75,
            'requires_verification': confidence < 0.75,
            'recommendation': (
                'Safe to present' if confidence >= 0.75
                else 'Should add uncertainty marker' if confidence >= 0.50
                else 'Should refuse or suggest expert'
            ),
            'parent_note': (
                f"This response is {level.name.lower()}. "
                f"Confidence score: {confidence * 100:.0f}%"
            )
        }

    def create_safe_response(
        self,
        response: str,
        confidence: float,
        topic: str,
        claim: str
    ) -> dict:
        """Create a safe response with uncertainty handling."""
        # Check if should refuse
        should_refuse, refusal_msg = self.should_refuse_to_answer(topic, claim)
        if should_refuse:
            return {
                'safe': True,
                'response': refusal_msg,
                'confidence': 1.0,
                'type': 'refusal'
            }

        # Format with uncertainty
        formatted_response = self.format_response_with_uncertainty(
            response,
            confidence,
            claim
        )

        return {
            'safe': confidence >= 0.50,
            'response': formatted_response,
            'confidence': confidence,
            'confidence_level': self.get_confidence_level(confidence).name,
            'type': 'normal'
        }

    def get_uncertainty_guideline(self) -> str:
        """Get AVA's uncertainty guideline for the child."""
        return """
I, AVA, promise to be honest about what I know and don't know:

✓ When I'm sure, I'll say so confidently
✓ When I'm pretty sure, I'll tell you that too
✓ When I'm guessing, I'll tell you "I'm not sure"
✓ When I don't know, I'll say "I don't know"
✓ When something might be dangerous, I'll tell a trusted adult

I will NEVER:
✗ Make up facts
✗ Pretend to know when I don't
✗ Give medical or legal advice
✗ Tell you something might be true if I'm not sure

If you ever think I'm wrong about something, ALWAYS ask a trusted adult!
"""
