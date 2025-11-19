import asyncio
import json
import logging
import os
import glob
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
ASSETS_DIR = "report_assets"
LLM_MODEL = "gpt-4-turbo-preview"

# Controls how many parallel requests are sent to OpenAI at once.
MAX_CONCURRENT_REQUESTS = 5

# --- Initialize OpenAI Client ---
api_key = os.getenv("OPENAI_API_KEY")
if not api_key:
    logger.error("FATAL: OPENAI_API_KEY not found in .env file.")
    exit()
client = AsyncOpenAI(api_key=api_key)

# --- Initialize Jinja2 Environment ---
template_loader = FileSystemLoader(searchpath=".")
jinja_env = Environment(
    loader=template_loader,
    autoescape=select_autoescape(default=False)
)
jinja_env.globals.update(default=lambda value, default='': value if value else default)

def discover_generated_visuals() -> dict:
    """
    CRITICAL FIX: Discover what visuals were actually generated
    """
    visual_inventory = {}
    
    if not os.path.exists(ASSETS_DIR):
        logger.warning(f"No assets directory found: {ASSETS_DIR}")
        return visual_inventory
    
    # Find all image files
    image_extensions = ['*.png', '*.jpg', '*.jpeg', '*.svg', '*.gif']
    
    for extension in image_extensions:
        pattern = os.path.join(ASSETS_DIR, extension)
        for image_path in glob.glob(pattern):
            image_name = os.path.basename(image_path)
            image_key = os.path.splitext(image_name)[0]  # Remove extension
            
            # Determine what section this visual belongs to
            section_mapping = {
                'cap_table': 'finance_and_deal_terms',
                'market_analysis': 'sales_and_marketing',
                'org_chart': 'management',
                'financial': 'finance_and_deal_terms',
                'competitive': 'competition',
                'timeline': 'product_and_technology'
            }
            
            section = 'general_information'  # Default
            for key_term, mapped_section in section_mapping.items():
                if key_term in image_key.lower():
                    section = mapped_section
                    break
            
            if section not in visual_inventory:
                visual_inventory[section] = []
            
            visual_inventory[section].append({
                'filename': image_name,
                'path': f"{ASSETS_DIR}/{image_name}",
                'caption': image_key.replace('_', ' ').title(),
                'type': 'chart'
            })
            
            logger.info(f"📊 Discovered visual: {image_name} → {section}")
    
    return visual_inventory

def create_enhanced_visual_context(visual_inventory: dict) -> dict:
    """
    CRITICAL FIX: Create context that tells LLM about available visuals
    """
    visual_context = {}
    
    for section, visuals in visual_inventory.items():
        visual_refs = []
        for visual in visuals:
            visual_refs.append(f"![{visual['caption']}]({visual['path']})")
        
        visual_context[section] = {
            'available_visuals': visual_refs,
            'visual_count': len(visual_refs),
            'visual_instruction': f"IMPORTANT: Include these {len(visual_refs)} visual(s) in your response using the exact markdown syntax provided."
        }
    
    return visual_context

async def generate_section_with_visuals(
    section_name: str,
    prompts_data: dict,
    context_data: dict,
    visual_context: dict,
    client: AsyncOpenAI,
    semaphore: asyncio.Semaphore,
    section_index: int
) -> str | None:
    """
    ENHANCED: Generate section content that includes visual references
    """
    async with semaphore:
        logger.info(f"-> Starting generation for section: '{section_name}' (with visual integration)")
        start_time = asyncio.get_event_loop().time()

        try:
            # 1. Get the prompt template string
            section_prompt_template_string = prompts_data["report_generation_prompts"][section_name]["prompt"]
            
            # 2. Get the structured context for this section
            section_context = context_data[section_name]
            
            # 3. Get global formatting
            global_formatting = prompts_data["global_formatting_requirements"]
            
            # 4. CRITICAL: Add visual context
            section_visual_context = visual_context.get(section_name, {})

            # 5. Create the data payload for Jinja
            render_data = {
                "analytical_context": section_context.get("analytical_context", ""),
                "artifacts": section_context.get("artifacts", {}),
                "visuals": section_visual_context.get("available_visuals", []),
                "visual_instruction": section_visual_context.get("visual_instruction", "")
            }

            # 6. Render the prompt with Jinja2
            template = jinja_env.from_string(section_prompt_template_string)
            prompt_with_data = template.render(render_data)

            # 7. CRITICAL: Add visual integration instructions
            visual_integration_instruction = ""
            if section_visual_context.get('available_visuals'):
                visual_integration_instruction = f"""
                
**CRITICAL - VISUAL INTEGRATION:**
This section has {section_visual_context['visual_count']} generated visual(s) that MUST be included:

{chr(10).join(section_visual_context['available_visuals'])}

YOU MUST:
1. Include these visuals at appropriate points in your response
2. Use the EXACT markdown syntax provided above
3. Add descriptive text explaining what each visual shows
4. Reference the visuals in your narrative (e.g., "As shown in the chart below...")

"""

            # 8. Assemble final prompt with visual instructions
            final_prompt = (
                f"{prompt_with_data}\n\n"
                f"{visual_integration_instruction}"
                "---\n\n"
                "**IMPORTANT GLOBAL REQUIREMENTS:**\n"
                "You must adhere to the following global formatting and professional standards for your entire response:\n\n"
                f"{json.dumps(global_formatting, indent=2)}"
            )

            # 9. Call the LLM with enhanced context
            response = await client.chat.completions.create(
                model=LLM_MODEL,
                messages=[
                    {"role": "system", "content": "You are a world-class due diligence analyst. Your task is to generate a specific section of a professional report. You must include ALL provided visual elements using the exact markdown syntax given. Reference visuals naturally in your narrative."},
                    {"role": "user", "content": final_prompt}
                ],
                temperature=0.1, max_tokens=4096,
            )
            generated_content = response.choices[0].message.content

            # 10. Save the output to a file
            output_filename = os.path.join(OUTPUT_DIR, f"{section_index:02d}_{section_name}.md")
            with open(output_filename, 'w', encoding='utf-8') as f:
                f.write(generated_content)
            
            end_time = asyncio.get_event_loop().time()
            
            # 11. Verify visual inclusion
            visual_count = len(section_visual_context.get('available_visuals', []))
            included_visuals = generated_content.count('![')
            
            if visual_count > 0:
                if included_visuals >= visual_count:
                    logger.info(f"<- ✅ Finished '{section_name}' in {end_time - start_time:.2f}s. Included {included_visuals}/{visual_count} visuals")
                else:
                    logger.warning(f"<- ⚠️ Finished '{section_name}' in {end_time - start_time:.2f}s. Only included {included_visuals}/{visual_count} visuals")
            else:
                logger.info(f"<- ✅ Finished '{section_name}' in {end_time - start_time:.2f}s. No visuals for this section")
                
            return output_filename
            
        except Exception as e:
            logger.error(f"!! Failed to generate section '{section_name}': {e}")
            return None

async def main():
    """
    ENHANCED: Orchestrates report generation with automatic visual integration
    """
    total_start_time = asyncio.get_event_loop().time()
    os.makedirs(OUTPUT_DIR, exist_ok=True)

    # --- 1. Discover Available Visuals ---
    logger.info("🔍 Discovering generated visuals...")
    visual_inventory = discover_generated_visuals()
    visual_context = create_enhanced_visual_context(visual_inventory)
    
    total_visuals = sum(len(visuals) for visuals in visual_inventory.values())
    if total_visuals > 0:
        logger.info(f"📊 Found {total_visuals} visuals across {len(visual_inventory)} sections")
    else:
        logger.info("📝 No visuals found - generating text-only report")

    # --- 2. Load All Necessary Data ---
    try:
        with open(PROMPTS_FILE, 'r') as f: prompts_data = json.load(f)
        with open(CONTEXT_LAKE_FILE, 'r') as f: context_data = json.load(f)
    except FileNotFoundError as e:
        logger.error(f"FATAL: Missing a required file: {e}.")
        return
    except json.JSONDecodeError as e:
        logger.error(f"FATAL: Could not parse JSON file. Check for syntax errors.")
        return

    # --- 3. Parallel Generation with Visual Integration ---
    sections_to_generate = list(prompts_data["report_generation_prompts"].keys())
    
    logger.info(f"--- Starting parallel generation of {len(sections_to_generate)} sections with visual integration ---")
    
    semaphore = asyncio.Semaphore(MAX_CONCURRENT_REQUESTS)
    tasks = []
    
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
    
    sorted_sections = sorted(
        sections_to_generate, 
        key=lambda s: section_order.get(s, 99)
    )
    
    for section_name in sorted_sections:
        if section_name not in context_data:
            logger.warning(f"Skipping section '{section_name}': No context found in '{CONTEXT_LAKE_FILE}'.")
            continue
            
        section_index = section_order.get(section_name, 99)
        task = generate_section_with_visuals(
            section_name, 
            prompts_data, 
            context_data, 
            visual_context,
            client, 
            semaphore, 
            section_index
        )
        tasks.append(task)
        
    # Run all sections concurrently
    generated_files = await asyncio.gather(*tasks)
    generated_files = [f for f in generated_files if f]

    # --- 4. Final Summary ---
    total_end_time = asyncio.get_event_loop().time()
    logger.info("--- ENHANCED Report Generation Complete ---")
    logger.info(f"Total time taken: {total_end_time - total_start_time:.2f} seconds.")
    
    if len(generated_files) == len(tasks):
        logger.info(f"✅ All {len(generated_files)} sections generated with visual integration!")
        if total_visuals > 0:
            logger.info(f"📊 Report includes {total_visuals} visual elements")
    else:
        logger.warning(f"Generation finished with {len(generated_files)} successful sections and {len(tasks) - len(generated_files)} failures.")

if __name__ == "__main__":
    asyncio.run(main())