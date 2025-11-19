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

# # --- File and Section Configuration ---
# PROMPTS_FILE = "prompts.json"  # The new file you just created
# CONTEXT_LAKE_FILE = "context_lake.json"
# OUTPUT_DIR = "report_sections"
# TARGET_SECTION = "general_information"
# LLM_MODEL = "gpt-4-turbo-preview"

# async def generate_content_for_section(
#     section_name: str, 
#     prompts_data: dict, 
#     context_data: dict
# ) -> str | None:
#     """
#     Generates markdown content for a single report section using the LLM.
#     """
#     logger.info(f"--- Starting content generation for section: '{section_name}' ---")

#     # --- 1. Extract required data for the section ---
#     try:
#         section_prompt_template = prompts_data["report_generation_prompts"][section_name]["prompt"]
#         global_formatting = prompts_data["global_formatting_requirements"]
#         section_context_llm = context_data[section_name]["context_llm"]
#     except KeyError as e:
#         logger.error(f"FATAL: Could not find key {e} in the input JSON files for section '{section_name}'.")
#         return None

#     # --- 2. Assemble the final, complete prompt ---
#     # Replace the placeholder with the actual context
#     prompt_with_data = section_prompt_template.replace("[EXTRACTED_DATA]", section_context_llm)

#     # Combine the section-specific prompt with the global formatting rules
#     final_prompt = (
#         f"{prompt_with_data}\n\n"
#         "---\n\n"
#         "**IMPORTANT GLOBAL REQUIREMENTS:**\n"
#         "You must adhere to the following global formatting and professional standards for your entire response:\n\n"
#         f"{json.dumps(global_formatting, indent=2)}"
#     )

#     logger.info("Final prompt has been assembled. Preparing to call LLM...")
#     # For debugging, you can uncomment the next line to see the full prompt
#     # print(final_prompt)

#     # --- 3. Call the OpenAI API ---
#     try:
#         api_key = os.getenv("OPENAI_API_KEY")
#         if not api_key:
#             logger.error("FATAL: OPENAI_API_KEY not found in .env file.")
#             return None
        
#         client = AsyncOpenAI(api_key=api_key)

#         logger.info(f"Calling model '{LLM_MODEL}' to generate content...")
#         response = await client.chat.completions.create(
#             model=LLM_MODEL,
#             messages=[
#                 {"role": "system", "content": "You are a world-class due diligence analyst. Your task is to generate a specific section of a professional report based on the user's instructions and provided data. You must follow all formatting and structural requirements precisely."},
#                 {"role": "user", "content": final_prompt}
#             ],
#             temperature=0.1,  # Low temperature for factual, consistent output
#             max_tokens=4096,   # Generous token limit for long sections
#         )
        
#         generated_content = response.choices[0].message.content
#         logger.info("Successfully received content from the LLM.")
#         return generated_content

#     except Exception as e:
#         logger.error(f"An error occurred while calling the OpenAI API: {e}")
#         return None

# async def main():
#     """
#     Main function to load data and run the generation for the target section.
#     """
#     try:
#         with open(PROMPTS_FILE, 'r') as f:
#             prompts_data = json.load(f)
#         with open(CONTEXT_LAKE_FILE, 'r') as f:
#             context_data = json.load(f)
#     except FileNotFoundError as e:
#         logger.error(f"FATAL: Could not find a required file: {e}. Please ensure both '{PROMPTS_FILE}' and '{CONTEXT_LAKE_FILE}' exist.")
#         return

#     # Generate content for the target section
#     markdown_content = await generate_content_for_section(TARGET_SECTION, prompts_data, context_data)

#     # --- 4. Save the Output ---
#     if markdown_content:
#         # Create output directory if it doesn't exist
#         os.makedirs(OUTPUT_DIR, exist_ok=True)
#         output_filename = os.path.join(OUTPUT_DIR, f"01_{TARGET_SECTION}.md")
        
#         try:
#             with open(output_filename, 'w', encoding='utf-8') as f:
#                 f.write(markdown_content)
#             logger.info(f"✅ Success! Section content saved to '{output_filename}'.")
            
#             # Print to console for immediate review
#             print("\n--- GENERATED MARKDOWN ---")
#             print(markdown_content)
#             print("--------------------------\n")

#         except Exception as e:
#             logger.error(f"Failed to save output file: {e}")
#     else:
#         logger.error("Content generation failed. No output was produced.")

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

# --- File and Section Configuration ---
PROMPTS_FILE = "prompts.json"
CONTEXT_LAKE_FILE = "context_lake.json"
OUTPUT_DIR = "report_sections"
# --- !!! SET YOUR TARGET SECTION HERE !!! ---
TARGET_SECTION = "management"  # <-- Change this to test different sections
LLM_MODEL = "gpt-4-turbo-preview"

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

async def generate_content_for_section(
    section_name: str, 
    prompts_data: dict, 
    context_data: dict
) -> str | None:
    """
    Generates markdown content for a single report section using the LLM.
    This version uses Jinja2 for advanced prompt templating.
    """
    logger.info(f"--- Starting content generation for section: '{section_name}' ---")

    # --- 1. Extract required data for the section ---
    try:
        # Load the prompt *template string* from the loaded JSON
        section_prompt_template_string = prompts_data["report_generation_prompts"][section_name]["prompt"]
        
        # Get the structured context for this section
        section_context = context_data[section_name]
        
        # Get global formatting
        global_formatting = prompts_data["global_formatting_requirements"]

    except KeyError as e:
        logger.error(f"FATAL: Could not find key {e} in the input JSON files for section '{section_name}'.")
        return None

    # --- 2. Assemble the final, complete prompt using Jinja2 ---
    try:
        # Create a Jinja template object from the string
        template = jinja_env.from_string(section_prompt_template_string)
        
        # Create the full data payload to render the template
        render_data = {
            "analytical_context": section_context.get("analytical_context", ""),
            "artifacts": section_context.get("artifacts", {})
        }
        
        # "Render" the prompt, filling in all the variables, loops, etc.
        prompt_with_data = template.render(render_data)

    except Exception as e:
        logger.error(f"FATL: Failed to render Jinja2 template for '{section_name}': {e}")
        # Print debug info
        logger.debug(f"Template String: {section_prompt_template_string}")
        logger.debug(f"Render Data: {render_data}")
        return None

    # Combine the rendered section prompt with the global formatting rules
    final_prompt = (
        f"{prompt_with_data}\n\n"
        "---\n\n"
        "**IMPORTANT GLOBAL REQUIREMENTS:**\n"
        "You must adhere to the following global formatting and professional standards for your entire response:\n\n"
        f"{json.dumps(global_formatting, indent=2)}"
    )

    logger.info("Final prompt has been assembled. Preparing to call LLM...")
    # For debugging, you can uncomment the next line to see the full prompt
    # print(final_prompt) 

    # --- 3. Call the OpenAI API ---
    try:
        logger.info(f"Calling model '{LLM_MODEL}' to generate content...")
        response = await client.chat.completions.create(
            model=LLM_MODEL,
            messages=[
                {"role": "system", "content": "You are a world-class due diligence analyst. Your task is to generate a specific section of a professional report. You must follow all formatting and structural requirements precisely, including iterating over any JSON data provided and formatting it as requested."},
                {"role": "user", "content": final_prompt}
            ],
            temperature=0.1,
            max_tokens=4096,
        )
        
        generated_content = response.choices[0].message.content
        logger.info("Successfully received content from the LLM.")
        return generated_content

    except Exception as e:
        logger.error(f"An error occurred while calling the OpenAI API: {e}")
        return None

async def main():
    """
    Main function to load data and run the generation for the target section.
    """
    try:
        with open(PROMPTS_FILE, 'r') as f:
            prompts_data = json.load(f)
        with open(CONTEXT_LAKE_FILE, 'r') as f:
            context_data = json.load(f)
    except FileNotFoundError as e:
        logger.error(f"FATAL: Could not find a required file: {e}. Please ensure both '{PROMPTS_FILE}' and '{CONTEXT_LAKE_FILE}' exist.")
        return
    except json.JSONDecodeError as e:
        logger.error(f"FATAL: Failed to parse JSON in file. {e}")
        return

    # Generate content for the target section
    markdown_content = await generate_content_for_section(TARGET_SECTION, prompts_data, context_data)

    # --- 4. Save the Output ---
    if markdown_content:
        # Create output directory if it doesn't exist
        os.makedirs(OUTPUT_DIR, exist_ok=True)
        output_filename = os.path.join(OUTPUT_DIR, f"{TARGET_SECTION}.md") # Simplified naming
        
        try:
            with open(output_filename, 'w', encoding='utf-8') as f:
                f.write(markdown_content)
            logger.info(f"✅ Success! Section content saved to '{output_filename}'.")
            
            # Print to console for immediate review
            print(f"\n--- GENERATED MARKDOWN ({output_filename}) ---")
            print(markdown_content)
            print("--------------------------------------\n")

        except Exception as e:
            logger.error(f"Failed to save output file: {e}")
    else:
        logger.error("Content generation failed. No output was produced.")

if __name__ == "__main__":
    asyncio.run(main())