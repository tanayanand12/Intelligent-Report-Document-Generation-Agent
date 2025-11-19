# import asyncio
# import json
# import logging
# import os
# from dotenv import load_dotenv
# from openai import AsyncOpenAI

# # --- Configuration ---
# logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
# logger = logging.getLogger(__name__)
# load_dotenv()

# # --- File and Model Configuration ---
# PROMPTS_FILE = "prompts.json"
# CONTEXT_LAKE_FILE = "context_lake.json"
# OUTPUT_DIR = "report_sections"
# LLM_MODEL = "gpt-4-turbo-preview"

# # IMPORTANT: Controls how many parallel requests are sent to OpenAI at once.
# # Start low (5-10) and increase if your rate limits allow.
# MAX_CONCURRENT_REQUESTS = 10

# async def generate_section_content(
#     section_name: str,
#     prompts_data: dict,
#     context_data: dict,
#     client: AsyncOpenAI,
#     semaphore: asyncio.Semaphore,
#     section_index: int
# ) -> str | None:
#     """
#     Generates and saves the markdown content for a single report section.
#     Returns the path to the saved file on success.
#     """
#     async with semaphore: # Wait for a free slot
#         logger.info(f"-> Starting generation for section: '{section_name}'")
#         start_time = asyncio.get_event_loop().time()

#         try:
#             # 1. Assemble the prompt
#             section_prompt_template = prompts_data["report_generation_prompts"][section_name]["prompt"]
#             global_formatting = prompts_data["global_formatting_requirements"]
#             section_context_llm = context_data[section_name]["context_llm"]

#             prompt_with_data = section_prompt_template.replace("[EXTRACTED_DATA]", section_context_llm)
#             final_prompt = (
#                 f"{prompt_with_data}\n\n---\n\n"
#                 "**IMPORTANT GLOBAL REQUIREMENTS:**\n"
#                 "You must adhere to the following global formatting and professional standards for your entire response:\n\n"
#                 f"{json.dumps(global_formatting, indent=2)}"
#             )

#             # 2. Call the LLM
#             response = await client.chat.completions.create(
#                 model=LLM_MODEL,
#                 messages=[
#                     {"role": "system", "content": "You are a world-class due diligence analyst. Your task is to generate a specific section of a professional report based on the user's instructions and provided data. You must follow all formatting and structural requirements precisely."},
#                     {"role": "user", "content": final_prompt}
#                 ],
#                 temperature=0.1, max_tokens=4096,
#             )
#             generated_content = response.choices[0].message.content

#             # 3. Save the output to a file
#             output_filename = os.path.join(OUTPUT_DIR, f"{section_index:02d}_{section_name}.md")
#             with open(output_filename, 'w', encoding='utf-8') as f:
#                 f.write(generated_content)
            
#             end_time = asyncio.get_event_loop().time()
#             logger.info(f"<- Finished '{section_name}' in {end_time - start_time:.2f}s. Saved to '{output_filename}'")
#             return output_filename
#         except Exception as e:
#             logger.error(f"!! Failed to generate section '{section_name}': {e}")
#             return None

# async def main():
#     """
#     Orchestrates the parallel generation of all report sections.
#     """
#     total_start_time = asyncio.get_event_loop().time()
#     os.makedirs(OUTPUT_DIR, exist_ok=True)

#     # --- 1. Load All Necessary Data ---
#     try:
#         with open(PROMPTS_FILE, 'r') as f: prompts_data = json.load(f)
#         with open(CONTEXT_LAKE_FILE, 'r') as f: context_data = json.load(f)
#     except FileNotFoundError as e:
#         logger.error(f"FATAL: Missing a required file: {e}.")
#         return

#     # --- 2. Parallel Generation of Narrative Sections ---
#     api_key = os.getenv("OPENAI_API_KEY")
#     if not api_key:
#         logger.error("FATAL: OPENAI_API_KEY is not set.")
#         return

#     client = AsyncOpenAI(api_key=api_key)
#     semaphore = asyncio.Semaphore(MAX_CONCURRENT_REQUESTS)
    
#     # Get all sections EXCEPT 'executive_summary' for parallel processing
#     sections_to_generate = [s for s in prompts_data["report_generation_prompts"].keys() if s != "executive_summary"]
    
#     logger.info(f"--- Starting parallel generation of {len(sections_to_generate)} sections (Concurrency: {MAX_CONCURRENT_REQUESTS}) ---")
    
#     tasks = []
#     for i, section_name in enumerate(sections_to_generate, 1):
#         task = generate_section_content(section_name, prompts_data, context_data, client, semaphore, i)
#         tasks.append(task)
        
#     # Run all narrative sections concurrently
#     narrative_files = await asyncio.gather(*tasks)
#     narrative_files = [f for f in narrative_files if f] # Filter out any failures

#     if not narrative_files:
#         logger.error("No narrative sections were generated successfully. Aborting.")
#         return

#     # --- 3. Sequential Generation of Executive Summary ---
#     logger.info("--- Generating Executive Summary using the combined content of all other sections ---")
    
#     # Combine content from all generated files
#     combined_narrative_content = ""
#     for file_path in sorted(narrative_files):
#         with open(file_path, 'r', encoding='utf-8') as f:
#             combined_narrative_content += f.read() + "\n\n---\n\n"
    
#     # Use the combined content as the context for the summary
#     context_data["executive_summary"] = {"context_llm": combined_narrative_content}
    
#     # Call the generation function just for the summary
#     summary_file = await generate_section_content(
#         section_name="executive_summary",
#         prompts_data=prompts_data,
#         context_data=context_data,
#         client=client,
#         semaphore=semaphore, # Use semaphore even for one call for consistency
#         section_index=0 # Place summary at the beginning
#     )

#     # --- 4. Final Report ---
#     total_end_time = asyncio.get_event_loop().time()
#     logger.info("--- Full Report Generation Complete ---")
#     logger.info(f"Total time taken: {total_end_time - total_start_time:.2f} seconds.")
#     if summary_file:
#         logger.info(f"✅ All sections saved successfully in the '{OUTPUT_DIR}' directory.")
#     else:
#         logger.warning("Narrative sections were generated, but the executive summary failed.")

# if __name__ == "__main__":
#     asyncio.run(main())

import asyncio
import json
import logging
import os
from dotenv import load_dotenv
from openai import AsyncOpenAI
from jinja2 import Environment, FileSystemLoader, select_autoescape

# --- Configuration ---
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)
load_dotenv()

# --- File and Model Configuration ---
PROMPTS_FILE = "prompts.json"
CONTEXT_LAKE_FILE = "context_lake.json"
OUTPUT_DIR = "report_sections"
LLM_MODEL = "gpt-4-turbo-preview"

# Controls how many parallel requests are sent to OpenAI at once.
MAX_CONCURRENT_REQUESTS = 5 # Start low

# --- Initialize OpenAI Client ---
api_key = os.getenv("OPENAI_API_KEY")
if not api_key:
    logger.error("FATAL: OPENAI_API_KEY not found in .env file.")
    exit()
client = AsyncOpenAI(api_key=api_key)

# --- Initialize Jinja2 Environment ---
# We tell Jinja to load templates from the current directory
template_loader = FileSystemLoader(searchpath=".")
jinja_env = Environment(
    loader=template_loader,
    autoescape=select_autoescape(default=False)  # We trust our content
)
# Add a 'default' filter to Jinja to prevent errors on missing keys
jinja_env.globals.update(default=lambda value, default='': value if value else default)


async def generate_section_content(
    section_name: str,
    prompts_data: dict,
    context_data: dict,
    client: AsyncOpenAI,
    semaphore: asyncio.Semaphore,
    section_index: int
) -> str | None:
    """
    Generates and saves the markdown content for a single report section
    using Jinja2 templating and the structured context.
    Returns the path to the saved file on success.
    """
    async with semaphore: # Wait for a free slot
        logger.info(f"-> Starting generation for section: '{section_name}'")
        start_time = asyncio.get_event_loop().time()

        try:
            # 1. Get the prompt template string
            section_prompt_template_string = prompts_data["report_generation_prompts"][section_name]["prompt"]
            
            # 2. Get the structured context for this section
            section_context = context_data[section_name]
            
            # 3. Get global formatting
            global_formatting = prompts_data["global_formatting_requirements"]

            # 4. Create the data payload for Jinja
            render_data = {
                "analytical_context": section_context.get("analytical_context", ""),
                "artifacts": section_context.get("artifacts", {})
            }

            # 5. Render the prompt with Jinja2
            template = jinja_env.from_string(section_prompt_template_string)
            prompt_with_data = template.render(render_data)

            # 6. Assemble final prompt with global rules
            final_prompt = (
                f"{prompt_with_data}\n\n---\n\n"
                "**IMPORTANT GLOBAL REQUIREMENTS:**\n"
                "You must adhere to the following global formatting and professional standards for your entire response:\n\n"
                f"{json.dumps(global_formatting, indent=2)}"
            )
            
            # For debugging, uncomment the next line
            # logger.debug(f"FINAL PROMPT for {section_name}:\n{final_prompt}")

            # 7. Call the LLM
            response = await client.chat.completions.create(
                model=LLM_MODEL,
                messages=[
                    {"role": "system", "content": "You are a world-class due diligence analyst. Your task is to generate a specific section of a professional report. You must follow all formatting and structural requirements precisely, including iterating over any JSON data provided and formatting it as requested."},
                    {"role": "user", "content": final_prompt}
                ],
                temperature=0.1, max_tokens=4096,
            )
            generated_content = response.choices[0].message.content

            # 8. Save the output to a file
            output_filename = os.path.join(OUTPUT_DIR, f"{section_index:02d}_{section_name}.md")
            with open(output_filename, 'w', encoding='utf-8') as f:
                f.write(generated_content)
            
            end_time = asyncio.get_event_loop().time()
            logger.info(f"<- Finished '{section_name}' in {end_time - start_time:.2f}s. Saved to '{output_filename}'")
            return output_filename
            
        except Exception as e:
            logger.error(f"!! Failed to generate section '{section_name}': {e}")
            # Log more details on error
            if 'section_context' in locals():
                 logger.error(f"Context for failed section: {section_context}")
            else:
                logger.error(f"Could not even load context for section '{section_name}'")
            return None

async def main():
    """
    Orchestrates the parallel generation of ALL report sections.
    """
    total_start_time = asyncio.get_event_loop().time()
    os.makedirs(OUTPUT_DIR, exist_ok=True)

    # --- 1. Load All Necessary Data ---
    try:
        with open(PROMPTS_FILE, 'r') as f: prompts_data = json.load(f)
        with open(CONTEXT_LAKE_FILE, 'r') as f: context_data = json.load(f)
    except FileNotFoundError as e:
        logger.error(f"FATAL: Missing a required file: {e}.")
        return
    except json.JSONDecodeError as e:
        logger.error(f"FATAL: Could not parse {e.file_path}. Check for syntax errors.")
        return

    # --- 2. Parallel Generation of ALL Sections ---
    # We now generate ALL sections in parallel, including the executive summary.
    # The 'build_report_context.py' script is responsible for getting the right context for every section.
    
    sections_to_generate = list(prompts_data["report_generation_prompts"].keys())
    
    logger.info(f"--- Starting parallel generation of {len(sections_to_generate)} sections (Concurrency: {MAX_CONCURRENT_REQUESTS}) ---")
    
    semaphore = asyncio.Semaphore(MAX_CONCURRENT_REQUESTS)
    tasks = []
    
    # We create a mapping of section names to their desired index (for file naming)
    # This is more robust than just iterating.
    section_order = {
        "executive_summary": 0,
        "general_information": 1,
        "due_diligence_team_biographies": 2,
        "product_and_technology": 3,
        "intellectual_property": 4,
        "sales_and_marketing": 5,
        "competition": 6,
        "management": 7,
        "finance_and_deal_terms": 8,
        "term_sheet": 9,
        "background_check": 10,
        "investor_reference_letters": 11
    }
    
    # Get all sections from prompts_data and sort them by our defined order
    sorted_sections = sorted(
        sections_to_generate, 
        key=lambda s: section_order.get(s, 99) # Put known sections in order, unknowns at end
    )
    
    for section_name in sorted_sections:
        if section_name not in context_data:
            logger.warning(f"Skipping section '{section_name}': No context found in '{CONTEXT_LAKE_FILE}'.")
            continue
            
        section_index = section_order.get(section_name, 99)
        task = generate_section_content(
            section_name, 
            prompts_data, 
            context_data, 
            client, 
            semaphore, 
            section_index
        )
        tasks.append(task)
        
    # Run all sections concurrently
    generated_files = await asyncio.gather(*tasks)
    generated_files = [f for f in generated_files if f] # Filter out any failures

    # --- 3. Final Report ---
    total_end_time = asyncio.get_event_loop().time()
    logger.info("--- Full Report Generation Complete ---")
    logger.info(f"Total time taken: {total_end_time - total_start_time:.2f} seconds.")
    
    if len(generated_files) == len(tasks):
        logger.info(f"✅ All {len(generated_files)} sections saved successfully in the '{OUTPUT_DIR}' directory.")
    else:
        logger.warning(f"Generation finished with {len(generated_files)} successful sections and {len(tasks) - len(generated_files)} failures.")

if __name__ == "__main__":
    asyncio.run(main())