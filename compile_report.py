import os
import re
import shutil
import subprocess
import logging
import glob
import hashlib
from pathlib import Path
from typing import List, Optional
from datetime import datetime

# --- MASTER CONFIGURATION ---
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

COMPANY_NAME = "Solaris Endovascular"
MARKDOWN_DIR = "report_sections"
ASSETS_DIR = "report_assets"
FINAL_OUTPUT_DIR = "final_reports"
PANDOC_IMAGE = "pandoc/latex:3.7.0.2" 

# ==============================================================================
#  STEP 1: MARKDOWN COMBINATION
# ==============================================================================

def create_slug(header_text: str) -> str:
    header_text = header_text.strip().lstrip('#').strip()
    slug = header_text.lower()
    slug = re.sub(r'[^a-z0-9 ]', '', slug)
    slug = slug.replace(' ', '-')
    return slug

def combine_markdown_files(markdown_dir: str, output_md_path: str, report_title: str) -> Optional[str]:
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
                header_match = re.search(r'##\s+(.*)', file_content)
                if header_match:
                    header_title = header_match.group(1).strip()
                    if not header_title:
                        logger.warning(f"Found empty header in {md_file}. Appending content without TOC entry.")
                        combined_content += file_content + "\n\n---\n\n"
                        continue
                    header_slug = create_slug(header_title)
                    toc_entries.append(f"* [{header_title}](#{header_slug})")
                    combined_content += file_content + "\n\n---\n\n"
                else:
                    if file_content.strip():
                        logger.warning(f"No '## Header' found in {md_file}. Appending content without TOC entry.")
                        combined_content += file_content + "\n\n---\n\n"
                    else:
                        logger.info(f"Skipping empty file: {md_file}")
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
#  STEP 2: PANDOC CONVERSION
# ==============================================================================

def convert_md_to_pdf_docker(
    input_path: str,
    output_path: str,
    extra_args: Optional[List[str]] = None,
    mount_windows_fonts: bool = True,
    prefer_docker: bool = True,
) -> None:
    logger.info(f"Attempting to convert '{input_path}' to '{output_path}'...")
    
    input_path_obj = Path(input_path).resolve()
    output_path_obj = Path(output_path).resolve()
    src_dir = str(input_path_obj.parent)
    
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

    raise RuntimeError("Docker not available and fallback disabled.")

# ==============================================================================
#  STEP 3: MAIN ORCHESTRATOR
# ==============================================================================

def main():
    """
    Orchestrates the full report compilation pipeline.
    """
    logger.info("--- Starting Full Report Compilation Pipeline ---")
    pipeline_start_time = datetime.now()
    
    os.makedirs(FINAL_OUTPUT_DIR, exist_ok=True)
    
    timestamp = datetime.now().strftime('%Y%m%d')
    report_title = f"Due Diligence Report: {COMPANY_NAME}"
    base_name = f"Due_Diligence_Report_{COMPANY_NAME.replace(' ', '_')}_{timestamp}"
    
    md_file_path = os.path.join(FINAL_OUTPUT_DIR, f"{base_name}.md")
    pdf_file_path = os.path.join(FINAL_OUTPUT_DIR, f"{base_name}.pdf")
    TARGET_ASSETS_DIR = os.path.join(FINAL_OUTPUT_DIR, ASSETS_DIR)

    # --- Step 1: Copy assets into the final report directory ---
    # NOTE: The Mermaid pre-processing step is GONE from this file.
    logger.info(f"Step 1/3: Copying asset directory...")
    try:
        if os.path.exists(ASSETS_DIR):
            if os.path.exists(TARGET_ASSETS_DIR):
                shutil.rmtree(TARGET_ASSETS_DIR)
            shutil.copytree(ASSETS_DIR, TARGET_ASSETS_DIR)
            logger.info(f"Copied '{ASSETS_DIR}' to '{TARGET_ASSETS_DIR}'")
    except Exception as e:
        logger.error(f"Failed to copy asset directory: {e}. PDF image links may be broken.")
    
    # --- Step 2: Combine Markdown Files ---
    logger.info(f"Step 2/3: Combining markdown sections...")
    master_md_file = combine_markdown_files(
        markdown_dir=MARKDOWN_DIR,
        output_md_path=md_file_path,
        report_title=report_title
    )
    
    if not master_md_file:
        logger.error("Markdown combination failed. Aborting PDF compilation.")
        return

    # --- Step 3: Convert MD to PDF ---
    logger.info(f"Step 3/3: Converting '{master_md_file}' to PDF...")
    try:
        convert_md_to_pdf_docker(
            input_path=master_md_file,
            output_path=pdf_file_path,
        )
        logger.info(f"✅ Success! Final PDF compiled to '{pdf_file_path}'.")
    except Exception as e:
        logger.error(f"PDF compilation failed: {e}")
    
    # --- FINAL: Clean up intermediate files ---
    logger.info(f"Cleaning up intermediate files...")
    try:
        if os.path.exists(master_md_file):
            os.remove(master_md_file)
            logger.info(f"Removed intermediate file: {master_md_file}")
        if os.path.exists(TARGET_ASSETS_DIR):
            shutil.rmtree(TARGET_ASSETS_DIR)
            logger.info(f"Removed intermediate asset directory: {TARGET_ASSETS_DIR}")
        logger.info("Cleanup successful.")
    except Exception as e:
        logger.warning(f"Could not remove intermediate files: {e}")

    pipeline_end_time = datetime.now()
    logger.info(f"--- Pipeline Finished in {pipeline_end_time - pipeline_start_time} ---")

if __name__ == "__main__":
    main()