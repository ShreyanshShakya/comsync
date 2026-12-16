"""Main intent extraction orchestrator."""

import logging
from typing import Optional

from backend.agent.schemas import ExtractedIntent, IntentType, REQUIRED_FIELDS
from backend.agent.llm import LLMExtractor
from backend.agent.rule_engine import RuleExtractor

logger = logging.getLogger(__name__)


def validate_required_fields(intent: ExtractedIntent) -> ExtractedIntent:
    """
    Validate required fields for the intent type.
    Returns modified intent with missing_fields populated and clarification if needed.
    """
    if intent.intent == IntentType.UNKNOWN:
        return intent
    
    required = REQUIRED_FIELDS.get(intent.intent, [])
    missing = []
    
    for field in required:
        value = getattr(intent, field)
        if value is None:
            missing.append(field)
    
    # Create new intent with updated missing fields
    if missing:
        # Generate clarification for missing fields
        clarification = _generate_missing_field_clarification(intent.intent, missing, intent.spoken_product_name)
        
        return ExtractedIntent(
            intent=intent.intent,
            product_name=intent.product_name,
            quantity=intent.quantity,
            unit=intent.unit,
            confidence=intent.confidence,
            missing_fields=missing,
            clarification=clarification,
            extraction_method=intent.extraction_method,
            spoken_product_name=intent.spoken_product_name,
        )
    
    return intent


def _generate_missing_field_clarification(
    intent: IntentType, 
    missing: list[str], 
    spoken_product: Optional[str]
) -> str:
    """Generate clarification message for missing fields."""
    field_names = {
        "product_name": "product name",
        "quantity": "quantity",
        "unit": "unit (kg, litre, packet, etc.)",
    }
    
    missing_desc = [field_names.get(f, f) for f in missing]
    
    if intent == IntentType.RECORD_SALE:
        return f"To record a sale, I need: {', '.join(missing_desc)}. Example: 'sell 5 kg rice'"
    elif intent == IntentType.ADD_STOCK:
        return f"To add stock, I need: {', '.join(missing_desc)}. Example: 'add 10 kg aata'"
    elif intent == IntentType.CHECK_STOCK:
        return f"To check stock, I need the product name. Example: 'how much rice left'"
    elif intent == IntentType.PURCHASE_REMINDER:
        return f"To create a reminder, I need: {', '.join(missing_desc)}. Example: 'remind me to order 10 kg aata'"
    else:
        return f"Missing: {', '.join(missing_desc)}"


async def extract_intent(text: str) -> ExtractedIntent:
    """
    Main entry point for intent extraction.
    
    Pipeline:
    1. Try LLM extraction (if configured)
    2. Validate LLM response
    3. On ANY failure, fallback to rule engine
    4. Validate rule engine response
    5. Return validated ExtractedIntent
    """
    if not text or not text.strip():
        return ExtractedIntent(
            intent=IntentType.UNKNOWN,
            confidence=0.0,
            clarification="Empty message",
            extraction_method="none",
        )
    
    # Step 1: Try LLM
    llm = LLMExtractor()
    if llm.is_configured():
        logger.debug("Attempting LLM extraction")
        llm_result = await llm.extract(text)
        
        if llm_result:
            logger.debug(f"LLM extraction succeeded: {llm_result.intent}")
            # Validate required fields
            validated = validate_required_fields(llm_result)
            return validated
        else:
            logger.debug("LLM extraction failed, falling back to rules")
    else:
        logger.debug("LLM not configured, using rules")
    
    # Step 2: Fallback to rule engine
    rule_extractor = RuleExtractor()
    rule_result = rule_extractor.extract(text)
    
    logger.debug(f"Rule extraction: {rule_result.intent} (confidence: {rule_result.confidence})")
    
    # Step 3: Validate required fields for rule result too
    validated = validate_required_fields(rule_result)
    
    return validated


# Synchronous version for testing
def extract_intent_sync(text: str) -> ExtractedIntent:
    """Synchronous version using only rule engine."""
    if not text or not text.strip():
        return ExtractedIntent(
            intent=IntentType.UNKNOWN,
            confidence=0.0,
            clarification="Empty message",
            extraction_method="none",
        )
    
    rule_extractor = RuleExtractor()
    result = rule_extractor.extract(text)
    return validate_required_fields(result)