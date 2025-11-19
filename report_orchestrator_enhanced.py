# import subprocess
# import sys
# import logging
# import os
# import time
# import glob

# logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
# logger = logging.getLogger(__name__)

# # ADAPTIVE: No hardcoded chart expectations
# SCRIPT_SEQUENCE = [
#     "build_report_context_improved.py",  
#     "generate_visuals_smart.py",         # Smart visual generation
#     "generate_full_report.py",           
#     "compile_report_fixed.py",           
# ]

import subprocess
import sys
import logging
import os
import time
import glob

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# COMPLETE FIXED PIPELINE
SCRIPT_SEQUENCE = [
    "build_report_context_improved.py",  
    "generate_visuals_smart.py",         # Smart visual generation
    "generate_full_report_visuals.py",           
    "compile_report_fixed.py",     # Comprehensive compilation with Mermaid support
]

def verify_prerequisites():
    """
    Check if all required files and dependencies are available
    """
    logger.info("🔍 Checking prerequisites...")
    
    required_files = ['.env', 'questions.json', 'prompts.json']
    missing_files = [f for f in required_files if not os.path.exists(f)]
    
    if missing_files:
        logger.error(f"❌ Missing required files: {missing_files}")
        return False
    
    # Check for OpenAI API key
    from dotenv import load_dotenv
    load_dotenv()
    if not os.getenv("OPENAI_API_KEY"):
        logger.error("❌ OPENAI_API_KEY not found in .env file")
        return False
    
    logger.info("✅ All prerequisites satisfied")
    return True

def run_script_with_detailed_logging(script_name: str) -> bool:
    """
    Enhanced script execution with detailed progress tracking
    """
    logger.info(f"{'='*60}")
    logger.info(f"🚀 STARTING: {script_name}")
    logger.info(f"{'='*60}")
    start_time = time.monotonic()
    
    if not os.path.exists(script_name):
        logger.error(f"❌ Script not found: {script_name}")
        return False

    try:
        process = subprocess.run(
            [sys.executable, script_name],
            check=True,
            capture_output=True,
            text=True,
            encoding='utf-8'
        )
        
        # Log outputs with better formatting
        if process.stdout:
            logger.info(f"📋 Output from {script_name}:")
            for line in process.stdout.strip().split('\n'):
                logger.info(f"    {line}")
                
        if process.stderr:
            logger.warning(f"⚠️  Stderr from {script_name}:")
            for line in process.stderr.strip().split('\n'):
                logger.warning(f"    {line}")
            
        elapsed = time.monotonic() - start_time
        logger.info(f"✅ COMPLETED: {script_name} in {elapsed:.2f} seconds")
        
        # Special verification for different stages
        if script_name == "generate_visuals_smart.py":
            return verify_visual_generation()
        elif script_name == "generate_full_report_with_visuals.py":
            return verify_markdown_generation()
        elif script_name == "compile_report_comprehensive.py":
            return verify_final_output()
            
        return True

    except subprocess.CalledProcessError as e:
        logger.error(f"❌ FAILED: {script_name} (exit code {e.returncode})")
        if e.stdout:
            logger.error(f"STDOUT:\n{e.stdout}")
        if e.stderr:
            logger.error(f"STDERR:\n{e.stderr}")
        return False
    except Exception as e:
        logger.error(f"❌ UNEXPECTED ERROR in {script_name}: {e}")
        return False

def verify_visual_generation() -> bool:
    """
    Verify that visuals were generated successfully
    """
    assets_dir = "report_assets"
    if not os.path.exists(assets_dir):
        logger.warning("📊 No visuals generated (no assets directory)")
        return True  # Not critical
    
    image_files = glob.glob(os.path.join(assets_dir, "*.png"))
    image_files.extend(glob.glob(os.path.join(assets_dir, "*.jpg")))
    
    if image_files:
        logger.info(f"📊 Visual generation SUCCESS: {len(image_files)} charts created")
        for img in image_files:
            logger.info(f"    ✅ {os.path.basename(img)}")
        return True
    else:
        logger.info("📊 No charts generated (data may not support visualization)")
        return True  # Still continue

def verify_markdown_generation() -> bool:
    """
    Verify that markdown files were generated with visual references
    """
    sections_dir = "report_sections"
    if not os.path.exists(sections_dir):
        logger.error("❌ No markdown sections generated")
        return False
    
    md_files = glob.glob(os.path.join(sections_dir, "*.md"))
    if not md_files:
        logger.error("❌ No markdown files found")
        return False
    
    # Check for visual integration
    total_visual_refs = 0
    for md_file in md_files:
        with open(md_file, 'r', encoding='utf-8') as f:
            content = f.read()
            visual_count = content.count('![')
            total_visual_refs += visual_count
    
    logger.info(f"📝 Markdown generation SUCCESS: {len(md_files)} sections created")
    logger.info(f"🖼️  Total visual references included: {total_visual_refs}")
    return True

def verify_final_output() -> bool:
    """
    Verify that final PDF was generated successfully
    """
    final_dir = "final_reports"
    if not os.path.exists(final_dir):
        logger.error("❌ No final reports directory")
        return False
    
    pdf_files = glob.glob(os.path.join(final_dir, "*.pdf"))
    
    if pdf_files:
        for pdf in pdf_files:
            file_size = os.path.getsize(pdf)
            logger.info(f"🎉 SUCCESS: {os.path.basename(pdf)} ({file_size:,} bytes)")
        return True
    else:
        logger.error("❌ No PDF files generated")
        return False

def main():
    """
    Execute the complete fixed pipeline
    """
    logger.info("🚀🚀🚀 STARTING COMPLETE FIXED DUE DILIGENCE PIPELINE 🚀🚀🚀")
    logger.info("🎯 This pipeline will:")
    logger.info("   1. Build context with robust error handling")
    logger.info("   2. Generate visuals intelligently from available data") 
    logger.info("   3. Create report content that INCLUDES the generated visuals")
    logger.info("   4. Compile everything into a professional PDF")
    logger.info("")
    
    overall_start = time.monotonic()
    
    # Prerequisites check
    if not verify_prerequisites():
        logger.error("❌ Prerequisites not met. Please fix and try again.")
        return False
    
    # Execute complete pipeline
    for i, script in enumerate(SCRIPT_SEQUENCE, 1):
        logger.info(f"\n📋 PIPELINE STEP {i}/{len(SCRIPT_SEQUENCE)}: {script}")
        
        success = run_script_with_detailed_logging(script)
        if not success:
            logger.error(f"💥 Pipeline FAILED at step {i}: {script}")
            logger.error("🔧 Please check the logs above and fix the issue")
            return False
        
        logger.info(f"✅ Step {i} completed successfully")
    
    # Final summary
    overall_end = time.monotonic()
    total_time = overall_end - overall_start
    
    logger.info(f"\n{'='*80}")
    logger.info("🎉🎉🎉 COMPLETE PIPELINE SUCCESS! 🎉🎉🎉")
    logger.info(f"⏱️  Total execution time: {total_time:.2f} seconds")
    logger.info("")
    logger.info("📊 What was generated:")
    
    # Show final deliverables
    if os.path.exists("report_assets"):
        visual_count = len([f for f in os.listdir("report_assets") if f.endswith(('.png', '.jpg'))])
        logger.info(f"   🎨 {visual_count} visual charts")
    
    if os.path.exists("report_sections"):
        section_count = len([f for f in os.listdir("report_sections") if f.endswith('.md')])
        logger.info(f"   📝 {section_count} report sections")
    
    if os.path.exists("final_reports"):
        pdf_files = [f for f in os.listdir("final_reports") if f.endswith('.pdf')]
        logger.info(f"   📄 {len(pdf_files)} final PDF report(s)")
        for pdf in pdf_files:
            logger.info(f"      • {pdf}")
    
    logger.info("")
    logger.info("🎯 Your due diligence report with integrated visuals is ready!")
    logger.info(f"{'='*80}")
    
    return True

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)