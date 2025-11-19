import subprocess
import sys
import logging
import os
import time

# --- Configuration ---
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# Define the sequence of scripts to execute
SCRIPT_SEQUENCE = [
    "build_report_context.py",
    "generate_visuals.py",      
    "generate_full_report.py",
    "compile_report.py", 
]

# --- Helper Function ---
def run_script(script_name: str) -> bool:
    """
    Executes a given Python script using the same Python interpreter
    and waits for it to complete. Checks for errors.

    Args:
        script_name: The filename of the Python script to run.

    Returns:
        True if the script executed successfully (exit code 0), False otherwise.
    """
    logger.info(f"--- Running script: {script_name} ---")
    start_time = time.monotonic()
    
    # Ensure the script exists before trying to run it
    if not os.path.exists(script_name):
        logger.error(f"Script not found: {script_name}")
        return False

    try:
        # Use sys.executable to ensure the same Python environment is used
        process = subprocess.run(
            [sys.executable, script_name],
            check=True,  # Raises CalledProcessError if exit code is non-zero
            capture_output=True, # Capture stdout and stderr
            text=True, # Decode output as text
            encoding='utf-8' # Specify encoding
        )
        
        # Print the output from the script
        if process.stdout:
            logger.info(f"Output from {script_name}:\n{process.stdout.strip()}")
        if process.stderr:
            # Treat stderr as warnings unless check=True failed
            logger.warning(f"Stderr from {script_name}:\n{process.stderr.strip()}")
            
        elapsed = time.monotonic() - start_time
        logger.info(f"--- Successfully finished {script_name} in {elapsed:.2f} seconds ---")
        return True

    except FileNotFoundError:
        # This error occurs if sys.executable (python itself) isn't found
        logger.error(f"Error: Python executable not found at '{sys.executable}'.")
        return False
    except subprocess.CalledProcessError as e:
        # This error occurs if the script returns a non-zero exit code
        logger.error(f"!!! Script {script_name} failed with exit code {e.returncode} !!!")
        if e.stdout:
            logger.error(f"STDOUT:\n{e.stdout.strip()}")
        if e.stderr:
            logger.error(f"STDERR:\n{e.stderr.strip()}")
        elapsed = time.monotonic() - start_time
        logger.error(f"--- {script_name} aborted after {elapsed:.2f} seconds ---")
        return False
    except Exception as e:
        # Catch any other unexpected errors during execution
        logger.error(f"An unexpected error occurred while running {script_name}: {e}")
        elapsed = time.monotonic() - start_time
        logger.error(f"--- {script_name} aborted after {elapsed:.2f} seconds ---")
        return False

# --- Main Orchestration Logic ---
def orchestrate_report_generation():
    """
    Runs the defined sequence of report generation scripts.
    """
    logger.info(">>> Starting Full Due Diligence Report Generation <<<")
    overall_start_time = time.monotonic()
    
    # Check for essential config files before starting
    required_configs = ['.env', 'questions.json', 'prompts.json']
    missing_configs = [f for f in required_configs if not os.path.exists(f)]
    if missing_configs:
        logger.error(f"FATAL: Missing required configuration file(s): {', '.join(missing_configs)}")
        logger.error("Report generation aborted.")
        return

    # Execute each script in the defined order
    for script in SCRIPT_SEQUENCE:
        success = run_script(script)
        if not success:
            logger.error(f"Orchestration stopped due to failure in {script}.")
            logger.error("Please review the logs above to diagnose the issue.")
            return # Stop the process if a script fails
        # Optional: Add a small delay between scripts if needed
        # time.sleep(1)

    overall_elapsed = time.monotonic() - overall_start_time
    logger.info(f">>> Full Due Diligence Report Generation Finished <<<")
    logger.info(f"Total time: {overall_elapsed:.2f} seconds.")
    # You might want to add the final PDF filename here if known
    # logger.info(f"Final report should be available as 'output.pdf' (or similar).")

if __name__ == "__main__":
    orchestrate_report_generation()