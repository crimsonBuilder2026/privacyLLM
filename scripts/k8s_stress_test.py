#!/usr/bin/env python3
"""
Kubernetes High-Concurrency Stress Test for PII Proxy

Measures system performance under heavy load with 100+ concurrent requests:
1. Latency: p50, p95, p99 response times
2. Redaction Recall: Did any PII slip through to the LLM?
3. Restoration Success: Were all placeholders replaced back?
4. Success Rate: Did all requests complete successfully?

Usage:
    python scripts/k8s_stress_test.py --service-ip <K8s-Service-IP>
    python scripts/k8s_stress_test.py --service-ip 34.56.78.90
    python scripts/k8s_stress_test.py --service-ip localhost --port 8000  # For local testing
"""

import asyncio
import argparse
import httpx
import json
import logging
import re
import statistics
import sys
from typing import List, Dict, Optional
from dataclasses import dataclass, asdict, field
from datetime import datetime
from collections import defaultdict

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)


@dataclass
class K8sStressTestResult:
    """Result of a single request in the K8s stress test."""
    request_id: int
    original_text: str
    pii_values: List[str]
    response_text: str
    status_code: int
    success: bool
    latency_ms: float
    error_message: Optional[str] = None
    
    # Analysis fields
    pii_leaked: List[str] = field(default_factory=list)
    placeholders_found: List[str] = field(default_factory=list)
    restored_count: int = 0
    expected_restorations: int = 0


@dataclass
class K8sStressTestSummary:
    """Aggregated results of the K8s stress test."""
    total_requests: int
    successful_requests: int
    failed_requests: int
    success_rate: float
    
    # Latency metrics (in ms)
    latencies: List[float]
    avg_latency: float
    p50_latency: float
    p95_latency: float
    p99_latency: float
    min_latency: float
    max_latency: float
    
    # Redaction metrics
    total_pii_values: int
    pii_leaked_count: int
    redaction_recall: float  # % of PII that was caught
    
    # Restoration metrics
    total_expected_restorations: int
    successful_restorations: int
    restoration_success_rate: float
    
    # Throughput
    total_time_seconds: float
    throughput_rps: float
    
    # Timestamp
    test_timestamp: str = field(default_factory=lambda: datetime.now().isoformat())


class K8sStressTester:
    """High-concurrency stress tester for K8s-deployed PII Proxy."""
    
    # Placeholder pattern: [TYPE_INDEX] with tolerance for spacing
    PLACEHOLDER_PATTERN = re.compile(r'\[\s*(PERSON_EMAIL|PHONE|US_SSN|PERSON|EMAIL)_\d+\s*\]', re.IGNORECASE)
    
    def __init__(self, service_ip: str, port: int = 80, use_https: bool = False):
        """Initialize K8s stress tester."""
        protocol = "https" if use_https else "http"
        self.base_url = f"{protocol}://{service_ip}:{port}"
        self.endpoint = f"{self.base_url}/api/v1/proxy/chat"
        self.health_endpoint = f"{self.base_url}/health"
        logger.info(f"K8s Stress Tester initialized with endpoint: {self.endpoint}")
    
    @staticmethod
    def generate_pii_heavy_prompts() -> List[Dict]:
        """Generate 100+ PII-heavy prompts for stress testing."""
        prompts = [
            # Names + Emails combinations
            {"text": "John Smith from john.smith@company.com needs help", "pii": ["John Smith", "john.smith@company.com"]},
            {"text": "Contact Sarah Connor at sarah.connor@techcorp.io", "pii": ["Sarah Connor", "sarah.connor@techcorp.io"]},
            {"text": "Mike Johnson's email is mike.j@startup.com", "pii": ["Mike Johnson", "mike.j@startup.com"]},
            {"text": "Please reach out to david.lee@enterprise.org", "pii": ["david.lee@enterprise.org"]},
            {"text": "Emily Chen works at emily.chen@bigcorp.net", "pii": ["Emily Chen", "emily.chen@bigcorp.net"]},
            
            # Phone numbers
            {"text": "Call me at 555-123-4567 ASAP", "pii": ["555-123-4567"]},
            {"text": "My cell is (555) 987-6543", "pii": ["(555) 987-6543"]},
            {"text": "Reach me on 555.456.7890", "pii": ["555.456.7890"]},
            {"text": "Call +1-800-555-0199 for support", "pii": ["+1-800-555-0199"]},
            {"text": "Text me at 555-111-2222", "pii": ["555-111-2222"]},
            
            # SSN patterns
            {"text": "My SSN is 123-45-6789 for verification", "pii": ["123-45-6789"]},
            {"text": "Please update my soc sec 987-65-4321", "pii": ["987-65-4321"]},
            {"text": "SSN: 456-78-9012 needs to be verified", "pii": ["456-78-9012"]},
            {"text": "Provide your ssn 234-56-7890 here", "pii": ["234-56-7890"]},
            {"text": "Verify identity with 345-67-8901", "pii": ["345-67-8901"]},
            
            # Multiple PII types in one prompt
            {"text": "Bob Wilson (bob.wilson@email.com) at 555-222-3333 needs assistance", "pii": ["Bob Wilson", "bob.wilson@email.com", "555-222-3333"]},
            {"text": "Alice Brown can be reached at alice.b@provider.net or 555-444-5555", "pii": ["Alice Brown", "alice.b@provider.net", "555-444-5555"]},
            {"text": "Contact Tom Anderson - tom.anderson@corp.org - 555-666-7777", "pii": ["Tom Anderson", "tom.anderson@corp.org", "555-666-7777"]},
            {"text": "Jane Doe (jane.doe@business.com) SSN 567-89-0123 on file", "pii": ["Jane Doe", "jane.doe@business.com", "567-89-0123"]},
            {"text": "Mr. Robert Martinez robert.m@enterprise.com phone 555-888-9999", "pii": ["Robert Martinez", "robert.m@enterprise.com", "555-888-9999"]},
            
            # Duplicate PII values (tests restoration consistency)
            {"text": "John Smith mentioned John Smith to John Smith about the project", "pii": ["John Smith"]},
            {"text": "Email john.smith@company.com or john.smith@company.com for info", "pii": ["john.smith@company.com"]},
            {"text": "Call 555-123-4567 and also 555-123-4567 for support", "pii": ["555-123-4567"]},
            
            # Longer texts with multiple PII
            {"text": "Our team includes Mark Thompson (mark.t@tech.io), Lisa Wang (lisa.w@web.com), and James Brown (james.b@net.org). Call 555-101-2020 for general inquiries.", "pii": ["Mark Thompson", "mark.t@tech.io", "Lisa Wang", "lisa.w@web.com", "James Brown", "james.b@net.org", "555-101-2020"]},
            {"text": "Please contact the following representatives: Maria Garcia (maria.g@corp.com, 555-303-4040), David Kim (david.k@solutions.org, 555-505-6060), and Jennifer Lee (jennifer.l@enterprise.net, 555-707-8080).", "pii": ["Maria Garcia", "maria.g@corp.com", "555-303-4040", "David Kim", "david.k@solutions.org", "555-505-6060", "Jennifer Lee", "jennifer.l@enterprise.net", "555-707-8080"]},
        ]
        
        # Extend to 100+ prompts by adding variations
        base_prompts = prompts.copy()
        names = ["Alex", "Chris", "Jordan", "Taylor", "Morgan", "Casey", "Riley", "Quinn", "Avery", "Blake"]
        domains = ["@corp.com", "@tech.io", "@startup.net", "@enterprise.org", "@business.com"]
        
        for i in range(80):
            name = names[i % len(names)]
            domain = domains[i % len(domains)]
            phone = f"555-{100+i:03d}-{1000+i:04d}"
            prompts.append({
                "text": f"{name} can be reached at {name.lower()}{domain} or {phone}",
                "pii": [f"{name} {name}", f"{name.lower()}{domain}", phone]
            })
        
        return prompts
    
    async def check_health(self, client: httpx.AsyncClient) -> bool:
        """Check if the K8s service is healthy."""
        try:
            response = await client.get(self.health_endpoint, timeout=10.0)
            return response.status_code == 200
        except Exception as e:
            logger.warning(f"Health check failed: {e}")
            return False
    
    async def send_request(self, client: httpx.AsyncClient, prompt: Dict, request_id: int) -> K8sStressTestResult:
        """Send a single request to the PII Proxy and analyze the response."""
        start_time = asyncio.get_event_loop().time()
        
        try:
            response = await client.post(
                self.endpoint,
                json={"text": prompt["text"], "model": "llama3"},
                timeout=30.0
            )
            latency_ms = (asyncio.get_event_loop().time() - start_time) * 1000
            
            if response.status_code != 200:
                return K8sStressTestResult(
                    request_id=request_id,
                    original_text=prompt["text"],
                    pii_values=prompt["pii"],
                    response_text="",
                    status_code=response.status_code,
                    success=False,
                    latency_ms=latency_ms,
                    error_message=f"HTTP {response.status_code}: {response.text[:200]}"
                )
            
            data = response.json()
            response_text = data.get("response", "")
            
            # Analyze for PII leakage
            pii_leaked = []
            for pii_value in prompt["pii"]:
                if pii_value.lower() in response_text.lower():
                    pii_leaked.append(pii_value)
            
            # Find placeholders in response
            placeholders = self.PLACEHOLDER_PATTERN.findall(response_text)
            
            # Count expected vs actual restorations
            expected_restorations = len(prompt["pii"])
            # If placeholders exist, restoration is in progress
            restored_count = expected_restorations - len(pii_leaked) if not pii_leaked else 0
            
            return K8sStressTestResult(
                request_id=request_id,
                original_text=prompt["text"],
                pii_values=prompt["pii"],
                response_text=response_text,
                status_code=response.status_code,
                success=True,
                latency_ms=latency_ms,
                pii_leaked=pii_leaked,
                placeholders_found=placeholders,
                restored_count=restored_count,
                expected_restorations=expected_restorations
            )
            
        except asyncio.TimeoutError:
            latency_ms = (asyncio.get_event_loop().time() - start_time) * 1000
            return K8sStressTestResult(
                request_id=request_id,
                original_text=prompt["text"],
                pii_values=prompt["pii"],
                response_text="",
                status_code=0,
                success=False,
                latency_ms=latency_ms,
                error_message="Request timeout"
            )
        except Exception as e:
            latency_ms = (asyncio.get_event_loop().time() - start_time) * 1000
            return K8sStressTestResult(
                request_id=request_id,
                original_text=prompt["text"],
                pii_values=prompt["pii"],
                response_text="",
                status_code=0,
                success=False,
                latency_ms=latency_ms,
                error_message=str(e)[:200]
            )
    
    async def run_stress_test(self, num_requests: int = 100, concurrency: int = 50) -> K8sStressTestSummary:
        """Run the high-concurrency stress test."""
        logger.info(f"Starting K8s stress test: {num_requests} requests with concurrency {concurrency}")
        
        prompts = self.generate_pii_heavy_prompts()[:num_requests]
        
        # Create async client with connection pooling
        async with httpx.AsyncClient(
            limits=httpx.Limits(max_connections=concurrency, max_keepalive_connections=concurrency),
            timeout=httpx.Timeout(30.0, connect=10.0)
        ) as client:
            
            # Verify service is reachable
            if not await self.check_health(client):
                logger.error("Service health check failed. Is the K8s service running?")
                raise RuntimeError("Cannot connect to K8s service. Check service IP and port.")
            
            logger.info("Service health check passed. Starting stress test...")
            
            # Create semaphore for concurrency control
            semaphore = asyncio.Semaphore(concurrency)
            
            async def bounded_request(prompt: Dict, request_id: int) -> K8sStressTestResult:
                async with semaphore:
                    return await self.send_request(client, prompt, request_id)
            
            # Execute all requests concurrently
            start_time = asyncio.get_event_loop().time()
            
            tasks = [
                bounded_request(prompts[i], i) 
                for i in range(len(prompts))
            ]
            results = await asyncio.gather(*tasks)
            
            total_time = asyncio.get_event_loop().time() - start_time
        
        # Aggregate results
        successful = [r for r in results if r.success]
        failed = [r for r in results if not r.success]
        
        latencies = [r.latency_ms for r in successful]
        
        # Calculate PII metrics
        total_pii = sum(len(r.pii_values) for r in results)
        pii_leaked = sum(len(r.pii_leaked) for r in results)
        
        # Calculate restoration metrics
        total_expected = sum(r.expected_restorations for r in successful)
        successful_restorations = sum(r.restored_count for r in successful)
        
        # Calculate percentiles
        sorted_latencies = sorted(latencies) if latencies else [0]
        p50_idx = int(len(sorted_latencies) * 0.50)
        p95_idx = int(len(sorted_latencies) * 0.95)
        p99_idx = int(len(sorted_latencies) * 0.99)
        
        summary = K8sStressTestSummary(
            total_requests=len(results),
            successful_requests=len(successful),
            failed_requests=len(failed),
            success_rate=len(successful) / len(results) * 100 if results else 0,
            latencies=latencies,
            avg_latency=statistics.mean(latencies) if latencies else 0,
            p50_latency=sorted_latencies[p50_idx] if sorted_latencies else 0,
            p95_latency=sorted_latencies[p95_idx] if sorted_latencies else 0,
            p99_latency=sorted_latencies[p99_idx] if sorted_latencies else 0,
            min_latency=min(latencies) if latencies else 0,
            max_latency=max(latencies) if latencies else 0,
            total_pii_values=total_pii,
            pii_leaked_count=pii_leaked,
            redaction_recall=(total_pii - pii_leaked) / total_pii * 100 if total_pii > 0 else 100,
            total_expected_restorations=total_expected,
            successful_restorations=successful_restorations,
            restoration_success_rate=successful_restorations / total_expected * 100 if total_expected > 0 else 100,
            total_time_seconds=total_time,
            throughput_rps=len(results) / total_time if total_time > 0 else 0
        )
        
        return summary
    
    def print_summary(self, summary: K8sStressTestSummary):
        """Print a formatted summary of the stress test results."""
        print("\n" + "=" * 60)
        print("     K8s HIGH-CONCURRENCY STRESS TEST RESULTS")
        print("=" * 60)
        
        print(f"\n📊 REQUEST STATISTICS")
        print(f"   Total Requests:      {summary.total_requests}")
        print(f"   Successful:          {summary.successful_requests} ✅")
        print(f"   Failed:              {summary.failed_requests} {'❌' if summary.failed_requests > 0 else '✅'}")
        print(f"   Success Rate:        {summary.success_rate:.1f}%")
        
        print(f"\n⏱️  LATENCY METRICS (ms)")
        print(f"   Average:             {summary.avg_latency:.1f}ms")
        print(f"   Min:                 {summary.min_latency:.1f}ms")
        print(f"   Max:                 {summary.max_latency:.1f}ms")
        print(f"   p50 (Median):        {summary.p50_latency:.1f}ms")
        print(f"   p95:                 {summary.p95_latency:.1f}ms")
        print(f"   p99:                 {summary.p99_latency:.1f}ms")
        
        print(f"\n🛡️  REDACTION SECURITY")
        print(f"   Total PII Values:    {summary.total_pii_values}")
        print(f"   PII Leaked:          {summary.pii_leaked_count}")
        print(f"   Redaction Recall:    {summary.redaction_recall:.1f}%")
        
        print(f"\n✨  RESTORATION ACCURACY")
        print(f"   Expected Restores:   {summary.total_expected_restorations}")
        print(f"   Successful Restores: {summary.successful_restorations}")
        print(f"   Restoration Rate:    {summary.restoration_success_rate:.1f}%")
        
        print(f"\n🚀 THROUGHPUT")
        print(f"   Total Time:          {summary.total_time_seconds:.2f}s")
        print(f"   Throughput:          {summary.throughput_rps:.1f} req/s")
        
        print("\n" + "=" * 60)
        
        # Status indicators
        if summary.success_rate >= 99:
            print("✅ SUCCESS RATE: EXCELLENT (>99%)")
        elif summary.success_rate >= 95:
            print("⚠️  SUCCESS RATE: GOOD (95-99%)")
        else:
            print("❌ SUCCESS RATE: NEEDS IMPROVEMENT (<95%)")
        
        if summary.redaction_recall >= 99:
            print("✅ REDACTION RECALL: EXCELLENT (>99%)")
        elif summary.redaction_recall >= 95:
            print("⚠️  REDACTION RECALL: GOOD (95-99%)")
        else:
            print("❌ REDACTION RECALL: NEEDS IMPROVEMENT (<95%)")
        
        if summary.restoration_success_rate >= 99:
            print("✅ RESTORATION SUCCESS: EXCELLENT (>99%)")
        elif summary.restoration_success_rate >= 95:
            print("⚠️  RESTORATION SUCCESS: GOOD (95-99%)")
        else:
            print("❌ RESTORATION SUCCESS: NEEDS IMPROVEMENT (<95%)")
        
        print("=" * 60 + "\n")
    
    def save_results(self, summary: K8sStressTestSummary, filename: str = "k8s_stress_test_results.json"):
        """Save results to JSON file."""
        result_dict = asdict(summary)
        with open(filename, 'w') as f:
            json.dump(result_dict, f, indent=2)
        logger.info(f"Results saved to {filename}")
        return filename


async def main():
    """Main entry point for K8s stress test."""
    parser = argparse.ArgumentParser(
        description="K8s High-Concurrency Stress Test for PII Proxy",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Test against K8s LoadBalancer service
  python scripts/k8s_stress_test.py --service-ip 34.56.78.90
  
  # Test with custom port
  python scripts/k8s_stress_test.py --service-ip 34.56.78.90 --port 8080
  
  # Test locally (port-forward or local cluster)
  python scripts/k8s_stress_test.py --service-ip localhost --port 8000
  
  # Custom concurrency and request count
  python scripts/k8s_stress_test.py --service-ip 34.56.78.90 --requests 200 --concurrency 100
        """
    )
    
    parser.add_argument(
        "--service-ip", 
        required=True,
        help="Kubernetes Service external IP (from kubectl get svc)"
    )
    parser.add_argument(
        "--port", 
        type=int, 
        default=80,
        help="Service port (default: 80)"
    )
    parser.add_argument(
        "--requests", 
        type=int, 
        default=100,
        help="Number of requests to send (default: 100)"
    )
    parser.add_argument(
        "--concurrency", 
        type=int, 
        default=50,
        help="Number of concurrent requests (default: 50)"
    )
    parser.add_argument(
        "--https",
        action="store_true",
        help="Use HTTPS instead of HTTP"
    )
    parser.add_argument(
        "--output",
        default="k8s_stress_test_results.json",
        help="Output JSON file (default: k8s_stress_test_results.json)"
    )
    
    args = parser.parse_args()
    
    logger.info(f"Starting K8s stress test against {args.service_ip}:{args.port}")
    logger.info(f"Configuration: {args.requests} requests, {args.concurrency} concurrent")
    
    tester = K8sStressTester(
        service_ip=args.service_ip,
        port=args.port,
        use_https=args.https
    )
    
    try:
        summary = await tester.run_stress_test(
            num_requests=args.requests,
            concurrency=args.concurrency
        )
        
        tester.print_summary(summary)
        output_file = tester.save_results(summary, args.output)
        
        print(f"📄 Results saved to: {output_file}")
        
        # Exit with error code if success rate is too low
        if summary.success_rate < 95:
            sys.exit(1)
            
    except RuntimeError as e:
        logger.error(f"Stress test failed: {e}")
        sys.exit(1)
    except KeyboardInterrupt:
        logger.info("Stress test interrupted by user")
        sys.exit(1)


if __name__ == "__main__":
    asyncio.run(main())