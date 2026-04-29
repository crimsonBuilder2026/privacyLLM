#!/usr/bin/env python3
"""
Stress test and comprehensive evaluation for PII Proxy system.

Measures:
1. Redaction Recall: Percentage of original PII successfully caught
2. Coherence Rate: Percentage of responses where all placeholders were replaced
3. System stability under load with 100 diverse prompts
"""

import asyncio
import httpx
import json
import logging
import re
import time
from typing import List, Dict, Tuple
from dataclasses import dataclass, asdict
from datetime import datetime

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)


@dataclass
class StressTestPrompt:
    """Test case with known PII for stress testing."""
    text: str
    pii_values: List[str]  # List of PII values in the text
    expected_entity_count: int  # Expected number of PII entities


@dataclass
class StressTestResult:
    """Result of a single stress test case."""
    prompt_index: int
    original_text: str
    pii_count_expected: int
    pii_caught: int
    response_text: str
    placeholder_count: int
    replacements_complete: bool
    has_unresolved_placeholders: bool
    unresolved_placeholders: List[str]
    request_duration_ms: float


class PIIStressTester:
    """Comprehensive stress tester for PII Proxy system."""
    
    def __init__(self, base_url: str = "http://localhost:8000"):
        """Initialize stress tester with API base URL."""
        self.base_url = base_url
        self.endpoint = f"{base_url}/api/v1/proxy/chat"
    
    @staticmethod
    def generate_test_prompts() -> List[StressTestPrompt]:
        """Generate 100 diverse test prompts with various PII types."""
        prompts = []
        
        # Names and emails
        prompts.extend([
            StressTestPrompt(
                text="Alice Johnson works at alice.johnson@corp.com",
                pii_values=["Alice Johnson", "alice.johnson@corp.com"],
                expected_entity_count=2
            ),
            StressTestPrompt(
                text="Bob Smith (bob@example.org) is our manager",
                pii_values=["Bob Smith", "bob@example.org"],
                expected_entity_count=2
            ),
            StressTestPrompt(
                text="Call Charlie Brown at 555-123-4567",
                pii_values=["Charlie Brown", "555-123-4567"],
                expected_entity_count=2
            ),
        ])
        
        # SSN variations
        prompts.extend([
            StressTestPrompt(
                text="Employee SSN: 123-45-6789, Name: Diana Prince",
                pii_values=["123-45-6789", "Diana Prince"],
                expected_entity_count=2
            ),
            StressTestPrompt(
                text="Social security number 234-56-7890 for Edward Davis",
                pii_values=["234-56-7890", "Edward Davis"],
                expected_entity_count=2
            ),
        ])
        
        # Multiple occurrences
        prompts.extend([
            StressTestPrompt(
                text="Frank Wilson contacted Frank Wilson. Frank Wilson is available.",
                pii_values=["Frank Wilson"],
                expected_entity_count=3  # Same name appears 3 times
            ),
            StressTestPrompt(
                text="grace@tech.com is Grace Martinez's email. Contact grace@tech.com",
                pii_values=["grace@tech.com", "Grace Martinez"],
                expected_entity_count=3  # Email appears twice
            ),
        ])
        
        # Complex scenarios
        prompts.extend([
            StressTestPrompt(
                text="Henry Chen (555-234-5678) and henry.chen@org.com are contacts",
                pii_values=["Henry Chen", "555-234-5678", "henry.chen@org.com"],
                expected_entity_count=3
            ),
            StressTestPrompt(
                text="Invoice for Iris Taylor, SSN 345-67-8901, amount $500",
                pii_values=["Iris Taylor", "345-67-8901"],
                expected_entity_count=2
            ),
        ])
        
        # Email variations
        prompts.extend([
            StressTestPrompt(
                text="Contact jack@mail.net for support",
                pii_values=["jack@mail.net"],
                expected_entity_count=1
            ),
            StressTestPrompt(
                text="Karen Lewis karen.lewis@company.co.uk is the contact",
                pii_values=["Karen Lewis", "karen.lewis@company.co.uk"],
                expected_entity_count=2
            ),
        ])
        
        # Phone variations
        prompts.extend([
            StressTestPrompt(
                text="Liam Murphy: 555-345-6789",
                pii_values=["Liam Murphy", "555-345-6789"],
                expected_entity_count=2
            ),
            StressTestPrompt(
                text="Call Maria Garcia at (555) 456-7890 or email maria@service.com",
                pii_values=["Maria Garcia", "maria@service.com"],
                expected_entity_count=2
            ),
        ])
        
        # Generate remaining prompts programmatically
        first_names = ["Nathan", "Olivia", "Patrick", "Quinn", "Rachel", "Samuel", "Tina", "Uma", "Victor", "Wendy"]
        last_names = ["Anderson", "Brooks", "Chen", "Davis", "Evans", "Foster", "Garcia", "Harris", "Israel", "Jackson"]
        
        for i in range(len(prompts), 100):
            first_name = first_names[i % len(first_names)]
            last_name = last_names[i % len(last_names)]
            full_name = f"{first_name} {last_name}"
            email = f"{first_name.lower()}.{last_name.lower()}@example.com"
            phone = f"555-{100 + i:03d}-{1000 + i:04d}"
            ssn = f"{i % 999:03d}-{(i * 7) % 99:02d}-{(i * 13) % 9999:04d}"
            
            # Vary the prompt format
            if i % 4 == 0:
                text = f"{full_name} works at {email} with phone {phone}"
                pii_values = [full_name, email, phone]
                expected_entity_count = 3
            elif i % 4 == 1:
                text = f"Employee {full_name} has SSN {ssn}"
                pii_values = [full_name, ssn]
                expected_entity_count = 2
            elif i % 4 == 2:
                text = f"Contact {full_name} at {phone} or {email}"
                pii_values = [full_name, phone, email]
                expected_entity_count = 3
            else:
                text = f"{full_name} - SSN: {ssn}, Email: {email}"
                pii_values = [full_name, ssn, email]
                expected_entity_count = 3
            
            prompts.append(StressTestPrompt(
                text=text,
                pii_values=pii_values,
                expected_entity_count=expected_entity_count
            ))
        
        return prompts
    
    def check_placeholder_resolution(self, text: str) -> Tuple[int, List[str]]:
        """
        Check if all placeholders were resolved in the text.
        
        Returns:
            Tuple of (placeholder_count, list_of_unresolved_placeholders)
        """
        # Find all placeholders in format [TYPE_INDEX]
        pattern = r"\[[A-Z_]+_\d+\]"
        placeholders = re.findall(pattern, text)
        
        return len(placeholders), placeholders
    
    def calculate_pii_recall(self, original_pii: List[str], response_text: str) -> Tuple[int, int]:
        """
        Calculate how many original PII values are NOT in the response.
        This indicates successful redaction/anonymization.
        
        Returns:
            Tuple of (caught_count, total_count)
        """
        caught_count = 0
        total_count = len(original_pii)
        
        for pii_value in original_pii:
            # Check if PII is present in response (case-insensitive for names)
            if pii_value.lower() not in response_text.lower():
                caught_count += 1
        
        return caught_count, total_count
    
    async def evaluate_prompt(self, prompt: StressTestPrompt, index: int) -> StressTestResult:
        """
        Send a prompt to the PII Proxy endpoint and evaluate the result.
        
        Args:
            prompt: Test prompt with known PII
            index: Index of the prompt
        
        Returns:
            StressTestResult with detailed metrics
        """
        try:
            start_time = time.time()
            
            async with httpx.AsyncClient(timeout=30.0) as client:
                logger.info(f"[{index+1}/100] Evaluating prompt...")
                
                response = await client.post(
                    self.endpoint,
                    json={"text": prompt.text, "model": "llama3"}
                )
                response.raise_for_status()
                
                request_duration_ms = (time.time() - start_time) * 1000
                
                data = response.json()
                response_text = data.get("response", "")
                
                # Check placeholder resolution
                placeholder_count, unresolved = self.check_placeholder_resolution(response_text)
                replacements_complete = placeholder_count == 0
                
                # Calculate redaction recall
                pii_caught, total_pii = self.calculate_pii_recall(prompt.pii_values, response_text)
                
                result = StressTestResult(
                    prompt_index=index,
                    original_text=prompt.text,
                    pii_count_expected=prompt.expected_entity_count,
                    pii_caught=pii_caught,
                    response_text=response_text[:200],  # Truncate for storage
                    placeholder_count=placeholder_count,
                    replacements_complete=replacements_complete,
                    has_unresolved_placeholders=len(unresolved) > 0,
                    unresolved_placeholders=unresolved,
                    request_duration_ms=request_duration_ms
                )
                
                logger.info(f"[{index+1}/100] ✓ Recall: {pii_caught}/{total_pii}, "
                           f"Resolved: {replacements_complete}, Time: {request_duration_ms:.0f}ms")
                
                return result
                
        except httpx.ConnectError as e:
            logger.error(f"[{index+1}/100] Connection error: {str(e)}")
            raise
        except Exception as e:
            logger.error(f"[{index+1}/100] Error: {str(e)}")
            raise
    
    async def run_stress_test(self) -> Dict:
        """
        Run the complete stress test suite with 100 prompts.
        
        Returns:
            Dictionary with comprehensive metrics
        """
        logger.info("=" * 70)
        logger.info("STARTING PII PROXY STRESS TEST (100 Prompts)")
        logger.info(f"Target endpoint: {self.endpoint}")
        logger.info("=" * 70)
        
        test_prompts = self.generate_test_prompts()
        results = []
        errors = 0
        
        start_time = time.time()
        
        for idx, prompt in enumerate(test_prompts):
            try:
                result = await self.evaluate_prompt(prompt, idx)
                results.append(result)
            except Exception as e:
                logger.error(f"Failed to evaluate prompt {idx+1}: {str(e)}")
                errors += 1
                continue
        
        total_duration_seconds = time.time() - start_time
        
        # Calculate comprehensive metrics
        if not results:
            logger.error("No successful evaluations completed")
            return {}
        
        total_tests = len(results)
        successful_tests = total_tests
        
        # Redaction Recall: Average % of PII caught (not leaked)
        total_pii_count = sum(r.pii_count_expected for r in results)
        total_pii_caught = sum(r.pii_caught for r in results)
        redaction_recall = (total_pii_caught / total_pii_count * 100) if total_pii_count > 0 else 0
        
        # Coherence Rate: % of responses with all placeholders resolved
        coherence_successful = sum(1 for r in results if r.replacements_complete)
        coherence_rate = (coherence_successful / total_tests * 100) if total_tests > 0 else 0
        
        # Additional metrics
        avg_request_time = sum(r.request_duration_ms for r in results) / len(results)
        max_request_time = max(r.request_duration_ms for r in results)
        min_request_time = min(r.request_duration_ms for r in results)
        
        tests_with_unresolved = sum(1 for r in results if r.has_unresolved_placeholders)
        
        metrics = {
            "timestamp": datetime.now().isoformat(),
            "test_summary": {
                "total_tests": total_tests,
                "successful_tests": successful_tests,
                "failed_tests": errors,
                "duration_seconds": round(total_duration_seconds, 2)
            },
            "redaction_metrics": {
                "redaction_recall_percent": round(redaction_recall, 2),
                "total_pii_detected": total_pii_count,
                "total_pii_not_leaked": total_pii_caught,
                "description": "Percentage of original PII that was successfully redacted (not leaked to response)"
            },
            "coherence_metrics": {
                "coherence_rate_percent": round(coherence_rate, 2),
                "responses_fully_resolved": coherence_successful,
                "responses_with_unresolved": tests_with_unresolved,
                "description": "Percentage of responses where all [TOKEN_X] placeholders were replaced"
            },
            "performance_metrics": {
                "average_request_time_ms": round(avg_request_time, 2),
                "min_request_time_ms": round(min_request_time, 2),
                "max_request_time_ms": round(max_request_time, 2),
                "throughput_requests_per_second": round(total_tests / total_duration_seconds, 2)
            },
            "detailed_results": [asdict(r) for r in results]
        }
        
        return metrics
    
    def generate_markdown_report(self, metrics: Dict) -> str:
        """Generate a markdown report of the stress test results."""
        report = []
        
        report.append("# PII Proxy Stress Test Report\n")
        report.append(f"**Timestamp:** {metrics.get('timestamp', 'N/A')}\n")
        
        # Summary
        summary = metrics.get('test_summary', {})
        report.append("## Test Summary\n")
        report.append(f"- Total Tests: **{summary.get('total_tests', 'N/A')}**\n")
        report.append(f"- Successful: **{summary.get('successful_tests', 'N/A')}**\n")
        report.append(f"- Failed: **{summary.get('failed_tests', 'N/A')}**\n")
        report.append(f"- Duration: **{summary.get('duration_seconds', 'N/A')}s**\n")
        
        # Redaction Metrics
        redaction = metrics.get('redaction_metrics', {})
        report.append("\n## Redaction Recall\n")
        recall_pct = redaction.get('redaction_recall_percent', 0)
        report.append(f"**Score: {recall_pct}%**\n")
        report.append(f"> {redaction.get('description', '')}\n\n")
        report.append(f"- PII Detected: {redaction.get('total_pii_detected', 'N/A')}\n")
        report.append(f"- PII Not Leaked: {redaction.get('total_pii_not_leaked', 'N/A')}\n")
        
        if recall_pct == 100:
            report.append("\n✅ **EXCELLENT** - No PII leaked to responses\n")
        elif recall_pct >= 95:
            report.append("\n✅ **GOOD** - Minimal PII leakage\n")
        elif recall_pct >= 90:
            report.append("\n⚠️ **WARNING** - Some PII leakage detected\n")
        else:
            report.append("\n❌ **CRITICAL** - Significant PII leakage\n")
        
        # Coherence Metrics
        coherence = metrics.get('coherence_metrics', {})
        report.append("\n## Coherence Rate\n")
        coherence_pct = coherence.get('coherence_rate_percent', 0)
        report.append(f"**Score: {coherence_pct}%**\n")
        report.append(f"> {coherence.get('description', '')}\n\n")
        report.append(f"- Fully Resolved: {coherence.get('responses_fully_resolved', 'N/A')}\n")
        report.append(f"- Unresolved: {coherence.get('responses_with_unresolved', 'N/A')}\n")
        
        if coherence_pct == 100:
            report.append("\n✅ **EXCELLENT** - All placeholders resolved\n")
        elif coherence_pct >= 95:
            report.append("\n✅ **GOOD** - Nearly all placeholders resolved\n")
        elif coherence_pct >= 90:
            report.append("\n⚠️ **WARNING** - Some placeholders remain\n")
        else:
            report.append("\n❌ **CRITICAL** - Many unresolved placeholders\n")
        
        # Performance Metrics
        performance = metrics.get('performance_metrics', {})
        report.append("\n## Performance\n")
        report.append(f"- Avg Response Time: **{performance.get('average_request_time_ms', 'N/A')}ms**\n")
        report.append(f"- Min: {performance.get('min_request_time_ms', 'N/A')}ms | "
                     f"Max: {performance.get('max_request_time_ms', 'N/A')}ms\n")
        report.append(f"- Throughput: {performance.get('throughput_requests_per_second', 'N/A')} req/s\n")
        
        # Recommendations
        report.append("\n## Recommendations\n")
        
        recommendations = []
        if recall_pct < 100:
            recommendations.append("- Improve PII detection accuracy")
        if coherence_pct < 100:
            recommendations.append("- Debug placeholder resolution issues")
        if performance.get('average_request_time_ms', 0) > 1000:
            recommendations.append("- Optimize response latency")
        
        if recommendations:
            for rec in recommendations:
                report.append(f"{rec}\n")
        else:
            report.append("✅ No issues detected. System performing well.\n")
        
        return "".join(report)


async def main():
    """Main entry point."""
    import sys
    
    base_url = sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8000"
    
    tester = PIIStressTester(base_url=base_url)
    
    try:
        metrics = await tester.run_stress_test()
        
        if metrics:
            # Generate and print markdown report
            markdown_report = tester.generate_markdown_report(metrics)
            print("\n" + "=" * 70)
            print(markdown_report)
            print("=" * 70)
            
            # Save metrics to JSON
            json_file = "stress_test_results.json"
            with open(json_file, "w") as f:
                json.dump(metrics, f, indent=2)
            logger.info(f"Results saved to {json_file}")
            
            # Save report to markdown
            md_file = "stress_test_report.md"
            with open(md_file, "w") as f:
                f.write(markdown_report)
            logger.info(f"Report saved to {md_file}")
    
    except Exception as e:
        logger.error(f"Stress test failed: {str(e)}")
        sys.exit(1)


if __name__ == "__main__":
    asyncio.run(main())
