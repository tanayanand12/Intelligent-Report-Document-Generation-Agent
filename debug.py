import asyncio
import json
import logging
import os
from dotenv import load_dotenv
from openai import AsyncOpenAI

# Import components from your existing project
from due_diligence_service import DueDiligenceService
from context_aggregator import ContextAggregator
from models import SearchResult

# --- MASTER CONFIGURATION ---
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)
load_dotenv()

# --- !!! CHOOSE YOUR TEST RUN HERE !!! ---

# --- CONFIG 1: THE "BAD" REPORT (SOLARIS) ---
RUN_CONFIG = {
    "COMPANY_NAME": "Solaris Endovascular",
    # We MUST filter for Solaris, otherwise we'll get the clean Transradial data
    # Update this to match the metadata tag for your 'output1.pdf'
    "METADATA_FILTER": {"pdf_name": "output1.pdf"}, 
    "DEBUG_FILE": "debug_solaris_provenance.json"
}

# --- CONFIG 2: THE "GOOD" REPORT (TRANSRADIAL) ---
# RUN_CONFIG = {
#     "COMPANY_NAME": "Transradial Technologies",
#     # This filter isolates *only* the clean Keiretsu report
#     "METADATA_FILTER": {"pdf_name": "Transradial Technologies Keiretsu Due Diligence Report March 2025.pdf"},
#     "DEBUG_FILE": "debug_transradial_provenance.json"
# }
# ----------------------------------------------

QUESTIONS_FILE = "questions.json" # Use the "tuned" (keyword-focused) version
OUTPUT_FILE = "context_lake.json" # This will be the main output
LLM_MODEL = "gpt-4-turbo-preview"
TOP_K_ANALYTICAL = 7
TOP_K_FACTUAL = 5 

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

async def _parse_artifact_to_json(artifact_key: str, final_query: str, raw_chunks: list[SearchResult]) -> tuple[dict, str]:
    """
    Uses a generic LLM parser to turn raw text chunks into a clean JSON object.
    
    *** NEW: Returns (parsed_json, consolidated_text) for logging. ***
    """
    if not raw_chunks:
        return ({"data": "No context found by RAG."}, "No context found by RAG.")

    consolidated_text = "\n\n---\n\n".join([chunk.chunk.text for chunk in raw_chunks])
    
    user_prompt = f"""
    **User Request:**
    {final_query}

    **Key to Extract:**
    {artifact_key}

    **Raw Text:**
    {consolidated_text}
    """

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
        return (json.loads(parsed_json_string), consolidated_text)

    except Exception as e:
        logger.error(f"Failed to parse artifact '{artifact_key}': {e}")
        return ({"data": f"Error during parsing: {e}"}, consolidated_text)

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
    NOW IMPLEMENTS "QUERY SCOPING", "METADATA FILTERING", and "DEBUG LOGGING".
    """
    COMPANY_NAME = RUN_CONFIG["COMPANY_NAME"]
    METADATA_FILTER = RUN_CONFIG["METADATA_FILTER"]
    DEBUG_FILE = RUN_CONFIG["DEBUG_FILE"]
    
    logger.info(f"--- Starting Report Context Lake Builder (V7: Provenance Logging) ---")
    logger.info(f"Target Company: {COMPANY_NAME}")
    logger.info(f"Metadata Filter: {METADATA_FILTER}")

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
    debug_log = [] # <--- NEW: Initialize our debug log
    total_start_time = asyncio.get_event_loop().time()

    for section_name, section_config in report_sections.items():
        logger.info(f"--- Processing section: '{section_name}' ---")
        artifacts = {}
        analytical_llm_context = ""
        
        # --- 3a. Process Factual Retrieval (Find and Parse) ---
        factual_questions_dict = section_config.get("factual_retrieval", {})
        
        for artifact_key, query_template in factual_questions_dict.items():
            
            final_query = query_template.format(COMPANY_NAME=COMPANY_NAME)
            logger.debug(f"Finding/Parsing '{artifact_key}' with query: \"{final_query}\"")
            
            # 1. FIND (RAG) - NOW WITH FILTER
            raw_chunks: list[SearchResult] = await context_aggregator.build_section_context_lake(
                section_questions=[final_query],
                top_k_per_question=TOP_K_FACTUAL,
            )
            
            # 2. PARSE (LLM)
            parsed_json, raw_text_for_parser = await _parse_artifact_to_json(artifact_key, final_query, raw_chunks)
            artifacts[artifact_key] = parsed_json # Save clean JSON to main output

            # 3. LOG FOR DEBUGGING <--- NEW
            debug_log.append({
                "section": section_name,
                "artifact_key": artifact_key,
                "final_query": final_query,
                "raw_context_retrieved": raw_text_for_parser,
                "parser_output_json": parsed_json
            })

        # --- 3b. Process Analytical Synthesis (Find Prose) ---
        analytical_questions_list = section_config.get("analytical_synthesis", [])
        
        if analytical_questions_list:
            scoped_analytical_queries = [q.format(COMPANY_NAME=COMPANY_NAME) for q in analytical_questions_list]
            analytical_context_results: list[SearchResult] = await context_aggregator.build_section_context_lake(
                section_questions=scoped_analytical_queries,
                top_k_per_question=TOP_K_ANALYTICAL,
            )
            analytical_llm_context = format_context_for_llm(analytical_context_results)
        
        # --- 3c. Store the final structured object ---
        full_context_lake[section_name] = {
            "artifacts": artifacts,
            "analytical_context": analytical_llm_context
        }

    total_end_time = asyncio.get_event_loop().time()
    logger.info(f"--- All sections processed in {total_end_time - total_start_time:.2f} seconds ---")

    # --- 4. Save the Final Context Lake ---
    try:
        with open(OUTPUT_FILE, 'w') as f:
            json.dump(full_context_lake, f, indent=2)
        logger.info(f"✅ Success! Full structured context lake saved to '{OUTPUT_FILE}'.")
    except Exception as e:
        logger.error(f"Failed to save output file: {e}")

    # --- 5. Save the Debug Log <--- NEW
    try:
        with open(DEBUG_FILE, 'w') as f:
            json.dump(debug_log, f, indent=2)
        logger.info(f"✅ Success! Debug provenance log saved to '{DEBUG_FILE}'.")
    except Exception as e:
        logger.error(f"Failed to save debug log file: {e}")

if __name__ == "__main__":
    asyncio.run(main())