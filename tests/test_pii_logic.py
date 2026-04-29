import pytest
import asyncio
from unittest.mock import AsyncMock, patch
from app.services.pii_handler import PIIHandler


@pytest.fixture
def pii_handler_instance():
    """Create a PIIHandler instance for testing."""
    return PIIHandler(model_name="en_core_web_lg")


class TestPIIDetection:
    """Test cases for PII detection and redaction logic."""
    
    def test_detect_pii_persons_and_email(self, pii_handler_instance):
        """Test detection of PERSON and EMAIL_ADDRESS entities."""
        text = "My name is John Doe and email is john@example.com"
        
        # Detect PII
        entities = pii_handler_instance.detect_pii(text)
        
        # Assert entities are detected
        assert len(entities) > 0, "Should detect at least one entity"
        
        # Extract entity types
        entity_types = {entity["entity_type"] for entity in entities}
        
        # Check for expected entity types
        assert "PERSON" in entity_types, "Should detect PERSON entity"
        assert "EMAIL_ADDRESS" in entity_types, "Should detect EMAIL_ADDRESS entity"
        
        # Verify the actual detected values
        person_entity = next((e for e in entities if e["entity_type"] == "PERSON"), None)
        email_entity = next((e for e in entities if e["entity_type"] == "EMAIL_ADDRESS"), None)
        
        assert person_entity is not None, "Should find PERSON entity"
        assert email_entity is not None, "Should find EMAIL_ADDRESS entity"
        assert "John" in person_entity["text"], f"Expected 'John' in detected text, got {person_entity['text']}"
        assert "john@example.com" in email_entity["text"], f"Expected email address, got {email_entity['text']}"
    
    @pytest.mark.asyncio
    async def test_redact_text_creates_placeholders(self, pii_handler_instance):
        """Test that redact_text creates proper placeholders and mapping."""
        text = "My name is John Doe and email is john@example.com"
        
        # First detect PII
        entities = pii_handler_instance.detect_pii(text)
        
        # Mock Redis manager to avoid actual Redis calls
        with patch('app.services.pii_handler.redis_manager') as mock_redis:
            mock_redis.set_mapping = AsyncMock(return_value=True)
            
            # Redact the text
            request_id, redacted_text = await pii_handler_instance.redact_text(text, entities)
            
            # Assert request_id is a valid UUID
            assert request_id, "Should return a request_id"
            assert len(request_id) == 36, "UUID should be 36 characters long (with hyphens)"
            
            # Assert placeholders are in the redacted text
            assert "[PERSON_1]" in redacted_text, f"Expected [PERSON_1] in redacted text, got: {redacted_text}"
            assert "[EMAIL_ADDRESS_1]" in redacted_text, f"Expected [EMAIL_ADDRESS_1] in redacted text, got: {redacted_text}"
            
            # Assert original values are NOT in the redacted text
            assert "John Doe" not in redacted_text, "Original name should be redacted"
            assert "john@example.com" not in redacted_text, "Original email should be redacted"
            
            # Verify Redis set_mapping was called
            mock_redis.set_mapping.assert_called_once()
            call_args = mock_redis.set_mapping.call_args
            stored_request_id = call_args[0][0]
            stored_mapping = call_args[0][1]
            
            # Assert mapping is correct
            assert stored_request_id == request_id, "Stored request_id should match returned request_id"
            assert "[PERSON_1]" in stored_mapping, "Mapping should contain [PERSON_1] placeholder"
            assert "[EMAIL_ADDRESS_1]" in stored_mapping, "Mapping should contain [EMAIL_ADDRESS_1] placeholder"
            assert stored_mapping["[PERSON_1]"] == "John Doe", "Mapping should pair [PERSON_1] with 'John Doe'"
            assert stored_mapping["[EMAIL_ADDRESS_1]"] == "john@example.com", "Mapping should pair [EMAIL_ADDRESS_1] with 'john@example.com'"
    
    def test_deanonymize_text_restores_values(self, pii_handler_instance):
        """Test that deanonymize_text correctly restores original values."""
        redacted_text = "My name is [PERSON_1] and email is [EMAIL_ADDRESS_1]"
        mapping = {
            "[PERSON_1]": "John Doe",
            "[EMAIL_ADDRESS_1]": "john@example.com"
        }
        
        # Deanonymize
        restored_text = pii_handler_instance.deanonymize_text(redacted_text, mapping)
        
        # Assert original values are restored
        assert "John Doe" in restored_text, f"Expected 'John Doe' in restored text, got: {restored_text}"
        assert "john@example.com" in restored_text, f"Expected email in restored text, got: {restored_text}"
        
        # Assert placeholders are gone
        assert "[PERSON_1]" not in restored_text, "Placeholders should be replaced"
        assert "[EMAIL_ADDRESS_1]" not in restored_text, "Placeholders should be replaced"
    
    def test_deanonymize_handles_formatting_variations(self, pii_handler_instance):
        """Test that deanonymize_text handles LLM formatting variations."""
        # Text with extra spaces and different casing that LLMs might introduce
        redacted_text = "My name is [ PERSON_1 ] and email is [EMAIL_ADDRESS_1]"
        mapping = {
            "[PERSON_1]": "John Doe",
            "[EMAIL_ADDRESS_1]": "john@example.com"
        }
        
        # Deanonymize
        restored_text = pii_handler_instance.deanonymize_text(redacted_text, mapping)
        
        # Assert original values are restored despite formatting variations
        assert "John Doe" in restored_text, f"Expected 'John Doe' in restored text, got: {restored_text}"
        assert "john@example.com" in restored_text, f"Expected email in restored text, got: {restored_text}"
        assert "[ PERSON_1 ]" not in restored_text, "Should handle extra spaces"
        assert "[EMAIL_ADDRESS_1]" not in restored_text, "Should handle standard formatting"
    
    @pytest.mark.asyncio
    async def test_end_to_end_redact_and_deanonymize(self, pii_handler_instance):
        """Integration test: redact, store, retrieve, and deanonymize."""
        original_text = "My name is John Doe and email is john@example.com"
        
        # Step 1: Detect PII
        entities = pii_handler_instance.detect_pii(original_text)
        assert len(entities) > 0, "Should detect entities"
        
        # Step 2: Redact and store
        with patch('app.services.pii_handler.redis_manager') as mock_redis:
            mock_redis.set_mapping = AsyncMock(return_value=True)
            request_id, redacted_text = await pii_handler_instance.redact_text(original_text, entities)
            
            # Extract the mapping that was "stored"
            call_args = mock_redis.set_mapping.call_args
            stored_mapping = call_args[0][1]
        
        # Step 3: Simulate LLM response with the redacted text
        llm_response = f"The person {redacted_text} is my contact."
        
        # Step 4: Deanonymize the response
        final_response = pii_handler_instance.deanonymize_text(llm_response, stored_mapping)
        
        # Assert final response contains original values
        assert "John Doe" in final_response, f"Expected restored name, got: {final_response}"
        assert "john@example.com" in final_response, f"Expected restored email, got: {final_response}"
        assert "[PERSON_1]" not in final_response, "Should not contain placeholders"
        assert "[EMAIL_ADDRESS_1]" not in final_response, "Should not contain placeholders"
    
    @pytest.mark.asyncio
    async def test_redact_handles_duplicate_pii_values(self, pii_handler_instance):
        """Test that identical PII values get the same placeholder token."""
        # Text with "John Doe" appearing multiple times
        text = "Contact John Doe at office. John Doe is our manager. Please inform John Doe about changes."
        
        # First detect PII
        entities = pii_handler_instance.detect_pii(text)
        
        # Verify we detected multiple instances of "John Doe"
        person_entities = [e for e in entities if e["entity_type"] == "PERSON"]
        assert len(person_entities) >= 1, "Should detect at least one PERSON entity"
        
        # Mock Redis manager
        with patch('app.services.pii_handler.redis_manager') as mock_redis:
            mock_redis.set_mapping = AsyncMock(return_value=True)
            
            # Redact the text
            request_id, redacted_text = await pii_handler_instance.redact_text(text, entities)
            
            # Extract the mapping
            call_args = mock_redis.set_mapping.call_args
            stored_mapping = call_args[0][1]
            
            # Assert: Only one placeholder for "John Doe" in the mapping
            person_placeholders = [k for k in stored_mapping.keys() if "PERSON" in k]
            
            # Count how many times each placeholder appears in redacted text
            placeholder_counts = {}
            for placeholder in person_placeholders:
                count = redacted_text.count(placeholder)
                placeholder_counts[placeholder] = count
            
            # If "John Doe" appears 3 times, [PERSON_1] should appear 3 times
            # Not [PERSON_1], [PERSON_2], [PERSON_3]
            john_doe_placeholder = next(
                (k for k, v in stored_mapping.items() if "John Doe" in v and "PERSON" in k),
                None
            )
            
            if john_doe_placeholder:
                # All instances should use the same placeholder
                expected_count = sum(1 for e in entities if e["entity_type"] == "PERSON" and e["text"] == "John Doe")
                actual_count = redacted_text.count(john_doe_placeholder)
                assert actual_count == expected_count, \
                    f"All {expected_count} instances of 'John Doe' should have the same placeholder {john_doe_placeholder}, " \
                    f"but found {actual_count} occurrences in redacted text"
    
    @pytest.mark.asyncio
    async def test_redact_assigns_unique_indices_to_unique_values(self, pii_handler_instance):
        """Test that different PII values get different placeholder indices."""
        text = "Alice works with Bob. Bob reports to Charlie. Alice and Charlie meet weekly."
        
        # Detect PII
        entities = pii_handler_instance.detect_pii(text)
        
        # Mock Redis manager
        with patch('app.services.pii_handler.redis_manager') as mock_redis:
            mock_redis.set_mapping = AsyncMock(return_value=True)
            
            # Redact the text
            request_id, redacted_text = await pii_handler_instance.redact_text(text, entities)
            
            # Extract the mapping
            call_args = mock_redis.set_mapping.call_args
            stored_mapping = call_args[0][1]
            
            # Get unique person placeholders
            person_placeholders = [(k, v) for k, v in stored_mapping.items() if "PERSON" in k]
            
            # Should have multiple placeholders for different people
            unique_values = set(v for k, v in person_placeholders)
            unique_placeholders = set(k for k, v in person_placeholders)
            
            # Number of unique placeholders should match number of unique values
            assert len(unique_placeholders) == len(unique_values), \
                f"Each unique PII value should get a unique placeholder. " \
                f"Got {len(unique_placeholders)} placeholders for {len(unique_values)} unique values"
            
            # Verify indices are sequential (1, 2, 3, ...)
            indices = []
            for placeholder in unique_placeholders:
                # Extract index from placeholder like [PERSON_1]
                idx = int(placeholder.split("_")[1].rstrip("]"))
                indices.append(idx)
            
            indices.sort()
            expected_indices = list(range(1, len(unique_values) + 1))
            assert indices == expected_indices, \
                f"Placeholder indices should be sequential. Expected {expected_indices}, got {indices}"
