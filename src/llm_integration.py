"""
LLM integration with primary (OpenAI) and fallback (Anthropic, Gemini) support
"""
import logging
import json
from typing import Dict, Optional
from tenacity import retry, stop_after_attempt, wait_exponential
from config.settings import (
    OPENAI_API_KEY, OPENAI_MODEL, ANTHROPIC_API_KEY, ANTHROPIC_MODEL,
    ENABLE_FALLBACK, FALLBACK_MODE_MSG
)
from config.prompts import SYSTEM_PROMPT, VULNERABILITY_ASSESSMENT_PROMPT, CHAIN_OF_THOUGHT_PROMPT

logger = logging.getLogger(__name__)


class LLMIntegration:
    """Multi-provider LLM integration with graceful fallback"""
    
    def __init__(self):
        self.openai_client = None
        self.anthropic_client = None
        self.current_provider = None
        self.fallback_active = False
        
        # Initialize OpenAI
        if OPENAI_API_KEY:
            try:
                from openai import OpenAI
                self.openai_client = OpenAI(api_key=OPENAI_API_KEY)
                logger.info("OpenAI client initialized (GPT-4)")
            except Exception as e:
                logger.warning(f"Failed to init OpenAI: {str(e)}")
        
        # Initialize Anthropic
        if ANTHROPIC_API_KEY:
            try:
                from anthropic import Anthropic
                self.anthropic_client = Anthropic(api_key=ANTHROPIC_API_KEY)
                logger.info("Anthropic client initialized (Claude)")
            except Exception as e:
                logger.warning(f"Failed to init Anthropic: {str(e)}")
    
    @retry(stop=stop_after_attempt(2), wait=wait_exponential(multiplier=1, min=4, max=10))
    def call_openai(self, system_prompt: str, user_message: str, max_tokens: int = 1500) -> Optional[str]:
        """Call OpenAI GPT-4 with retry logic"""
        try:
            response = self.openai_client.chat.completions.create(
                model=OPENAI_MODEL,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_message}
                ],
                max_tokens=max_tokens,
                temperature=0.1,  # Low temp for consistency
                top_p=0.95
            )
            self.current_provider = "openai"
            logger.info("OpenAI call succeeded")
            return response.choices[0].message.content
        except Exception as e:
            logger.error(f"OpenAI call failed: {str(e)}")
            raise
    
    @retry(stop=stop_after_attempt(2), wait=wait_exponential(multiplier=1, min=4, max=10))
    def call_anthropic(self, system_prompt: str, user_message: str, max_tokens: int = 1500) -> Optional[str]:
        """Call Anthropic Claude with retry logic"""
        try:
            response = self.anthropic_client.messages.create(
                model=ANTHROPIC_MODEL,
                max_tokens=max_tokens,
                system=system_prompt,
                messages=[
                    {"role": "user", "content": user_message}
                ]
            )
            self.current_provider = "anthropic"
            logger.info("Anthropic call succeeded")
            return response.content[0].text
        except Exception as e:
            logger.error(f"Anthropic call failed: {str(e)}")
            raise
    
    def generate_assessment(self, user_input: str, retrieved_context: Dict) -> Dict:
        """Generate vulnerability assessment using LLM (with fallback)"""
        
        # Prepare context
        context_text = self._format_context(retrieved_context)
        
        # Prepare prompt using Chain-of-Thought
        user_message = (
            VULNERABILITY_ASSESSMENT_PROMPT
            .replace("{user_input}", user_input)
            .replace("{retrieved_context}", context_text)
        )
        
        # Try primary provider (OpenAI)
        if self.openai_client:
            try:
                logger.info("Attempting OpenAI...")
                response = self.call_openai(SYSTEM_PROMPT, user_message)

                self.fallback_active = False
                return {
                    "status": "success",
                    "provider": "openai",
                    "response": response,
                    "fallback": False
                }
            except Exception as e:
                logger.error(f"OpenAI failed, trying fallback: {str(e)}")
                llm_error = str(e)
                # keep error for debugging
                self._last_llm_error = llm_error

        
        # Try fallback provider (Anthropic)
        if self.anthropic_client and ENABLE_FALLBACK:
            try:
                logger.info("Attempting Anthropic (Claude) fallback...")
                response = self.call_anthropic(SYSTEM_PROMPT, user_message)
                self.fallback_active = True
                return {
                    "status": "success",
                    "provider": "anthropic",
                    "response": response,
                    "fallback": True
                }
            except Exception as e:
                logger.error(f"Anthropic also failed: {str(e)}")
        
        # All LLM providers failed - return raw context
        logger.critical("All LLM providers failed, activating fallback mode")
        return self._generate_fallback_response(user_input, retrieved_context)
    
    def _format_context(self, retrieved_context: Dict) -> str:
        """Format retrieved context for prompt"""
        chunks = retrieved_context.get("context", {}).get("context_chunks", [])
        if not chunks:
            return "[No relevant documentation retrieved]"
        
        formatted = []
        for i, chunk in enumerate(chunks, 1):
            text = chunk.get("text", "")[:500]  # Truncate for token efficiency
            metadata = chunk.get("metadata", {})
            score = chunk.get("relevance_score", 0)
            formatted.append(
                f"[Document {i}] {metadata.get('source', 'Unknown')} "
                f"(p.{metadata.get('page', '?')}, score: {score:.2f}):\\n{text}\\n"
            )
        
        return "\\n---\\n".join(formatted)
    
    def _generate_fallback_response(self, user_input: str, retrieved_context: Dict) -> Dict:
        """Generate response when all LLM providers fail"""
        chunks = retrieved_context.get("context", {}).get("context_chunks", [])
        citations = retrieved_context.get("context", {}).get("citations", {})
        
        # Format retrieved chunks for display
        chunks_text = []
        for chunk in chunks[:5]:  # Show top 5
            text = chunk.get("text", "")
            metadata = chunk.get("metadata", {})
            chunks_text.append(
                f"** {metadata.get('source', 'Unknown')} (Page {metadata.get('page', '?')})**\\n{text}\\n"
            )
        
        fallback_msg = FALLBACK_MODE_MSG
        doc_names = list(citations.keys())
        page_numbers = [str(p) for doc_pages in citations.values() for p in doc_pages]
        
        fallback_response = f"""{fallback_msg}

RETRIEVED DOCUMENTATION:
{''.join(chunks_text)}

DOCUMENT SOURCES: {', '.join(doc_names)}
PAGES: {', '.join(set(page_numbers))}

Note: AI analysis is offline. Please review the retrieved documentation manually."""
        
        return {
            "status": "fallback",
            "provider": "none",
            "response": fallback_response,
            "fallback": True,
            "message": "All LLM providers failed. Displaying raw context.",
            "llm_error": getattr(self, "_last_llm_error", None),
            "context_chunks": len(chunks),
            "sources": doc_names
        }

