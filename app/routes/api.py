from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from app.services.pii_service import PIIService
from app.services.pii_handler import pii_handler
from app.services.llm_client import llm_client
from app.services.storage import redis_manager
from app.config import settings

router = APIRouter()
pii_service = PIIService()


class TextRequest(BaseModel):
    text: str


class ChatRequest(BaseModel):
    text: str
    model: str = "llama3"


class ChatResponse(BaseModel):
    response: str
    redaction_request_id: str


class AnalysisResponse(BaseModel):
    original_text: str
    entities: list
    anonymized_text: str

@router.post("/analyze", response_model=AnalysisResponse)
async def analyze_pii(request: TextRequest):
    """Analyze text for PII entities."""
    try:
        results = await pii_service.analyze_pii(request.text)
        return results
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/anonymize")
async def anonymize_text(request: TextRequest):
    """Detect and anonymize PII in text."""
    try:
        anonymized = await pii_service.anonymize_pii(request.text)
        return {"anonymized_text": anonymized}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/proxy/chat", response_model=ChatResponse)
async def proxy_chat(request: ChatRequest):
    """
    Proxy endpoint for querying LLM with automatic PII handling.
    
    Workflow:
    1. Detect PII in the input text
    2. Redact PII with placeholders and store mapping in Redis
    3. Query the LLM with redacted text
    4. Retrieve the original PII mapping from Redis
    5. Deanonymize the LLM response
    6. Return the response with restored original values
    
    Args:
        request: ChatRequest with text and model
    
    Returns:
        ChatResponse with the LLM response and redaction_request_id
    """
    try:
        # Step 1: Detect PII in input text
        entities = pii_handler.detect_pii(request.text)
        
        # Step 2: Redact text and store mapping in Redis
        # This returns (request_id, redacted_text)
        request_id, redacted_text = await pii_handler.redact_text(request.text, entities)
        
        # Step 3: Query LLM with redacted text
        llm_response = await llm_client.query_llm(redacted_text, model=request.model)
        
        # Step 4: Retrieve the PII mapping from Redis
        mapping = await redis_manager.get_mapping(request_id)
        
        if not mapping:
            # If mapping is empty or not found, return response as-is
            final_response = llm_response
        else:
            # Step 5: Deanonymize the LLM response
            final_response = pii_handler.deanonymize_text(llm_response, mapping)
        
        # Step 6: Return the restored response
        return ChatResponse(
            response=final_response,
            redaction_request_id=request_id
        )
    
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error processing chat request: {str(e)}")
