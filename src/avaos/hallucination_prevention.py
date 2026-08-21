"""
Complete hallucination prevention system.

Integrates claim extraction, verification, and uncertainty communication.
Multi-stage pipeline to prevent false information.
"""

from __future__ import annotations

import json
from pathlib import Path
from datetime import datetime


class HallucinationPreventionPipeline:
    """Complete pipeline for preventing hallucinations."""

    def __init__(self, memory_dir: Path, curriculum_path: Path):
        self.memory_dir = memory_dir
        self.curriculum_path = curriculum_path
        self.log_file = memory_dir / 'hallucination_checks.jsonl'
        self.memory_dir.mkdir(parents=True, exist_ok=True)

    def analyze_response(
        self,
        response: str,
        topic: str,
        age: int = 10
    ) -> dict:
        """
        Comprehensive hallucination analysis of a response.

        Returns: {
            'safe': bool,
            'confidence': 0.0-1.0,
            'issues': [list of problems],
            'verified_claims': [list of verified claims],
            'unverified_claims': [list of needs verification],
            'recommendations': [what to do],
            'safe_response': formatted response
        }
        """
        from .claim_extractor import ClaimExtractor
        from .fact_verification import FactDatabase
        from .uncertainty_communication import UncertaintyMessenger

        extractor = ClaimExtractor()
        fact_db = FactDatabase(self.memory_dir)
        messenger = UncertaintyMessenger()

        # Step 1: Extract claims
        claims = extractor.extract_claims(response)

        # Step 2: Verify each claim
        verified_claims = []
        unverified_claims = []
        issues = []

        for claim in claims:
            verification = fact_db.verify_claim(claim.text, topic)

            if verification['verified']:
                verified_claims.append({
                    'claim': claim.text,
                    'confidence': verification['confidence'],
                    'sources': verification.get('sources', [])
                })
            else:
                unverified_claims.append({
                    'claim': claim.text,
                    'confidence': verification['confidence'],
                    'reason': verification.get('reason', 'Not verified')
                })

                # Flag as issue if confidence too low
                if verification['confidence'] < 0.50:
                    issues.append({
                        'type': 'unverified_claim',
                        'severity': 'high' if claim.verification_level.value == 'critical' else 'medium',
                        'claim': claim.text,
                        'reason': verification.get('reason')
                    })

        # Step 3: Check for refusals
        should_refuse, refusal_msg = messenger.should_refuse_to_answer(topic, response)
        if should_refuse:
            issues.append({
                'type': 'topic_refusal',
                'severity': 'critical',
                'reason': refusal_msg
            })

        # Step 4: Calculate overall confidence
        if verified_claims and not unverified_claims:
            overall_confidence = 0.95
        elif verified_claims:
            avg_verified = sum(c['confidence'] for c in verified_claims) / len(verified_claims)
            unverified_count = len(unverified_claims)
            overall_confidence = avg_verified * (1 - (unverified_count / (len(verified_claims) + unverified_count)))
        elif unverified_claims:
            avg_unverified = sum(c['confidence'] for c in unverified_claims) / len(unverified_claims)
            overall_confidence = avg_unverified
        else:
            overall_confidence = 0.50  # No claims to verify

        # Step 5: Determine if safe
        is_safe = overall_confidence >= 0.70 and not should_refuse

        # Step 6: Generate recommendations
        recommendations = []
        if overall_confidence < 0.70:
            recommendations.append('Add uncertainty marker')
        if unverified_claims:
            recommendations.append(f'Verify {len(unverified_claims)} unverified claim(s)')
        if should_refuse:
            recommendations.append('Refuse to answer - sensitive topic')

        # Step 7: Create safe response
        if should_refuse:
            safe_response = refusal_msg
        else:
            safe_response = messenger.format_response_with_uncertainty(
                response,
                overall_confidence,
                topic
            )

        # Log the check
        self._log_hallucination_check({
            'timestamp': datetime.now().isoformat(),
            'topic': topic,
            'child_age': age,
            'response_preview': response[:100],
            'overall_confidence': overall_confidence,
            'is_safe': is_safe,
            'issues_count': len(issues),
            'verified_claims': len(verified_claims),
            'unverified_claims': len(unverified_claims)
        })

        return {
            'safe': is_safe,
            'confidence': overall_confidence,
            'issues': issues,
            'verified_claims': verified_claims,
            'unverified_claims': unverified_claims,
            'recommendations': recommendations,
            'safe_response': safe_response,
            'parent_report': self._generate_parent_report(
                response,
                overall_confidence,
                verified_claims,
                unverified_claims,
                issues
            )
        }

    def _log_hallucination_check(self, check_data: dict) -> None:
        """Log the hallucination check for auditing."""
        with open(self.log_file, 'a') as f:
            f.write(json.dumps(check_data) + '\n')

    def _generate_parent_report(
        self,
        response: str,
        confidence: float,
        verified: list,
        unverified: list,
        issues: list
    ) -> str:
        """Generate a report for parent review."""
        report = f"""
HALLUCINATION PREVENTION REPORT
===============================

Response: {response[:200]}...

Overall Confidence: {confidence * 100:.0f}%
Status: {'SAFE' if confidence >= 0.70 else 'NEEDS REVIEW'}

Verified Claims: {len(verified)}
{chr(10).join(f"  ✓ {c['claim']}" for c in verified[:5])}

Unverified Claims: {len(unverified)}
{chr(10).join(f"  ❓ {c['claim']}" for c in unverified[:5])}

Issues Detected: {len(issues)}
{chr(10).join(f"  ⚠ {i['type']}: {i.get('reason', '')}" for i in issues[:5])}

Parent Action: {'Approve response' if confidence >= 0.70 else 'Review before sending'}
"""
        return report

    def get_hallucination_stats(self, days: int = 7) -> dict:
        """Get hallucination prevention statistics."""
        if not self.log_file.exists():
            return {
                'total_checks': 0,
                'safe_responses': 0,
                'unsafe_responses': 0,
                'avg_confidence': 0.0
            }

        import json
        checks = []

        with open(self.log_file) as f:
            for line in f:
                if line.strip():
                    checks.append(json.loads(line))

        # Filter by date
        from datetime import timedelta
        cutoff = (datetime.now() - timedelta(days=days)).isoformat()
        recent_checks = [c for c in checks if c.get('timestamp', '') >= cutoff]

        total = len(recent_checks)
        safe = sum(1 for c in recent_checks if c['is_safe'])
        unsafe = total - safe
        avg_conf = (sum(c['overall_confidence'] for c in recent_checks) / total) if total > 0 else 0

        return {
            'period_days': days,
            'total_checks': total,
            'safe_responses': safe,
            'unsafe_responses': unsafe,
            'avg_confidence': avg_conf,
            'safety_rate': f"{(safe / total * 100):.0f}%" if total > 0 else "N/A"
        }
