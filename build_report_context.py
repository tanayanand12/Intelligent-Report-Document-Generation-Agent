import asyncio
import json
import logging
import os
from dotenv import load_dotenv
from openai import AsyncOpenAI


from due_diligence_service import DueDiligenceService
from context_aggregator import ContextAggregator
from models import SearchResult


logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)
load_dotenv()

# --- THIS IS THE NEW, CRITICAL VARIABLE ---
COMPANY_NAME = "Solaris Endovascular" 
# -----------------------------------------

QUESTIONS_FILE = "questions.json"
OUTPUT_FILE = "context_lake.json"
LLM_MODEL = "gpt-4-turbo-preview"  # Used for the parser
TOP_K_ANALYTICAL = 10
TOP_K_FACTUAL = 10  # Get a few chunks to give the parser context

# --- Initialize OpenAI Client ---
api_key = os.getenv("OPENAI_API_KEY")
if not api_key:
    logger.error("FATAL: OPENAI_API_KEY not found in .env file.")
    exit()
client = AsyncOpenAI(api_key=api_key)

PARSER_SYSTEM_PROMPT = """
You are a world-class data extraction bot. You will be given a User Request (the query) and Raw Text (the context).
Your *only* job is to extract the answer to the User Request from the Raw Text and return it as a single, valid JSON object.

**Rules:**
1.  **ALWAYS respond with a single, valid JSON object.** Do not use markdown, do not write any explanatory text.
2.  If the User Request asks for a table (like a 'CAP Table'), return a JSON list of objects.
3.  If the User Request asks for a list of items (like 'Checks Performed'), return a JSON object containing a list: `{"data": ["item1", "item2", ...]}`.
4.  If the User Request asks for a single fact (like a 'legal name' or a 'link'), return a JSON object: `{"data": "The Fact"}`.
5.  If the User Request asks for a large block of text (like a 'biography' or 'term sheet'), return a JSON object: `{"data": "The full text..."}`.
6.  If the User Request asks for a dynamic list of items (like 'all biographies'), return a JSON *dictionary* where the key is the item name and the value is the data (e.g., `{"Bill Kearns": "...", "Kathryn Kuan": "..."}`).
7.  If you *cannot* find the answer in the Raw Text, return: `{"data": "Not found in provided text."}`.
"""

async def _parse_artifact_to_json(artifact_key: str, final_query: str, raw_chunks: list[SearchResult]) -> dict:
    """
    Uses a generic LLM parser to turn raw text chunks into a clean JSON object.
    Returns a structured error object on failure.
    """
    # 1. Handle "No RAG Context"
    if not raw_chunks:
        logger.debug(f"No RAG context found for artifact '{artifact_key}'.")
        return {"data": None, "error": "No RAG context found."}

    consolidated_text = "\n\n---\n\n".join([chunk.chunk.text for chunk in raw_chunks])
    
    user_prompt = f"""
    **User Request:**
    {final_query}

    **Key to Extract:**
    {artifact_key}

    **Raw Text:**
    {consolidated_text}
    """

    # --- ADDED LOGGING ---
    logger.info(f"--- PARSER LLM REQUEST for '{artifact_key}' ---")
    # Use logger.debug for the full (potentially massive) prompt
    logger.debug(f"PROMPT:\n{user_prompt}")
    # --- End of new logging ---

    try:
        response = await client.chat.completions.create(
            model=LLM_MODEL,
            messages=[
                {"role": "system", "content": PARSER_SYSTEM_PROMPT},
                {"role": "user", "content": user_prompt}
            ],
            temperature=0.0,
            response_format={"type": "json_object"}
        )
        parsed_json_string = response.choices[0].message.content
        
        # --- ADDED LOGGING ---
        logger.info(f"--- PARSER LLM RESPONSE for '{artifact_key}' ---")
        logger.debug(f"RAW OUTPUT:\n{parsed_json_string}")
        # --- End of new logging ---
        
        parsed_json = json.loads(parsed_json_string)

        # 2. Handle Parser "Not Found"
        # Check for the exact signal from our system prompt
        if parsed_json.get("data") == "Not found in provided text.":
            logger.debug(f"Parser could not find artifact '{artifact_key}'.")
            # --- MODIFIED: Return structured error ---
            return {"data": None, "error": "Not found in provided text."}

        # If data is found, return the full JSON object
        return parsed_json

    except Exception as e:
        # 3. Handle Parsing Errors
        logger.error(f"Failed to parse artifact '{artifact_key}': {e}. Returning None.")
        # --- MODIFIED: Return structured error ---
        return {"data": None, "error": f"LLM parsing failed: {e}"}

def format_context_for_llm(section_context: list[SearchResult]) -> str:
    """
    Formats analytical context chunks into a single string.
    """
    context_chunks = []
    for i, result in enumerate(section_context, 1):
        metadata = result.chunk.metadata
        doc_name = metadata.get('pdf_name', metadata.get('document_name', 'Unknown Document'))
        page_num = metadata.get('page_number', 'N/A')
        
        chunk_text = (
            f"Source [{i}]: {doc_name} (Page {page_num}) - Relevance: {result.score:.2f}\n"
            f"{result.chunk.text}"
        )
        context_chunks.append(chunk_text)
    
    return "\n\n".join(context_chunks)

async def main():
    """
    Main script to build the structured context lake.
    NOW IMPLEMENTS "QUERY SCOPING" with COMPANY_NAME.
    """
    logger.info(f"--- Starting Report Context Lake Builder (V5: Query Scoping) for: {COMPANY_NAME} ---")

    # --- 1. Load the Questions Template ---
    try:
        with open(QUESTIONS_FILE, 'r') as f:
            questions_data = json.load(f)
        report_sections = questions_data["ultimate_due_diligence_extraction_weapon"]
        logger.info(f"Successfully loaded {len(report_sections)} sections from '{QUESTIONS_FILE}'.")
    except Exception as e:
        logger.error(f"FATAL: Error parsing '{QUESTIONS_FILE}': {e}")
        return

    # --- 2. Initialize Core Services ---
    logger.info("Initializing DueDiligenceService...")
    dd_service = DueDiligenceService(openai_api_key=api_key)
    load_success = dd_service.load_database_from_gcs(
        bucket_name=os.getenv("GCS_BUCKET_NAME"),
        index_file="indexes/local_agent/due-diligence/due-diligence.index",
        documents_file="indexes/local_agent/due-diligence/due-diligence.documents"
    )
    if not load_success:
        logger.error("FATAL: Failed to load database from GCS. Aborting.")
        return
    logger.info("Vector DB and services loaded successfully.")

    context_aggregator = ContextAggregator(
        search_engine=dd_service.search_engine,
        embed_query_func=dd_service.embed_query
    )

    # --- 3. Process Each Section ---
    full_context_lake = {}
    total_start_time = asyncio.get_event_loop().time()

    for section_name, section_config in report_sections.items():
        logger.info(f"--- Processing section: '{section_name}' ---")
        artifacts = {}
        analytical_llm_context = ""
        
        # --- 3a. Process Factual Retrieval (Find and Parse) ---
        factual_questions_dict = section_config.get("factual_retrieval", {})
        
        for artifact_key, query_template in factual_questions_dict.items():
            
            final_query = query_template.format(COMPANY_NAME=COMPANY_NAME)
            logger.debug(f"Finding/Parsing Fact '{artifact_key}' with query: \"{final_query}\"")
            
            raw_chunks: list[SearchResult] = await context_aggregator.build_section_context_lake(
                section_questions=[final_query],
                top_k_per_question=TOP_K_FACTUAL
            )
            
            artifacts[artifact_key] = await _parse_artifact_to_json(artifact_key, final_query, raw_chunks)

        # --- MODIFIED: 3b. Process Structured Data (Find and Parse) ---
        structured_questions_dict = section_config.get("structured_extraction", {})
        
        for artifact_key, query_template in structured_questions_dict.items():
            
            final_query = query_template.format(COMPANY_NAME=COMPANY_NAME)
            logger.debug(f"Finding/Parsing Structure '{artifact_key}' with query: \"{final_query}\"")
            
            raw_chunks: list[SearchResult] = await context_aggregator.build_section_context_lake(
                section_questions=[final_query],
                top_k_per_question=TOP_K_FACTUAL # Can tune this K later
            )
            
            artifacts[artifact_key] = await _parse_artifact_to_json(artifact_key, final_query, raw_chunks)
        # --- END OF MODIFICATION ---

        # --- 3c. Process Analytical Synthesis (Find Prose) ---
        analytical_questions_list = section_config.get("analytical_synthesis", [])
        
        if analytical_questions_list:
            scoped_analytical_queries = [q.format(COMPANY_NAME=COMPANY_NAME) for q in analytical_questions_list]
            
            analytical_context_results: list[SearchResult] = await context_aggregator.build_section_context_lake(
                section_questions=scoped_analytical_queries,
                top_k_per_question=TOP_K_ANALYTICAL
            )
            analytical_llm_context = format_context_for_llm(analytical_context_results)
        
        # --- 3d. Store the final structured object ---
        full_context_lake[section_name] = {
            "artifacts": artifacts,
            "analytical_context": analytical_llm_context
        }

    total_end_time = asyncio.get_event_loop().time()
    logger.info(f"--- All sections processed in {total_end_time - total_start_time:.2f} seconds ---")

    # --- 4. Save the Final Context Lake to a File ---
    try:
        with open(OUTPUT_FILE, 'w') as f:
            json.dump(full_context_lake, f, indent=2)
        logger.info(f"✅ Success! Full structured context lake saved to '{OUTPUT_FILE}'.")
    except Exception as e:
        logger.error(f"Failed to save output file: {e}")

if __name__ == "__main__":
    asyncio.run(main())