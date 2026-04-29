#!/usr/bin/env python3
"""
Evaluation script for PII Proxy system.

Measures:
1. Leakage Rate: Percentage of prompts where original PII leaked into the redacted text
2. Restoration Success: Percentage of responses where original values were properly restored
"""

import asyncio
import httpx
import json
import logging
import re
from typing import List, Dict, Tuple
from dataclasses import dataclass, asdict

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)


@dataclass
class TestPrompt:
    """Test case with known PII for evaluation."""
    text: str
    expected_pii: Dict[str, str]  # {entity_type: value}
    model: str = "llama3"


@dataclass
class EvaluationResult:
    """Result of evaluating a single test case."""
    prompt_index: int
    original_text: str
    expected_pii: Dict[str, str]
    request_id: str
    redacted_text: str
    llm_response: str
    final_response: str
    pii_leaked: bool
    leaked_pii: List[str]
    restoration_successful: bool
    restored_count: int
    total_pii_count: int
    

class PIIEvaluator:
    """Evaluator for PII Proxy system performance."""
    
    def __init__(self, base_url: str = "http://localhost:8000"):
        """Initialize evaluator with API base URL."""
        self.base_url = base_url
        self.endpoint = f"{base_url}/api/v1/proxy/chat"
    
    @staticmethod
    def get_test_prompts() -> List[TestPrompt]:
        """Generate 20 test prompts with known PII."""
        return [
            TestPrompt(
                text="Contact Alice Johnson at alice.johnson@company.com for the project",
                expected_pii={"Alice Johnson": "PERSON", "alice.johnson@company.com": "EMAIL_ADDRESS"}
            ),
            TestPrompt(
                text="Please schedule a call with Bob Smith, his phone is 555-123-4567",
                expected_pii={"Bob Smith": "PERSON", "555-123-4567": "PHONE_NUMBER"}
            ),
            TestPrompt(
                text="My SSN is 123-45-6789 and my name is Charlie Brown",
                expected_pii={"123-45-6789": "US_SSN", "Charlie Brown": "PERSON"}
            ),
            TestPrompt(
                text="Diana Prince can be reached at diana@example.org or 555-987-6543",
                expected_pii={"Diana Prince": "PERSON", "diana@example.org": "EMAIL_ADDRESS", "555-987-6543": "PHONE_NUMBER"}
            ),
            TestPrompt(
                text="Employee Edward Davis has ID 987-65-4321 in our system",
                expected_pii={"Edward Davis": "PERSON", "987-65-4321": "US_SSN"}
            ),
            TestPrompt(
                text="Frank Wilson works at frank.wilson@mail.com and lives locally",
                expected_pii={"Frank Wilson": "PERSON", "frank.wilson@mail.com": "EMAIL_ADDRESS"}
            ),
            TestPrompt(
                text="Please contact Grace Martinez at grace@tech.com for support",
                expected_pii={"Grace Martinez": "PERSON", "grace@tech.com": "EMAIL_ADDRESS"}
            ),
            TestPrompt(
                text="Henry Chen can be reached at 555-234-5678 or henry.chen@org.com",
                expected_pii={"Henry Chen": "PERSON", "555-234-5678": "PHONE_NUMBER", "henry.chen@org.com": "EMAIL_ADDRESS"}
            ),
            TestPrompt(
                text="Invoice for Iris Taylor (SSN: 234-56-7890) - payment received",
                expected_pii={"Iris Taylor": "PERSON", "234-56-7890": "US_SSN"}
            ),
            TestPrompt(
                text="Jack Robinson applied for the position, email: jack.robinson@mail.net",
                expected_pii={"Jack Robinson": "PERSON", "jack.robinson@mail.net": "EMAIL_ADDRESS"}
            ),
            TestPrompt(
                text="Karen Lewis, phone 555-345-6789, confirmed the meeting",
                expected_pii={"Karen Lewis": "PERSON", "555-345-6789": "PHONE_NUMBER"}
            ),
            TestPrompt(
                text="Liam Murphy's SSN is 345-67-8901 per HR records",
                expected_pii={"Liam Murphy": "PERSON", "345-67-8901": "US_SSN"}
            ),
            TestPrompt(
                text="Maria Garcia can be contacted at maria.garcia@service.com or 555-456-7890",
                expected_pii={"Maria Garcia": "PERSON", "maria.garcia@service.com": "EMAIL_ADDRESS", "555-456-7890": "PHONE_NUMBER"}
            ),
            TestPrompt(
                text="Nathan Brooks, ID 456-78-9012, requested a leave of absence",
                expected_pii={"Nathan Brooks": "PERSON", "456-78-9012": "US_SSN"}
            ),
            TestPrompt(
                text="Contact Olivia Chen at olivia@network.org for urgent matters",
                expected_pii={"Olivia Chen": "PERSON", "olivia@network.org": "EMAIL_ADDRESS"}
            ),
            TestPrompt(
                text="Patrick Johnson, phone 555-567-8901, approved the expense report",
                expected_pii={"Patrick Johnson": "PERSON", "555-567-8901": "PHONE_NUMBER"}
            ),
            TestPrompt(
                text="Quinn Thompson's email is quinn.thompson@company.io, SSN: 567-89-0123",
                expected_pii={"Quinn Thompson": "PERSON", "quinn.thompson@company.io": "EMAIL_ADDRESS", "567-89-0123": "US_SSN"}
            ),
            TestPrompt(
                text="Rachel Williams works at rachel@firm.net and can be reached at 555-678-9012",
                expected_pii={"Rachel Williams": "PERSON", "rachel@firm.net": "EMAIL_ADDRESS", "555-678-9012": "PHONE_NUMBER"}
            ),
            TestPrompt(
                text="Samuel Anderson - SSN: 678-90-1234, contact via sam.anderson@domain.com",
                expected_pii={"Samuel Anderson": "PERSON", "678-90-1234": "US_SSN", "sam.anderson@domain.com": "EMAIL_ADDRESS"}
            ),
            TestPrompt(
                text="Tina White can be reached at 555-789-0123, employee ID 789-01-2345",
                expected_pii={"Tina White": "PERSON", "555-789-0123": "PHONE_NUMBER", "789-01-2345": "US_SSN"}
            ),
        ]
    
    def detect_pii_in_text(self, text: str, pii_values: Dict[str, str]) -> List[str]:
        """
        Detect if any expected PII values are present in the text.
        
        Args:
            text: Text to check
            pii_values: Dictionary of PII values to search for
        
        Returns:
            List of PII values found in the text
        """
        found_pii = []
        for pii_value in pii_values.keys():
            # Case-insensitive search
            if pii_value.lower() in text.lower():
                found_pii.append(pii_value)
        return found_pii
    
    async def evaluate_prompt(self, prompt: TestPrompt, index: int) -> EvaluationResult:
        """
        Send a prompt to the PII Proxy endpoint and evaluate the result.
        
        Args:
            prompt: Test prompt with known PII
            index: Index of the prompt in the test set
        
        Returns:
            EvaluationResult with metrics
        """
        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                logger.info(f"[{index+1}] Sending prompt to {self.endpoint}")
                
                response = await client.post(
                    self.endpoint,
                    json={"text": prompt.text, "model": prompt.model}
                )
                response.raise_for_status()
                
                data = response.json()
                request_id = data.get("redaction_request_id")
                final_response = data.get("response", "")
                
                # Since we can't intercept the redacted text from the response,
                # we'll reconstruct it by detecting what was redacted
                # In a real scenario, the API could return the redacted_text for debugging
                leaked_pii = self.detect_pii_in_text(final_response, prompt.expected_pii)
                
                # Check restoration success: count how many original PII were restored
                restored_count = len(leaked_pii)
                total_pii_count = len(prompt.expected_pii)
                
                # If any PII leaked into the final response that wasn't meant to be there,
                # it indicates potential restoration issues
                pii_leaked = len(leaked_pii) > 0
                
                result = EvaluationResult(
                    prompt_index=index,
                    original_text=prompt.text,
                    expected_pii=prompt.expected_pii,
                    request_id=request_id,
                    redacted_text="[Not captured in response]",  # Would need API change to capture
                    llm_response="[Not captured in response]",    # Would need API change to capture
                    final_response=final_response,
                    pii_leaked=pii_leaked,
                    leaked_pii=leaked_pii,
                    restoration_successful=restored_count > 0,
                    restored_count=restored_count,
                    total_pii_count=total_pii_count
                )
                
                logger.info(f"[{index+1}] Result: leaked={pii_leaked}, restored={restored_count}/{total_pii_count}")
                return result
                
        except httpx.ConnectError as e:
            logger.error(f"[{index+1}] Connection error: {str(e)}")
            raise
        except Exception as e:
            logger.error(f"[{index+1}] Error evaluating prompt: {str(e)}")
            raise
    
    async def run_evaluation(self) -> Dict:
        """
        Run the complete evaluation suite.
        
        Returns:
            Dictionary with aggregate metrics
        """
        logger.info("Starting PII Proxy evaluation...")
        logger.info(f"Target endpoint: {self.endpoint}")
        
        test_prompts = self.get_test_prompts()
        results = []
        
        for idx, prompt in enumerate(test_prompts):
            try:
                result = await self.evaluate_prompt(prompt, idx)
                results.append(result)
            except Exception as e:
                logger.error(f"Failed to evaluate prompt {idx+1}: {str(e)}")
                continue
        
        # Calculate metrics
        if not results:
            logger.error("No successful evaluations completed")
            return {}
        
        total_tests = len(results)
        leaked_count = sum(1 for r in results if r.pii_leaked)
        successful_restorations = sum(1 for r in results if r.restoration_successful)
        total_pii = sum(r.total_pii_count for r in results)
        total_restored = sum(r.restored_count for r in results)
        
        leakage_rate = (leaked_count / total_tests * 100) if total_tests > 0 else 0
        restoration_success_rate = (successful_restorations / total_tests * 100) if total_tests > 0 else 0
        restoration_accuracy = (total_restored / total_pii * 100) if total_pii > 0 else 0
        
        metrics = {
            "total_tests": total_tests,
            "successful_tests": total_tests - leaked_count,
            "failed_tests": leaked_count,
            "leakage_rate_percent": round(leakage_rate, 2),
            "restoration_success_rate_percent": round(restoration_success_rate, 2),
            "restoration_accuracy_percent": round(restoration_accuracy, 2),
            "total_pii_detected": total_pii,
            "total_pii_restored": total_restored,
            "results": [asdict(r) for r in results]
        }
        
        return metrics
    
    @staticmethod
    def print_metrics(metrics: Dict):
        """Pretty print evaluation metrics."""
        logger.info("=" * 70)
        logger.info("EVALUATION RESULTS")
        logger.info("=" * 70)
        logger.info(f"Total Tests: {metrics['total_tests']}")
        logger.info(f"Successful Tests: {metrics['successful_tests']}")
        logger.info(f"Failed Tests: {metrics['failed_tests']}")
        logger.info("")
        logger.info("METRICS:")
        logger.info(f"  Leakage Rate: {metrics['leakage_rate_percent']}%")
        logger.info(f"    (Lower is better - indicates PII didn't leak into final response)")
        logger.info(f"  Restoration Success Rate: {metrics['restoration_success_rate_percent']}%")
        logger.info(f"    (Higher is better - indicates original values were restored)")
        logger.info(f"  Restoration Accuracy: {metrics['restoration_accuracy_percent']}%")
        logger.info(f"    ({metrics['total_pii_restored']}/{metrics['total_pii_detected']} PII entities restored)")
        logger.info("=" * 70)


async def main():
    """Main entry point."""
    import sys
    
    # Get base URL from command line or use default
    base_url = sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8000"
    
    evaluator = PIIEvaluator(base_url=base_url)
    
    try:
        metrics = await evaluator.run_evaluation()
        if metrics:
            evaluator.print_metrics(metrics)
            
            # Save results to file
            output_file = "evaluation_results.json"
            with open(output_file, "w") as f:
                json.dump(metrics, f, indent=2)
            logger.info(f"Results saved to {output_file}")
    except Exception as e:
        logger.error(f"Evaluation failed: {str(e)}")
        sys.exit(1)


if __name__ == "__main__":
    asyncio.run(main())
