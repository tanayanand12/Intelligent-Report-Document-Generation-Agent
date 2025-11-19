# import subprocess
# import os

# # Replace 'input.md' with the path to your Markdown file.
# # Replace 'output.pdf' with your desired output filename.
# input_file = "Master_Due_Diligence_Report_Transradial_20251104.md"
# output_file = "output_haule.pdf"

# # Check if the input file exists
# if not os.path.exists(input_file):
#     print(f"Error: The file '{input_file}' was not found.")
# else:
#     try:
#         # Construct the pandoc command
#         command = [
#             "pandoc",
#             input_file,
#             "-o",
#             output_file
#         ]

#         # Run the command
#         subprocess.run(command, check=True)

#         print(f"Successfully converted '{input_file}' to '{output_file}' using pandoc.")
#     except subprocess.CalledProcessError as e:
#         print(f"Pandoc conversion failed with error: {e}")
#     except FileNotFoundError:
#         print("Error: 'pandoc' command not found. Please ensure Pandoc is installed and in your system's PATH.")

# import os
# import shutil
# import subprocess
# from pathlib import Path
# from typing import List, Optional
# from datetime import datetime

# PANDOC_IMAGE = "pandoc/latex:3.7.0.2"  # or pandoc/extra

# def convert_md_to_pdf_docker(
#     input_path: str,
#     output_path: str,
#     extra_args: Optional[List[str]] = None,
#     mount_windows_fonts: bool = True,
#     prefer_docker: bool = True,
# ) -> None:
#     input_path = str(Path(input_path).resolve())
#     output_path = str(Path(output_path).resolve())

#     src_dir = str(Path(input_path).parent.resolve())
#     dst_dir = str(Path(output_path).parent.resolve())
#     if src_dir != dst_dir:
#         raise ValueError("For simplicity, put input and output in the same directory.")

#     if not Path(input_path).exists():
#         raise FileNotFoundError(f"Input file not found: {input_path}")

#     docker_exe = shutil.which("docker")
#     if prefer_docker and not docker_exe:
#         raise RuntimeError("Docker not found. Please install/start Docker Desktop.")

#     in_name = Path(input_path).name
#     out_name = Path(output_path).name

#     args = [
#         in_name,
#         "-o", out_name,
#         "--pdf-engine=xelatex",
#         "--highlight-style=tango",
#         "-V", "geometry:margin=1in",
#         "-V", "fontsize=12pt",
#     ]
#     if extra_args:
#         args += extra_args

#     if docker_exe:
#         cmd = [
#             docker_exe, "run", "--rm",
#             # Mount Windows fonts (optional)
#         ]

#         if mount_windows_fonts and os.name == "nt":
#             fonts_dir = r"C:\Windows\Fonts"
#             if Path(fonts_dir).exists():
#                 cmd += ["-v", f"{fonts_dir}:/usr/share/fonts/truetype/win:ro"]

#         # MOUNT YOUR FOLDER TO /data  ✅
#         cmd += ["-v", f"{src_dir}:/data"]
#         # WORK INSIDE /data  ✅
#         cmd += ["-w", "/data"]

#         # Image (entrypoint is pandoc already)
#         cmd += [PANDOC_IMAGE]

#         # Pandoc args
#         cmd += args

#         print("Running:", " ".join(cmd))
#         subprocess.run(cmd, check=True)
#         print(f"PDF written to: {output_path}")
#         return

#     # Fallback to local pandoc
#     if not prefer_docker:
#         pandoc_exe = shutil.which("pandoc")
#         if not pandoc_exe:
#             raise RuntimeError("Neither Docker nor local pandoc found.")
#         cmd = [pandoc_exe] + args
#         print("Running (local pandoc):", " ".join(cmd))
#         subprocess.run(cmd, cwd=src_dir, check=True)
#         print(f"PDF written to: {output_path}")
#         return

#     raise RuntimeError("Docker not available and fallback disabled.")


# if __name__ == "__main__":
#     input_file = "Master_Due_Diligence_Report_Transradial_20251104.md"
#     output_file = "output1.pdf"
#     start = datetime.now()
#     convert_md_to_pdf_docker(
#         input_path=input_file,
#         output_path=output_file,
#         extra_args=[
#             # "--template=eisvogel",
#             # "--listings",
#         ],
#         mount_windows_fonts=True,
#         prefer_docker=True,
#     )
#     end= datetime.now()
#     print("Time taken:", end - start)

import os
import re
import shutil
import subprocess
import logging
from pathlib import Path
from typing import List, Optional
from datetime import datetime

# --- MASTER CONFIGURATION ---
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# --- THIS IS THE ONLY VARIABLE YOU NEED TO CHANGE ---
COMPANY_NAME = "Solaris Endovascular,"  # e.g., "Transradial Technologies"
# ----------------------------------------------------

# --- Script Configuration ---
MARKDOWN_DIR = "report_sections"  # Input: Where 00_...md files are
FINAL_OUTPUT_DIR = "final_reports"  # Output: Where the final .md and .pdf will be saved
PANDOC_IMAGE = "pandoc/latex:3.7.0.2" #  Docker image

# ==============================================================================
#  STEP 1: LOGIC FROM combine_markdown.py
# ==============================================================================

def create_slug(header_text: str) -> str:
    """
    Creates a GitHub-style markdown anchor slug from a header title.
    e.g., "## My Great Section" -> "my-great-section"
    """
    header_text = header_text.strip().lstrip('#').strip() # Get "My Great Section"
    slug = header_text.lower()
    slug = re.sub(r'[^a-z0-9 ]', '', slug) # Remove special chars
    slug = slug.replace(' ', '-') # Replace spaces
    return slug

def combine_markdown_files(markdown_dir: str, output_md_path: str, report_title: str) -> Optional[str]:
    """
    Finds all .md files, sorts them, generates a TOC, and saves to output_md_path.
    Returns the path to the file on success.
    """
    logger.info(f"Combining markdown files from '{markdown_dir}'...")
    try:
        md_files = sorted([
            os.path.join(markdown_dir, f)
            for f in os.listdir(markdown_dir)
            if f.endswith(".md")
        ])
        if not md_files:
            logger.error(f"No Markdown files found in directory: '{markdown_dir}'")
            return None
    except Exception as e:
        logger.error(f"Error listing markdown files: {e}")
        return None

    toc_entries = []
    combined_content = ""

    for md_file in md_files:
        try:
            with open(md_file, 'r', encoding='utf-8') as f:
                file_content = f.read()
                
                # Find the main header (##) of the file
                header_match = re.search(r'##\s+(.*)', file_content)
                
                if header_match:
                    header_title = header_match.group(1).strip()
                    header_slug = create_slug(header_title)
                    toc_entries.append(f"* [{header_title}](#{header_slug})")
                    combined_content += file_content + "\n\n---\n\n"
                else:
                    logger.warning(f"No '## Header' found in {md_file}. Appending content without TOC entry.")
                    combined_content += file_content + "\n\n---\n\n"
        except Exception as e:
            logger.error(f"Could not read file {md_file}: {e}. Skipping.")
            continue

    toc_markdown = "## Table of Contents\n" + "\n".join(toc_entries) + "\n\n---\n\n"
    
    full_markdown_content = (
        f"# {report_title}\n\n"
        f"**Date:** {datetime.now().strftime('%B %d, %Y')}\n\n"
        "---\n\n"
        f"{toc_markdown}"
        f"{combined_content}"
    )

    try:
        with open(output_md_path, 'w', encoding='utf-8') as f:
            f.write(full_markdown_content)
        logger.info(f"Combined markdown saved to '{output_md_path}'.")
        return output_md_path
    except Exception as e:
        logger.error(f"Failed to save master markdown file: {e}")
        return None

# ==============================================================================
#  STEP 2: LOGIC FROM compile_report.py (Your Docker Script)
# ==============================================================================

def convert_md_to_pdf_docker(
    input_path: str,
    output_path: str,
    extra_args: Optional[List[str]] = None,
    mount_windows_fonts: bool = True,
    prefer_docker: bool = True,
) -> None:
    """
    Converts a markdown file to PDF using pandoc, preferably via Docker.
    (This is your provided function, unchanged).
    """
    logger.info(f"Attempting to convert '{input_path}' to '{output_path}'...")
    
    input_path_obj = Path(input_path).resolve()
    output_path_obj = Path(output_path).resolve()
    
    src_dir = str(input_path_obj.parent)
    dst_dir = str(output_path_obj.parent)
    
    if src_dir != dst_dir:
        # This is a good guardrail, but our main() function ensures this.
        logger.warning(f"Input dir '{src_dir}' and output dir '{dst_dir}' differ. Ensure Docker mount is correct.")

    if not input_path_obj.exists():
        raise FileNotFoundError(f"Input file not found: {input_path}")

    docker_exe = shutil.which("docker")
    if prefer_docker and not docker_exe:
        raise RuntimeError("Docker not found. Please install/start Docker Desktop.")

    in_name = input_path_obj.name
    out_name = output_path_obj.name

    args = [
        in_name,
        "-o", out_name,
        "--pdf-engine=xelatex",
        "--highlight-style=tango",
        "-V", "geometry:margin=1in",
    ]
    if extra_args:
        args += extra_args

    if docker_exe:
        cmd = [docker_exe, "run", "--rm"]

        if mount_windows_fonts and os.name == "nt":
            fonts_dir = r"C:\Windows\Fonts"
            if Path(fonts_dir).exists():
                cmd += ["-v", f"{fonts_dir}:/usr/share/fonts/truetype/win:ro"]

        cmd += ["-v", f"{src_dir}:/data"]
        cmd += ["-w", "/data"]
        cmd += [PANDOC_IMAGE]
        cmd += args

        logger.info(f"Running Docker command: {' '.join(cmd)}")
        subprocess.run(cmd, check=True)
        logger.info(f"PDF written to: {output_path}")
        return

    # Fallback to local pandoc
    if not prefer_docker:
        pandoc_exe = shutil.which("pandoc")
        if not pandoc_exe:
            raise RuntimeError("Neither Docker nor local pandoc found.")
        cmd = [pandoc_exe] + args
        logger.info(f"Running (local pandoc): {' '.join(cmd)}")
        subprocess.run(cmd, cwd=src_dir, check=True)
        logger.info(f"PDF written to: {output_path}")
        return

    raise RuntimeError("Docker not available and fallback disabled.")

# ==============================================================================
#  STEP 3: MAIN ORCHESTRATOR
# ==============================================================================

def main():
    """
    Orchestrates the full report generation pipeline:
    1. Combines all section markdown files into one master file.
    2. Converts the master markdown file into a PDF.
    3. Cleans up the intermediate master markdown file.
    """
    logger.info("--- Starting Full Report Compilation Pipeline ---")
    pipeline_start_time = datetime.now()
    
    os.makedirs(FINAL_OUTPUT_DIR, exist_ok=True)
    
    # --- Define filenames based on our single source of truth ---
    timestamp = datetime.now().strftime('%Y%m%d')
    report_title = f"Due Diligence Report: {COMPANY_NAME}"
    base_name = f"Due_Diligence_Report_{COMPANY_NAME.replace(' ', '_')}_{timestamp}"
    
    # We place the intermediate MD file in the *same* output directory
    # This simplifies the Docker mount logic.
    md_file_path = os.path.join(FINAL_OUTPUT_DIR, f"{base_name}.md")
    pdf_file_path = os.path.join(FINAL_OUTPUT_DIR, f"{base_name}.pdf")

    # --- Step 1: Combine Markdown Files ---
    logger.info(f"Step 1/3: Combining markdown sections for '{COMPANY_NAME}'...")
    master_md_file = combine_markdown_files(
        markdown_dir=MARKDOWN_DIR,
        output_md_path=md_file_path,
        report_title=report_title
    )
    
    if not master_md_file:
        logger.error("Markdown combination failed. Aborting PDF compilation.")
        return

    # --- Step 2: Convert MD to PDF ---
    logger.info(f"Step 2/3: Converting '{master_md_file}' to PDF...")
    try:
        convert_md_to_pdf_docker(
            input_path=master_md_file,
            output_path=pdf_file_path,
            extra_args=[], # Add extra pandoc args here if needed
            mount_windows_fonts=True,
            prefer_docker=True,
        )
        logger.info(f"✅ Success! Final PDF compiled to '{pdf_file_path}'.")
    except Exception as e:
        logger.error(f"PDF compilation failed: {e}")
        return

    # --- Step 3: Clean up intermediate file ---
    logger.info(f"Step 3/3: Cleaning up intermediate file '{master_md_file}'...")
    try:
        os.remove(master_md_file)
        logger.info("Cleanup successful.")
    except Exception as e:
        logger.warning(f"Could not remove intermediate file '{master_md_file}': {e}")

    pipeline_end_time = datetime.now()
    logger.info(f"--- Pipeline Finished in {pipeline_end_time - pipeline_start_time} ---")

if __name__ == "__main__":
    main()