import json
import logging
import os
import matplotlib.pyplot as plt
import pandas as pd
import subprocess # For calling the Mermaid CLI
import hashlib # For creating unique filenames
from pathlib import Path # For file paths

# --- Configuration ---
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

CONTEXT_LAKE_FILE = "context_lake.json"
OUTPUT_DIR = "report_assets"

# ==============================================================================
#  VISUALIZATION HELPER FUNCTIONS
# ==============================================================================

def _build_mermaid_string(node: dict, node_id: str = "n0") -> (str, int):
    """
    Recursively builds a Mermaid graph string from a JSON org chart.
    Returns the string and the next available node index.
    """
    # Use quotes to handle all special characters
    lines = [f'{node_id}["{node["name"]}"]']
    next_id = 1
    
    if "reports" in node and node["reports"]:
        for i, child in enumerate(node["reports"]):
            child_id = f"{node_id}_{i}"
            lines.append(f"{node_id} --> {child_id}")
            # Ensure child is a dict before recursing
            if isinstance(child, dict):
                child_lines, new_id_count = _build_mermaid_string(child, child_id)
                lines.extend(child_lines)
                next_id += new_id_count
            else:
                # Handle malformed data
                lines.append(f'{child_id}["(Invalid Data: {child})"]')
                next_id += 1
            
    return lines, next_id

def create_org_chart_diagram(
    org_chart_data: dict, 
    output_png_path: str, 
    output_mmd_dir: str, 
    mmdc_path: str
):
    """
    Generates a Mermaid .mmd file and .png from a JSON org chart.
    Saves the .png to a stable path and the .mmd to a traceable path.
    """
    logger.info(f"Attempting to generate Org Chart diagram...")
    
    # --- 1. Generate Mermaid Code from JSON ---
    try:
        mermaid_lines, _ = _build_mermaid_string(org_chart_data)
        mermaid_code = "graph TD\n" + "\n".join(f"    {line}" for line in mermaid_lines)
    except Exception as e:
        logger.error(f"Failed to build Mermaid string from JSON: {e}", exc_info=True)
        return

    # --- 2. Save .mmd trace file ---
    code_hash = hashlib.md5(mermaid_code.encode()).hexdigest()[:8]
    mmd_filename = f"{Path(output_png_path).stem}_{code_hash}.mmd"
    mmd_path = Path(output_mmd_dir) / mmd_filename
    
    try:
        with open(mmd_path, 'w', encoding='utf-8') as f:
            f.write(mermaid_code)
        logger.info(f"Saved Mermaid trace file to {mmd_path}")
    except Exception as e:
        logger.error(f"Could not save trace file {mmd_path}: {e}")
        return # Cannot continue if trace file fails
        
    # --- 3. Convert .mmd to .png using mmdc CLI ---
    try:
        subprocess.run(
            [mmdc_path, '-i', str(mmd_path), '-o', output_png_path],
            check=True,
            capture_output=True
        )
        logger.info(f"Successfully converted Mermaid diagram to {output_png_path}")
    except subprocess.CalledProcessError as e:
        logger.error(f"Failed to convert Mermaid diagram {mmd_path}: {e.stderr.decode()}")
    except FileNotFoundError:
        logger.error(f"FATAL: 'mmdc' (Mermaid CLI) not found at {mmdc_path}.")
        logger.error("Please install it with: npm install -g @mermaid-js/mermaid-cli")

def create_cap_table_pie_chart(cap_table_data: list, output_path: str):
    """
    Generates a pie chart from the cap_table_raw artifact.
    """
    logger.info(f"Attempting to generate Cap Table Pie Chart...")
    
    try:
        if not cap_table_data:
            logger.warning("No data for Cap Table Pie Chart. Skipping.")
            return

        # 1. Process Data
        df = pd.DataFrame(cap_table_data)

        # Check for required columns (use the new JSON key)
        if 'stockholder' not in df.columns or 'ownership_percentage' not in df.columns:
            logger.warning("Cap table data is missing 'stockholder' or 'ownership_percentage' columns. Skipping chart.")
            return

        # Clean percentage data (e.g., "10.5%" -> 10.5)
        df['Percentage'] = df['ownership_percentage'].astype(str).str.replace('%', '').str.strip()
        df = df[pd.to_numeric(df['Percentage'], errors='coerce').notnull()]
        df['Percentage'] = df['Percentage'].astype(float)

        df = df[df['Percentage'] > 0]

        if df.empty:
            logger.warning("No valid, non-zero percentage data found in cap_table_data. Skipping chart.")
            return
            
        labels = df['stockholder']
        sizes = df['Percentage']

        # 2. Create Plot
        fig, ax = plt.subplots(figsize=(12, 8), constrained_layout=True)
        wedges, texts, autotexts = ax.pie(
            sizes, 
            autopct='%1.1f%%', 
            startangle=90,
            textprops=dict(color="w")
        )
        
        ax.axis('equal')
        
        ax.legend(
            wedges,
            labels,
            title="Stockholders",
            loc="center left",
            bbox_to_anchor=(1, 0, 0.5, 1)
        )
        
        plt.setp(autotexts, size=8, weight="bold")
        plt.title("Capitalization Table Distribution", fontsize=16, pad=20)

        # 3. Save Figure
        plt.savefig(output_path, bbox_inches='tight')
        plt.close(fig)
        logger.info(f"Successfully saved {output_path}")

    except Exception as e:
        logger.error(f"Failed to generate cap table pie chart: {e}", exc_info=True)


def create_tam_bar_chart(tam_data: str, market_size_data: str, output_path: str):
    """
    Generates a simple bar chart for TAM and Market Size.
    """
    logger.info(f"Attempting to generate Market Analysis Bar Chart...")
    
    try:
        # 1. Process Data
        labels = []
        values = []

        if tam_data:
            tam_value_str = tam_data.split(' ')[0].replace('M', '')
            if pd.to_numeric(tam_value_str, errors='coerce'):
                labels.append(f"TAM (Procedures)")
                values.append(float(tam_value_str))
        
        if market_size_data:
             market_value_str = market_size_data.split(' ')[0].replace('$', '').replace('M', '')
             if pd.to_numeric(market_value_str, errors='coerce'):
                labels.append(f"Market Size (USD M)")
                values.append(float(market_value_str))

        if not values:
            logger.warning("No valid numeric data found for Market Analysis chart. Skipping.")
            return

        # 2. Create Plot
        fig, ax = plt.subplots(figsize=(8, 6))
        bars = ax.bar(labels, values, color=['#1f77b4', '#ff7f0e'])
        ax.set_ylabel('Value (in Millions)')
        ax.set_title('Market Analysis Overview', fontsize=16)
        
        ax.bar_label(bars, fmt='{:,.0f}M')

        # 3. Save Figure
        plt.savefig(output_path, bbox_inches='tight')
        plt.close(fig)
        logger.info(f"Successfully saved {output_path}")

    except Exception as e:
        logger.error(f"Failed to generate market analysis bar chart: {e}", exc_info=True)


# ==============================================================================
#  MAIN ORCHESTRATOR
# ==============================================================================

def main():
    """
    Main function to load context and trigger all visual generators.
    """
    logger.info("--- Starting Visual Generation Script ---")
    
    # --- Hard-coded path to mmdc (from compile_report.py) ---
    MMDC_PATH = r"C:\Users\pc\AppData\Roaming\npm\mmdc.cmd"
    # --------------------------------------------------------

    # 1. Ensure output directory exists
    os.makedirs(OUTPUT_DIR, exist_ok=True)

    # 2. Load the context lake
    try:
        with open(CONTEXT_LAKE_FILE, 'r', encoding='utf-8') as f:
            context_data = json.load(f)
        logger.info(f"Successfully loaded '{CONTEXT_LAKE_FILE}'.")
    except Exception as e:
        logger.error(f"FATAL: Could not load '{CONTEXT_LAKE_FILE}': {e}")
        return

    # 3. Trigger specific chart generators
    
    # --- Trigger: Cap Table Pie Chart (MODIFIED) ---
    try:
        # Pulls data from: finance_and_deal_terms
        cap_table_artifact = context_data.get("finance_and_deal_terms", {}).get("artifacts", {}).get("cap_table_json")
        
        # Check for the artifact and that 'data' is not None
        if cap_table_artifact and cap_table_artifact.get("data"):
            create_cap_table_pie_chart(
                cap_table_data=cap_table_artifact["data"], # Pass the data list
                output_path=os.path.join(OUTPUT_DIR, "cap_table_pie.png")
            )
        else:
            logger.info("Skipping Cap Table Pie Chart: 'cap_table_json' not found or has no data.")
    except Exception as e:
        logger.error(f"Error during Cap Table Pie Chart generation: {e}", exc_info=True)


    # --- Trigger: Market Analysis Bar Chart (Unchanged) ---
    try:
        sales_artifacts = context_data.get("sales_and_marketing", {}).get("artifacts", {})

        tam_artifact_obj = sales_artifacts.get("tam_procedures_raw") 
        market_size_artifact_obj = sales_artifacts.get("market_size_cagr_raw")

        tam_data = tam_artifact_obj.get("data") if tam_artifact_obj else None
        market_size_data = market_size_artifact_obj.get("data") if market_size_artifact_obj else None

        if tam_data or market_size_data:
            create_tam_bar_chart(
                tam_data=tam_data,
                market_size_data=market_size_data,
                output_path=os.path.join(OUTPUT_DIR, "market_analysis_bar.png")
            )
        else:
            logger.info("Skipping Market Analysis Bar Chart: No TAM or Market Size data found.")
    except Exception as e:
        logger.error(f"Error during Market Analysis Bar Chart generation: {e}", exc_info=True)

    
    # --- NEW Trigger: Org Chart Diagram ---
    try:
        # Pulls data from: management
        org_chart_artifact = context_data.get("management", {}).get("artifacts", {}).get("org_chart_json")

        if org_chart_artifact and org_chart_artifact.get("data"):
            create_org_chart_diagram(
                org_chart_data=org_chart_artifact["data"],
                output_png_path=os.path.join(OUTPUT_DIR, "org_chart_diagram.png"), # Stable PNG name
                output_mmd_dir=OUTPUT_DIR, # For the trace file
                mmdc_path=MMDC_PATH
            )
        else:
            logger.info("Skipping Org Chart Diagram: 'org_chart_json' not found or has no data.")
    except Exception as e:
        logger.error(f"Error during Org Chart Diagram generation: {e}", exc_info=True)

    
    logger.info("--- Visual Generation Script Finished ---")


if __name__ == "__main__":
    main()