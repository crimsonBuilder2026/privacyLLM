# Scripts

Utility scripts for testing and evaluating the PII Proxy system.

## evaluate_recall.py

Comprehensive evaluation script that tests the PII Proxy system with 20 diverse test cases containing real-world PII patterns.

### What It Tests

1. **Leakage Rate** - Measures if original PII leaks into the final response
   - Lower is better (ideally 0%)
   - Indicates whether redaction is working properly

2. **Restoration Success Rate** - Measures if original values were successfully restored
   - Higher is better (ideally 100%)
   - Indicates whether deanonymization is working properly

3. **Restoration Accuracy** - Measures the ratio of restored PII to total PII detected
   - Percentage of all detected PII entities that were successfully restored

### Test Cases

The script includes 20 test prompts covering:
- Person names + emails
- Person names + phone numbers
- Person names + SSN
- Multiple entity types in single prompt
- Various phone number and SSN formats

### Usage

#### Prerequisites
- PII Proxy service running on `http://localhost:8000` (or provide custom URL)
- LLM backend (Ollama or OpenAI) configured and accessible

#### Run Evaluation
```bash
# Use default endpoint (http://localhost:8000)
python scripts/evaluate_recall.py

# Use custom endpoint
python scripts/evaluate_recall.py http://your-api:8000
```

#### Output
The script generates:
1. **Console output** - Real-time results with pass/fail for each test
2. **evaluation_results.json** - Detailed results saved to file including:
   - Individual test results with request IDs
   - Detected vs restored PII counts
   - Aggregate metrics

### Interpretation of Results

**Example Output:**
```
Leakage Rate: 0%
  (0 out of 20 tests had PII leak into the final response)

Restoration Success Rate: 95%
  (19 out of 20 tests had original values properly restored)

Restoration Accuracy: 98.5%
  (67 out of 68 total PII entities were restored)
```

**What Good Results Look Like:**
- Leakage Rate: 0-5% (ideally 0%)
- Restoration Success Rate: 90-100%
- Restoration Accuracy: 90-100%

### Debugging Failed Tests

If evaluation results show issues:
1. Check that the LLM is responding correctly
2. Verify Redis is running and accessible
3. Check logs from the main application
4. Review the evaluation_results.json for which specific tests failed

### Note on Current Implementation

The current evaluation measures the presence of original PII in the **final response** only. For a more detailed debugging experience, consider:
1. Adding logging to see the redacted text that was sent to the LLM
2. Checking Redis directly for the stored mappings
3. Adding debug output to the API endpoint
