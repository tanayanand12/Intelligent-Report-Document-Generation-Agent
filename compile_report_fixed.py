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
#  MERMAID DIAGRAM PROCESSING (FIXED)
# ==============================================================================

def check_mermaid_cli():
    """
    Check if Mermaid CLI is available and provide installation instructions
    """
    MMDC_PATH = r"C:\Users\pc\AppData\Roaming\npm\mmdc.cmd" 
    try:
        subprocess.run([MMDC_PATH, '--version'], check=True, capture_output=True)
        logger.info(f"✅ Mermaid CLI found: {MMDC_PATH}")
        return MMDC_PATH
    except (subprocess.CalledProcessError, FileNotFoundError):
        logger.error(f"FATAL: 'mmdc' (Mermaid CLI) not found at {MMDC_PATH}.")
        logger.error("Please install it with: npm install -g @mermaid-js/mermaid-cli")
        return 

def process_mermaid_diagrams(markdown_dir: str, assets_dir: str):
    """
    FIXED: Process Mermaid diagrams with better error handling
    """
    mermaid_cli = check_mermaid_cli()
    if not mermaid_cli:
        logger.info("Skipping Mermaid processing - CLI not available")
        return

    os.makedirs(assets_dir, exist_ok=True)
    mermaid_regex = re.compile(r"```mermaid\n(.*?)\n```", re.DOTALL)
    
    for md_file_path in glob.glob(os.path.join(markdown_dir, "*.md")):
        try:
            with open(md_file_path, 'r', encoding='utf-8') as f:
                content = f.read()

            new_content = content
            matches = list(mermaid_regex.finditer(content))
            if not matches:
                continue

            logger.info(f"Found {len(matches)} Mermaid diagram(s) in {md_file_path}")

            for i, match in enumerate(matches):
                mermaid_code = match.group(1).strip()
                original_block = match.group(0)
                
                # Create filenames
                file_stem = Path(md_file_path).stem
                code_hash = hashlib.md5(mermaid_code.encode()).hexdigest()[:8]
                base_filename = f"mermaid_{file_stem}_{i}_{code_hash}"
                
                mmd_filename = f"{base_filename}.mmd"
                img_filename = f"{base_filename}.png"
                
                mmd_path = os.path.join(assets_dir, mmd_filename)
                img_path = os.path.join(assets_dir, img_filename)
                
                # Save Mermaid source
                try:
                    with open(mmd_path, 'w', encoding='utf-8') as f:
                        f.write(mermaid_code)
                    logger.info(f"Saved Mermaid source: {mmd_path}")
                except Exception as e:
                    logger.error(f"Failed to save Mermaid source {mmd_path}: {e}")
                    continue
                
                # Convert to PNG
                try:
                    MMDC_PATH = r"C:\Users\pc\AppData\Roaming\npm\mmdc.cmd"
                    subprocess.run(
                        [MMDC_PATH, '-i', mmd_path, '-o', img_path],
                        check=True,
                        capture_output=True
                    )
                    
                    # Replace with image tag
                    image_tag = f"![Mermaid Diagram]({assets_dir}/{img_filename})"
                    new_content = new_content.replace(original_block, image_tag, 1)
                    logger.info(f"✅ Converted Mermaid diagram: {img_filename}")

                except subprocess.CalledProcessError as e:
                    logger.error(f"Failed to convert Mermaid diagram: {e}")
                    # Replace with informational message
                    error_message = f"\n> **[Mermaid diagram could not be rendered]**\n> Source: `{mmd_filename}`\n"
                    new_content = new_content.replace(original_block, error_message, 1)
            
            # Write back modified content
            if new_content != content:
                with open(md_file_path, 'w', encoding='utf-8') as f:
                    f.write(new_content)
                logger.info(f"Updated {md_file_path} with processed diagrams")

        except Exception as e:
            logger.error(f"Error processing Mermaid in {md_file_path}: {e}")

# ==============================================================================
#  ENHANCED MARKDOWN COMBINATION
# ==============================================================================

def combine_markdown_files(markdown_dir: str, output_md_path: str, report_title: str) -> Optional[str]:
    """
    FIXED: Combine markdown files with proper asset path handling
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

    # Create table of contents and combined content
    toc_entries = []
    combined_content = ""

    for md_file in md_files:
        try:
            with open(md_file, 'r', encoding='utf-8') as f:
                file_content = f.read()
                
                # Extract header for TOC
                header_match = re.search(r'##\s+(.*)', file_content)
                if header_match:
                    header_title = header_match.group(1).strip()
                    if header_title:
                        header_slug = header_title.lower().replace(' ', '-').replace(',', '').replace('&', 'and')
                        toc_entries.append(f"* [{header_title}](#{header_slug})")
                
                combined_content += file_content + "\n\n---\n\n"
                
        except Exception as e:
            logger.error(f"Could not read file {md_file}: {e}. Skipping.")
            continue

    # Assemble final markdown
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
        logger.info(f"✅ Combined markdown saved to '{output_md_path}'")
        return output_md_path
    except Exception as e:
        logger.error(f"Failed to save master markdown file: {e}")
        return None

# ==============================================================================
#  ENHANCED PDF CONVERSION
# ==============================================================================

def convert_md_to_pdf_with_assets(
    input_path: str,
    output_path: str,
    assets_dir: str,
    extra_args: Optional[List[str]] = None,
) -> None:
    """
    FIXED: Convert markdown to PDF with proper asset handling
    """
    logger.info(f"Converting '{input_path}' to PDF with assets...")
    
    input_path_obj = Path(input_path).resolve()
    output_path_obj = Path(output_path).resolve()
    assets_path_obj = Path(assets_dir).resolve()
    src_dir = str(input_path_obj.parent)
    
    if not input_path_obj.exists():
        raise FileNotFoundError(f"Input file not found: {input_path}")

    # Check for Docker
    docker_exe = shutil.which("docker")
    if not docker_exe:
        raise RuntimeError("Docker not found. Please install Docker Desktop.")

    in_name = input_path_obj.name
    out_name = output_path_obj.name

    # Enhanced Pandoc arguments for better PDF generation
    args = [
        in_name,
        "-o", out_name,
        "--pdf-engine=xelatex",
        "--highlight-style=tango",
        "-V", "geometry:margin=1in",
        "-V", "fontsize=11pt",
        "--dpi=300",
        f"--resource-path=.:./report_assets:./{assets_dir}",
    ]
    
    if extra_args:
        args += extra_args

    # Build Docker command
    cmd = [docker_exe, "run", "--rm"]
    
    # Mount fonts for better PDF rendering
    if os.name == "nt":  # Windows
        fonts_dir = r"C:\Windows\Fonts"
        if Path(fonts_dir).exists():
            cmd += ["-v", f"{fonts_dir}:/usr/share/fonts/truetype/win:ro"]
    
    # Mount source directory
    cmd += ["-v", f"{src_dir}:/data"]
    cmd += ["-w", "/data"]
    cmd += [PANDOC_IMAGE]
    cmd += args

    logger.info(f"Running Pandoc with Docker...")
    logger.debug(f"Command: {' '.join(cmd)}")
    
    try:
        subprocess.run(cmd, check=True, capture_output=True, text=True)
        logger.info(f"✅ PDF successfully created: {output_path}")
    except subprocess.CalledProcessError as e:
        logger.error(f"Pandoc failed: {e.stderr}")
        raise

# ==============================================================================
#  MAIN ORCHESTRATOR
# ==============================================================================

def main():
    """
    COMPREHENSIVE: Complete pipeline with Mermaid and asset handling
    """
    logger.info("🚀 Starting COMPREHENSIVE Report Compilation Pipeline")
    pipeline_start_time = datetime.now()
    
    os.makedirs(FINAL_OUTPUT_DIR, exist_ok=True)
    
    timestamp = datetime.now().strftime('%Y%m%d_%H%M')
    report_title = f"Due Diligence Report: {COMPANY_NAME}"
    base_name = f"Due_Diligence_Report_{COMPANY_NAME.replace(' ', '_')}_{timestamp}"
    
    md_file_path = os.path.join(FINAL_OUTPUT_DIR, f"{base_name}.md")
    pdf_file_path = os.path.join(FINAL_OUTPUT_DIR, f"{base_name}.pdf")
    target_assets_dir = os.path.join(FINAL_OUTPUT_DIR, "report_assets")

    # --- Step 1: Process Mermaid diagrams ---
    logger.info("📊 Step 1/4: Processing Mermaid diagrams...")
    try:
        process_mermaid_diagrams(MARKDOWN_DIR, ASSETS_DIR)
    except Exception as e:
        logger.warning(f"Mermaid processing failed: {e}. Continuing without diagrams.")

    # --- Step 2: Copy assets to final directory ---
    logger.info("📁 Step 2/4: Copying assets...")
    try:
        if os.path.exists(ASSETS_DIR):
            if os.path.exists(target_assets_dir):
                shutil.rmtree(target_assets_dir)
            shutil.copytree(ASSETS_DIR, target_assets_dir)
            
            # Count assets
            asset_count = len([f for f in os.listdir(target_assets_dir) 
                             if f.endswith(('.png', '.jpg', '.jpeg', '.svg', '.gif'))])
            logger.info(f"✅ Copied {asset_count} visual assets to final directory")
        else:
            logger.warning("No assets directory found - report will be text-only")
    except Exception as e:
        logger.error(f"Asset copying failed: {e}")

    # --- Step 3: Combine markdown files ---
    logger.info("📝 Step 3/4: Combining markdown sections...")
    master_md_file = combine_markdown_files(
        markdown_dir=MARKDOWN_DIR,
        output_md_path=md_file_path,
        report_title=report_title
    )
    
    if not master_md_file:
        logger.error("❌ Markdown combination failed. Aborting PDF compilation.")
        return

    # --- Step 4: Generate PDF ---
    logger.info("📄 Step 4/4: Generating PDF...")
    try:
        convert_md_to_pdf_with_assets(
            input_path=master_md_file,
            output_path=pdf_file_path,
            assets_dir="report_assets"
        )
        logger.info(f"🎉 SUCCESS! Final report generated: '{pdf_file_path}'")
        
        # Verify file size
        if os.path.exists(pdf_file_path):
            file_size = os.path.getsize(pdf_file_path)
            logger.info(f"📊 PDF size: {file_size:,} bytes")
        
    except Exception as e:
        logger.error(f"❌ PDF generation failed: {e}")
        logger.info("💡 The markdown file was created successfully - you can convert it manually")

    # --- Final summary ---
    pipeline_end_time = datetime.now()
    duration = pipeline_end_time - pipeline_start_time
    logger.info(f"⏱️  Total pipeline time: {duration}")
    logger.info("🏁 COMPREHENSIVE compilation pipeline complete!")

if __name__ == "__main__":
    main()