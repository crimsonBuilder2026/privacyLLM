from presidio_analyzer import AnalyzerEngine
from presidio_anonymizer import AnonymizerEngine
from app.config import settings

class PIIService:
    """Service for PII detection and anonymization."""
    
    def __init__(self):
        self.analyzer = AnalyzerEngine()
        self.anonymizer = AnonymizerEngine()
    
    async def analyze_pii(self, text: str):
        """Analyze text and identify PII entities."""
        results = self.analyzer.analyze(text=text, language="en")
        
        entities = [
            {
                "entity_type": entity.entity_type,
                "start": entity.start,
                "end": entity.end,
                "score": entity.score,
                "text": text[entity.start:entity.end]
            }
            for entity in results
        ]
        
        # Create anonymized version
        anonymized = self.anonymizer.anonymize(
            text=text,
            analyzer_results=results
        )
        
        return {
            "original_text": text,
            "entities": entities,
            "anonymized_text": anonymized.text
        }
    
    async def anonymize_pii(self, text: str):
        """Detect and anonymize PII in text."""
        results = self.analyzer.analyze(text=text, language="en")
        anonymized = self.anonymizer.anonymize(
            text=text,
            analyzer_results=results
        )
        return anonymized.text
