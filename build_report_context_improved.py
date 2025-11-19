import json
import logging
from openai import OpenAI
from typing import Dict, Any
import os
import re
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class RobustContextBuilder:
    """
    FIXED: More robust context building that handles extraction failures gracefully
    """
    
    def __init__(self):
        api_key = os.getenv("OPENAI_API_KEY")
        if not api_key:
            raise ValueError("OPENAI_API_KEY not found in environment variables")
        self.client = OpenAI(api_key=api_key)
        
    def clean_llm_response(self, response_text: str) -> str:
        """
        Clean LLM response to extract valid JSON
        """
        # Remove markdown code blocks
        response_text = re.sub(r'```json\s*', '', response_text)
        response_text = re.sub(r'```\s*$', '', response_text)
        
        # Try to find JSON object
        json_match = re.search(r'\{.*\}', response_text, re.DOTALL)
        if json_match:
            return json_match.group(0)
        
        return response_text
        
    def extract_with_robust_fallback(self, content: str, extraction_prompt: str, section_name: str) -> Dict[str, Any]:
        """
        Extract information with multiple fallback strategies
        """
        try:
            # First attempt with structured prompt
            structured_prompt = f"""
            Extract information for the {section_name} section. Return ONLY valid JSON in this exact format:
            {{
                "artifacts": {{
                    "key1": {{"data": "value1"}},
                    "key2": {{"data": "value2"}}
                }},
                "analytical_context": "Brief summary of extracted information"
            }}

            {extraction_prompt}

            Content to analyze: {content[:2000]}...
            
            Remember: Return ONLY the JSON object, no other text.
            """
            
            response = self.client.chat.completions.create(
                model="gpt-4-turbo-preview",
                messages=[
                    {"role": "system", "content": "You are a data extraction expert. Return only valid JSON. No explanations, no markdown, just the JSON object."},
                    {"role": "user", "content": structured_prompt}
                ],
                temperature=0.1,
                max_tokens=1500
            )
            
            response_text = response.choices[0].message.content.strip()
            
            # Clean and parse response
            cleaned_response = self.clean_llm_response(response_text)
            extracted_data = json.loads(cleaned_response)
            
            # Validate structure
            if "artifacts" in extracted_data and "analytical_context" in extracted_data:
                logger.info(f"✅ Successfully extracted data for {section_name}")
                return extracted_data
            else:
                raise ValueError("Invalid structure returned")
                
        except json.JSONDecodeError as e:
            logger.warning(f"JSON parsing failed for {section_name}: {e}")
            return self._try_simple_extraction(content, section_name)
        except Exception as e:
            logger.warning(f"Extraction failed for {section_name}: {e}")
            return self._try_simple_extraction(content, section_name)
    
    def _try_simple_extraction(self, content: str, section_name: str) -> Dict[str, Any]:
        """
        Fallback: Simple text-based extraction when JSON fails
        """
        try:
            simple_prompt = f"""
            For the {section_name} section, extract any relevant information as simple text. 
            Just provide key facts, no JSON formatting required.
            
            Content: {content[:1000]}...
            """
            
            response = self.client.chat.completions.create(
                model="gpt-4-turbo-preview",
                messages=[
                    {"role": "system", "content": "Extract key information as simple text"},
                    {"role": "user", "content": simple_prompt}
                ],
                temperature=0.1,
                max_tokens=1000
            )
            
            extracted_text = response.choices[0].message.content.strip()
            
            # Create structure from extracted text
            return {
                "artifacts": {
                    f"{section_name}_extracted_info": {"data": extracted_text}
                },
                "analytical_context": f"Extracted information for {section_name}: {extracted_text[:200]}..."
            }
            
        except Exception as e:
            logger.error(f"Simple extraction also failed for {section_name}: {e}")
            return self._get_minimal_fallback(section_name)
    
    def _get_minimal_fallback(self, section_name: str) -> Dict[str, Any]:
        """
        Last resort: Minimal structure when everything fails
        """
        return {
            "artifacts": {
                f"{section_name}_status": {"data": "Extraction failed - requires manual input"}
            },
            "analytical_context": f"Automated extraction failed for {section_name}. Manual review and input required."
        }
    
    def build_context_lake(self, document_content: str, questions_config: Dict) -> Dict[str, Any]:
        """
        Build context lake with robust error handling
        """
        context_lake = {}
        
        # Use the document content if provided, otherwise use sample content
        if not document_content or document_content.strip() == "":
            document_content = """
            Sample due diligence document content. In a real implementation,
            this would contain the extracted content from uploaded PDF documents
            or other data sources provided by the user.
            """
        
        sections = questions_config.get("ultimate_due_diligence_extraction_weapon", {})
        
        for section_name, section_config in sections.items():
            logger.info(f"🔍 Processing section: {section_name}")
            
            # Create focused extraction prompt
            factual_queries = section_config.get('factual_retrieval', {})
            analytical_queries = section_config.get('analytical_synthesis', [])
            
            extraction_prompt = f"""
            Focus on extracting information related to: {section_name}
            
            Look for data related to these areas:
            {json.dumps(factual_queries, indent=2) if factual_queries else "General information about this section"}
            
            Also consider these analytical aspects:
            {analytical_queries[:3] if analytical_queries else ["General analysis"]}
            """
            
            context_lake[section_name] = self.extract_with_robust_fallback(
                content=document_content,
                extraction_prompt=extraction_prompt,
                section_name=section_name
            )
        
        return context_lake

def main():
    """
    Main execution with comprehensive error handling
    """
    try:
        logger.info("🚀 Starting ROBUST Context Building")
        
        # Load questions configuration
        try:
            with open("questions.json", "r") as f:
                questions_config = json.load(f)
            logger.info("✅ Questions configuration loaded")
        except FileNotFoundError:
            logger.error("❌ questions.json not found!")
            return
        except json.JSONDecodeError as e:
            logger.error(f"❌ Invalid JSON in questions.json: {e}")
            return
        
        # For now, use sample content. In production, this would come from document processing
        document_content = """
        This is sample document content for due diligence extraction.
        In a production system, this would be replaced with actual
        content extracted from uploaded documents, PDFs, or other data sources.
        
        The system is designed to extract relevant information and structure it
        for report generation, including financial data, management information,
        competitive analysis, and other due diligence materials.
        """
        
        # Build context with robust extraction
        builder = RobustContextBuilder()
        context_lake = builder.build_context_lake(document_content, questions_config)
        
        # Save context lake
        with open("context_lake.json", "w") as f:
            json.dump(context_lake, f, indent=2)
        
        logger.info("✅ Context lake built successfully!")
        logger.info(f"📊 Generated {len(context_lake)} sections")
        
        # Summary of what was extracted
        total_artifacts = sum(len(section.get('artifacts', {})) for section in context_lake.values())
        logger.info(f"🎯 Total artifacts extracted: {total_artifacts}")
        
    except Exception as e:
        logger.error(f"❌ Context building failed: {e}")
        
        # Create absolute minimal fallback
        minimal_context = {
            "general_information": {
                "artifacts": {
                    "status": {"data": "System requires manual configuration"}
                },
                "analytical_context": "Automated processing failed. Manual setup required."
            }
        }
        
        with open("context_lake.json", "w") as f:
            json.dump(minimal_context, f, indent=2)
        
        logger.info("📝 Created minimal context lake for manual completion")

if __name__ == "__main__":
    main()