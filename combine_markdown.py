# import os
# import logging
# from datetime import datetime

# # --- Configuration ---
# logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
# logger = logging.getLogger(__name__)

# MARKDOWN_DIR = "report_sections" # Folder with 00_..., 01_... md files
# MASTER_MD_FILENAME_BASE = "Master_Due_Diligence_Report_Transradial" # Base name for output
# REPORT_TITLE = "Due Diligence Report: Transradial Technologies" # For potential inclusion
# REPORT_DATE = datetime.now().strftime('%B %d, %Y')

# def combine_markdown_files(output_filename: str):
#     """
#     Finds all .md files, sorts them, and combines them into a single master file.
#     """
#     logger.info("--- Starting Markdown File Combination ---")

#     # --- 1. Find and Sort Markdown Files ---
#     try:
#         md_files = sorted([
#             os.path.join(MARKDOWN_DIR, f)
#             for f in os.listdir(MARKDOWN_DIR)
#             if f.endswith(".md")
#         ])
#         if not md_files:
#             logger.error(f"No Markdown files found in directory: '{MARKDOWN_DIR}'")
#             return None
#         logger.info(f"Found {len(md_files)} markdown files to combine:")
#         for f in md_files:
#             logger.info(f"  - {os.path.basename(f)}")
#     except Exception as e:
#         logger.error(f"Error listing markdown files: {e}")
#         return None

#     # --- 2. Concatenate Content ---
#     full_markdown_content = f"# {REPORT_TITLE}\n\n**Date:** {REPORT_DATE}\n\n---\n\n" # Add Title and Date

#     for md_file in md_files:
#         try:
#             with open(md_file, 'r', encoding='utf-8') as f:
#                 logger.info(f"Reading: {os.path.basename(md_file)}")
#                 # Add a page break command before major sections (H2) if desired for PDF
#                 # This is a common markdown extension, but support varies.
#                 # full_markdown_content += "\n\\newpage\n\n"
#                 full_markdown_content += f.read() + "\n\n---\n\n" # Add separator
#         except Exception as e:
#             logger.error(f"Could not read file {md_file}: {e}. Skipping.")
#             continue # Skip faulty files

#     # --- 3. Save Master File ---
#     try:
#         with open(output_filename, 'w', encoding='utf-8') as f:
#             f.write(full_markdown_content)
#         logger.info(f"✅ Success! Combined markdown saved to '{output_filename}'.")
#         return output_filename
#     except Exception as e:
#         logger.error(f"Failed to save master markdown file: {e}")
#         return None

# if __name__ == "__main__":
#     master_file = f"{MASTER_MD_FILENAME_BASE}_{datetime.now().strftime('%Y%m%d')}.md"
#     combine_markdown_files(master_file)

import os
import re
import logging
from datetime import datetime

# --- Configuration ---
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

MARKDOWN_DIR = "report_sections"  
COMPANY_NAME = "Transradial Technologies" # <-- We make this a variable
REPORT_TITLE = f"Due Diligence Report: {COMPANY_NAME}"
MASTER_MD_FILENAME_BASE = f"Master_Due_Diligence_Report_{COMPANY_NAME.replace(' ', '_')}"
REPORT_DATE = datetime.now().strftime('%B %d, %Y')

def create_slug(header_text: str) -> str:
    """
    Creates a GitHub-style markdown anchor slug from a header title.
    e.g., "## My Great Section" -> "my-great-section"
    """
    header_text = header_text.strip().lstrip('#').strip() 
    slug = header_text.lower()
    slug = re.sub(r'[^a-z0-9 ]', '', slug) # Remove special chars
    slug = slug.replace(' ', '-') # Replace spaces
    return slug

def combine_markdown_files(output_filename: str):
    """
    Finds all .md files, sorts them, generates a Table of Contents,
    and combines them into a single master file.
    """
    logger.info("--- Starting Smart Markdown File Combination (with TOC) ---")

    # --- 1. Find and Sort Markdown Files ---
    try:
        md_files = sorted([
            os.path.join(MARKDOWN_DIR, f)
            for f in os.listdir(MARKDOWN_DIR)
            if f.endswith(".md")
        ])
        if not md_files:
            logger.error(f"No Markdown files found in directory: '{MARKDOWN_DIR}'")
            return None
        logger.info(f"Found {len(md_files)} markdown files to combine.")
    except Exception as e:
        logger.error(f"Error listing markdown files: {e}")
        return None

    # --- 2. Concatenate Content and Build TOC ---
    toc_entries = []
    combined_content = ""

    for md_file in md_files:
        try:
            with open(md_file, 'r', encoding='utf-8') as f:
                logger.info(f"Reading: {os.path.basename(md_file)}")
                file_content = f.read()
                
                # Find the main header (##) of the file
                header_match = re.search(r'##\s+(.*)', file_content)
                
                if header_match:
                    header_title = header_match.group(1).strip()
                    header_slug = create_slug(header_title)
                    
                    # Add to TOC
                    toc_entries.append(f"* [{header_title}](#{header_slug})")
                    
                    # Add to main content
                    combined_content += file_content + "\n\n---\n\n"
                else:
                    logger.warning(f"No '## Header' found in {md_file}. Appending content without TOC entry.")
                    combined_content += file_content + "\n\n---\n\n"

        except Exception as e:
            logger.error(f"Could not read file {md_file}: {e}. Skipping.")
            continue # Skip faulty files

    # --- 3. Assemble the Final Master File ---
    
    # Create the TOC string
    toc_markdown = "## Table of Contents\n" + "\n".join(toc_entries) + "\n\n---\n\n"
    
    # Create the full report
    full_markdown_content = (
        f"# {REPORT_TITLE}\n\n"
        f"**Date:** {REPORT_DATE}\n\n"
        "---\n\n"
        f"{toc_markdown}"
        f"{combined_content}"
    )

    # --- 4. Save Master File ---
    try:
        with open(output_filename, 'w', encoding='utf-8') as f:
            f.write(full_markdown_content)
        logger.info(f"✅ Success! Combined markdown with TOC saved to '{output_filename}'.")
        return output_filename
    except Exception as e:
        logger.error(f"Failed to save master markdown file: {e}")
        return None

if __name__ == "__main__":
    # The COMPANY_NAME variable at the top is the only thing you need to change.
    master_file = f"{MASTER_MD_FILENAME_BASE}_{datetime.now().strftime('%Y%m%d')}.md"
    combine_markdown_files(master_file)