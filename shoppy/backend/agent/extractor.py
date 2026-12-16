"""Main intent extraction orchestrator."""

import logging

from backend.agent.llm import LLMExtractor
from backend.agent.rule_engine import RuleExtractor
from backend.agent.schemas import (
    REQUIRED_FIELDS,
    ExtractedIntent,
    IntentType,
)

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
            product_resolution=intent.product_resolution,
        )
    
    return intent


def _generate_missing_field_clarification(
    intent: IntentType, 
    missing: list[str], 
    spoken_product: str | None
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
        return "To check stock, I need the product name. Example: 'how much rice left'"
    elif intent == IntentType.PURCHASE_REMINDER:
        return f"To create a reminder, I need: {', '.join(missing_desc)}. Example: 'remind me to order 10 kg aata'"
    else:
        return f"Missing: {', '.join(missing_desc)}"


def _check_conflicts(llm_result: ExtractedIntent, rule_result: ExtractedIntent) -> ExtractedIntent | None:
    """
    Check for conflicts between LLM and rule results.
    Returns a conflict clarification intent if conflicts exist, None otherwise.
    """
    # A rule-side ambiguous product is a hard stop even if the LLM
    # confidently selected one candidate from the same utterance.
    if (
        rule_result.product_resolution is not None
        and rule_result.product_resolution.status == "AMBIGUOUS"
    ):
        candidates = [
            candidate.name
            for candidate in rule_result.product_resolution.candidates
        ]
        clarification = (
            "I found more than one possible product"
            + (f" ({', '.join(candidates)})" if candidates else "")
            + ". Which product did you mean?"
        )
        return ExtractedIntent(
            intent=IntentType.UNKNOWN,
            product_name=None,
            quantity=None,
            unit=None,
            confidence=0.0,
            missing_fields=[],
            clarification=clarification,
            extraction_method="llm+rules",
            spoken_product_name=(
                rule_result.spoken_product_name
                or rule_result.product_resolution.spoken_phrase
            ),
            product_resolution=rule_result.product_resolution,
        )

    # Conflict C: Conflicting intents
    if llm_result.intent != rule_result.intent:
        if rule_result.intent != IntentType.UNKNOWN and llm_result.intent != IntentType.UNKNOWN:
            # Both have valid but different intents
            conflict_clarification = f"Conflicting interpretations: LLM says {llm_result.intent}, rules say {rule_result.intent}. Please clarify."
            return ExtractedIntent(
                # UNKNOWN is deliberately non-executable. Never expose either
                # interpretation as an actionable transaction after a conflict.
                intent=IntentType.UNKNOWN,
                product_name=None,
                quantity=None,
                unit=None,
                confidence=0.0,
                missing_fields=[],
                clarification=conflict_clarification,
                extraction_method="llm+rules",
                spoken_product_name=(
                    llm_result.spoken_product_name
                    or rule_result.spoken_product_name
                    or llm_result.product_name
                    or rule_result.product_name
                ),
            )
    
    # Conflict D: Conflicting products
    if (llm_result.product_name and rule_result.product_name and 
        llm_result.product_name != rule_result.product_name):
        conflict_clarification = f"Conflicting products: LLM says {llm_result.product_name}, rules say {rule_result.product_name}. Please clarify."
        return ExtractedIntent(
            # Product disagreement is also non-executable; retaining the LLM's
            # product_name here could allow a downstream caller to sell the wrong item.
            intent=IntentType.UNKNOWN,
            product_name=None,
            quantity=None,
            unit=None,
            confidence=0.0,
            missing_fields=[],
            clarification=conflict_clarification,
            extraction_method="llm+rules",
            spoken_product_name=(
                llm_result.spoken_product_name
                or rule_result.spoken_product_name
                or f"{llm_result.product_name} / {rule_result.product_name}"
            ),
        )
    
    return None


def _merge_extraction_results(
    llm_result: ExtractedIntent,
    rule_result: ExtractedIntent
) -> ExtractedIntent:
    """
    Merge LLM and rule extraction results safely.
    
    Rules:
    A. Compatible results -> merge, recalculate missing fields
    B. Unknown rule result -> preserve valid LLM info
    """
    # Rule B: Unknown rule result -> preserve valid LLM info (but mark as merged)
    if rule_result.intent == IntentType.UNKNOWN:
        return ExtractedIntent(
            intent=llm_result.intent,
            product_name=llm_result.product_name,
            quantity=llm_result.quantity,
            unit=llm_result.unit,
            confidence=max(llm_result.confidence, rule_result.confidence),
            missing_fields=llm_result.missing_fields,
            clarification=llm_result.clarification,
            extraction_method="llm+rules",
            spoken_product_name=llm_result.spoken_product_name or rule_result.spoken_product_name,
        )
    
    # Rule A: Compatible incomplete results - merge
    merged_intent = llm_result.intent
    
    # Merge fields: prefer LLM, fall back to rules
    product_name = llm_result.product_name or rule_result.product_name
    quantity = llm_result.quantity if llm_result.quantity is not None else rule_result.quantity
    unit = llm_result.unit or rule_result.unit
    spoken_product = llm_result.spoken_product_name or rule_result.spoken_product_name
    
    # Use higher confidence
    confidence = max(llm_result.confidence, rule_result.confidence)
    
    # Recalculate missing fields from merged values
    required = REQUIRED_FIELDS.get(merged_intent, [])
    missing = []
    for field in required:
        value = None
        if field == "product_name":
            value = product_name
        elif field == "quantity":
            value = quantity
        elif field == "unit":
            value = unit
        if value is None:
            missing.append(field)
    
    # Generate clarification if still missing fields
    clarification = None
    if missing:
        clarification = _generate_missing_field_clarification(merged_intent, missing, None)
    
    return ExtractedIntent(
        intent=merged_intent,
        product_name=product_name,
        quantity=quantity,
        unit=unit,
        confidence=confidence,
        missing_fields=missing,
        clarification=clarification,
        extraction_method="llm+rules",
        spoken_product_name=spoken_product,
    )


async def extract_intent(text: str) -> ExtractedIntent:
    """
    Main entry point for intent extraction (async).
    
    Pipeline:
    1. Try LLM extraction (if configured)
    2. Validate LLM response
    3. Try rule engine
    4. Check for conflicts between LLM and rules
    5. Merge results (prefer LLM, fall back to rules for missing fields)
    6. Return validated ExtractedIntent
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
        else:
            logger.debug("LLM extraction failed, falling back to rules")
    else:
        logger.debug("LLM not configured, using rules")
        llm_result = None
    
    # Step 2: Fallback to rule engine (async)
    rule_extractor = RuleExtractor()
    rule_result = await rule_extractor.extract_async(text)
    
    logger.debug(f"Rule extraction: {rule_result.intent} (confidence: {rule_result.confidence})")
    
    # Step 3: Handle LLM result
    if llm_result:
        # If LLM returned UNKNOWN intent, fall back to rules entirely
        if llm_result.intent == IntentType.UNKNOWN:
            logger.debug("LLM returned UNKNOWN, using rules")
            return validate_required_fields(rule_result)
        
        # Check for conflicts between LLM and rules
        conflict_result = _check_conflicts(llm_result, rule_result)
        if conflict_result:
            logger.debug("Conflict detected between LLM and rules")
            return validate_required_fields(conflict_result)
        
        # Check if LLM result is complete
        llm_required = REQUIRED_FIELDS.get(llm_result.intent, [])
        llm_complete = all(getattr(llm_result, field) is not None for field in llm_required)
        
        if not llm_complete:
            logger.debug("Merging incomplete LLM result with rules")
            merged = _merge_extraction_results(llm_result, rule_result)
            return validate_required_fields(merged)
        
        # LLM result is complete
        # If rules return UNKNOWN, still merge to mark as llm+rules
        if rule_result.intent == IntentType.UNKNOWN:
            logger.debug("LLM complete but rules UNKNOWN, merging")
            merged = _merge_extraction_results(llm_result, rule_result)
            return validate_required_fields(merged)
        
        # LLM result is complete and valid, rules have valid intent -> return LLM as-is
        logger.debug("LLM result complete and valid, no conflicts -> returning LLM result")
        return validate_required_fields(llm_result)
    
    # Step 4: Only rule result available
    return validate_required_fields(rule_result)


def extract_intent_sync(text: str) -> ExtractedIntent:
    """Synchronous version using only rule engine (sync)."""
    if not text or not text.strip():
        return ExtractedIntent(
            intent=IntentType.UNKNOWN,
            confidence=0.0,
            clarification="Empty message",
            extraction_method="none",
        )
    
    rule_extractor = RuleExtractor()
    result = rule_extractor.extract_sync(text)
    return validate_required_fields(result)
