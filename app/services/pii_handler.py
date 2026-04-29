from typing import List, Dict, Any, Tuple
from presidio_analyzer import AnalyzerEngine, RecognizerRegistry
from presidio_analyzer.nlp_engine import NlpEngineProvider
import logging
import uuid
import re
from app.services.storage import redis_manager

logger = logging.getLogger(__name__)


class PIIHandler:
    """Handler for PII detection using Microsoft Presidio."""
    
    # Entity types to detect
    ENTITY_TYPES = [
        "PERSON",
        "EMAIL_ADDRESS",
        "PHONE_NUMBER",
        "US_SSN"
    ]
    
    def __init__(self, model_name: str = "en_core_web_lg"):
        """
        Initialize the PII Handler with Presidio AnalyzerEngine.
        
        Args:
            model_name: spaCy model name to use for NLP analysis
        """
        self.model_name = model_name
        self.analyzer = None
        self._initialize_analyzer()
    
    def _initialize_analyzer(self):
        """Initialize the Presidio AnalyzerEngine with specified spaCy model."""
        try:
            # Create NLP engine with specified spaCy model
            nlp_configuration = {
                "nlp_engine_name": "spacy",
                "models": [
                    {"lang_code": "en", "model_name": self.model_name}
                ]
            }
            
            nlp_engine = NlpEngineProvider(nlp_configuration=nlp_configuration).create_engine()
            
            # Initialize the analyzer with the NLP engine
            self.analyzer = AnalyzerEngine(nlp_engine=nlp_engine)
            logger.info(f"AnalyzerEngine initialized with model: {self.model_name}")
        except Exception as e:
            logger.error(f"Failed to initialize AnalyzerEngine: {str(e)}")
            raise
    
    def detect_pii(self, text: str) -> List[Dict[str, Any]]:
        """
        Detect PII entities in the provided text.
        
        Args:
            text: The text to analyze for PII
        
        Returns:
            List of dictionaries containing detected entities with:
            - entity_type: Type of PII detected (PERSON, EMAIL_ADDRESS, etc.)
            - start: Start position in text
            - end: End position in text
            - score: Confidence score (0-1)
            - text: The actual PII text detected
        """
        if not text or not isinstance(text, str):
            logger.warning("Invalid text input for PII detection")
            return []
        
        try:
            # Analyze the text for specified entity types
            results = self.analyzer.analyze(
                text=text,
                language="en",
                entities=self.ENTITY_TYPES
            )
            
            # Transform results into a more usable format
            entities = [
                {
                    "entity_type": entity.entity_type,
                    "start": entity.start,
                    "end": entity.end,
                    "score": round(entity.score, 4),
                    "text": text[entity.start:entity.end]
                }
                for entity in results
            ]
            
            logger.debug(f"Detected {len(entities)} PII entities in text")
            return entities
        except Exception as e:
            logger.error(f"Error during PII detection: {str(e)}")
            return []
    
    async def redact_text(self, text: str, entities: List[Dict[str, Any]], ttl: int = 600) -> Tuple[str, str]:
        """
        Redact PII entities in text with placeholders in format [TYPE_INDEX].
        Identical PII values receive the same placeholder token.
        Store the placeholder-to-original mapping in Redis.
        
        Args:
            text: The original text containing PII
            entities: List of detected entities (from detect_pii method)
            ttl: Time to live for Redis mapping in seconds (default: 600)
        
        Returns:
            Tuple containing:
            - request_id: Unique UUID identifying this redaction (for Redis lookup)
            - redacted_text: Text with entities replaced by [TYPE_INDEX] placeholders
        
        Examples:
            If "John Doe" appears 3 times in text, all instances get [PERSON_1]
            If "John Doe" and "Jane Smith" both appear, they get [PERSON_1] and [PERSON_2]
        """
        if not text or not entities:
            # Generate and return request_id even for empty entities
            request_id = str(uuid.uuid4())
            await redis_manager.set_mapping(request_id, {}, ttl)
            return request_id, text
        
        try:
            # Generate unique request ID
            request_id = str(uuid.uuid4())
            
            # First pass: Identify unique PII values and assign them unique placeholders
            # Map: (entity_type, original_value) -> placeholder
            value_to_placeholder: Dict[Tuple[str, str], str] = {}
            # Map: entity_type -> counter (for indexing unique values)
            entity_counters: Dict[str, int] = {}
            # Final mapping for Redis: placeholder -> original_value
            mapping: Dict[str, str] = {}
            
            # Identify unique entities and create placeholders
            for entity in entities:
                entity_type = entity["entity_type"]
                original_value = entity["text"]
                key = (entity_type, original_value)
                
                # Skip if we've already assigned a placeholder for this unique value
                if key in value_to_placeholder:
                    continue
                
                # Increment counter for this entity type
                if entity_type not in entity_counters:
                    entity_counters[entity_type] = 0
                entity_counters[entity_type] += 1
                
                # Create placeholder for this unique value
                placeholder = f"[{entity_type}_{entity_counters[entity_type]}]"
                
                # Store the mapping
                value_to_placeholder[key] = placeholder
                mapping[placeholder] = original_value
                
                logger.debug(f"Assigned {placeholder} to unique value: {original_value}")
            
            # Second pass: Replace all occurrences of each unique value with its placeholder
            # Sort entities by start position in reverse order to maintain correct positions
            sorted_entities = sorted(entities, key=lambda x: x["start"], reverse=True)
            
            redacted_text = text
            processed_ranges = set()  # Track (start, end) to avoid double-replacing
            
            for entity in sorted_entities:
                entity_type = entity["entity_type"]
                original_value = entity["text"]
                start = entity["start"]
                end = entity["end"]
                
                # Skip if we've already replaced this range
                if (start, end) in processed_ranges:
                    continue
                
                key = (entity_type, original_value)
                placeholder = value_to_placeholder[key]
                
                # Replace entity in text with placeholder
                redacted_text = redacted_text[:start] + placeholder + redacted_text[end:]
                processed_ranges.add((start, end))
            
            # Store mapping in Redis
            await redis_manager.set_mapping(request_id, mapping, ttl)
            logger.debug(f"Redacted text with {len(mapping)} unique PII entities, stored with request_id: {request_id}")
            
            return request_id, redacted_text
        except Exception as e:
            logger.error(f"Error during text redaction: {str(e)}")
            # Still generate request_id for consistency
            request_id = str(uuid.uuid4())
            return request_id, text
    
    def deanonymize_text(self, text: str, mapping: Dict[str, str]) -> str:
        """
        Deanonymize text by replacing placeholders with their original values.
        Handles variations in placeholder formatting that LLMs might introduce
        (e.g., extra spaces, different casing).
        
        Args:
            text: The text containing placeholders (e.g., "[PERSON_1] emails [EMAIL_ADDRESS_1]")
            mapping: Dictionary mapping placeholders to original values
                     (e.g., {'[PERSON_1]': 'Alice', '[EMAIL_ADDRESS_1]': 'alice@example.com'})
        
        Returns:
            Text with all placeholders replaced by their original values
        """
        if not text or not mapping:
            logger.debug("No text or mapping provided for deanonymization")
            return text
        
        try:
            deanonymized_text = text
            
            # Process each placeholder in the mapping
            for placeholder, original_value in mapping.items():
                if not placeholder or not original_value:
                    continue
                
                # Create a regex pattern that handles variations in placeholder formatting
                # Handles: [PERSON_1], [ PERSON_1 ], [person_1], [PERSON_1], etc.
                # Extract entity type and index from placeholder (e.g., "PERSON_1" from "[PERSON_1]")
                inner_content = placeholder.strip("[]")
                
                # Create flexible pattern: optional spaces, any case, underscores preserved
                # Pattern matches: [spaces?]ENTITY_INDEX[spaces?]
                pattern = r"\[\s*" + re.escape(inner_content) + r"\s*\]"
                
                # Replace all occurrences of the pattern with the original value
                replacement_count = 0
                new_text = deanonymized_text
                
                # Find all matches to count them
                matches = list(re.finditer(pattern, new_text, re.IGNORECASE))
                
                if matches:
                    # Replace from the end to beginning to maintain positions
                    for match in reversed(matches):
                        new_text = new_text[:match.start()] + original_value + new_text[match.end():]
                        replacement_count += 1
                
                deanonymized_text = new_text
                
                if replacement_count > 0:
                    logger.debug(f"Replaced {replacement_count} occurrences of {placeholder}")
            
            logger.debug(f"Deanonymization complete")
            return deanonymized_text
        except Exception as e:
            logger.error(f"Error during text deanonymization: {str(e)}")
            return text
    
    def get_supported_entities(self) -> List[str]:
        """
        Get list of supported entity types.
        
        Returns:
            List of entity type strings
        """
        return self.ENTITY_TYPES


# Global instance
pii_handler = PIIHandler(model_name="en_core_web_lg")
