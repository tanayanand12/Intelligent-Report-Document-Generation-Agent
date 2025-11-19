import json
import logging
import os
import matplotlib.pyplot as plt
import pandas as pd
import numpy as np
from typing import Dict, List, Any, Optional

# --- Configuration ---
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

CONTEXT_LAKE_FILE = "context_lake.json"
OUTPUT_DIR = "report_assets"

# ==============================================================================
#  SMART DATA PARSING UTILITIES
# ==============================================================================

def smart_number_extract(text: str) -> Optional[float]:
    """
    Intelligently extract numbers from various text formats
    """
    if not text or not isinstance(text, str):
        return None
    
    # Remove common formatting
    cleaned = text.replace('$', '').replace(',', '').replace('%', '')
    
    # Handle millions/billions notation
    multiplier = 1
    if 'M' in cleaned or 'm' in cleaned:
        multiplier = 1_000_000
        cleaned = cleaned.replace('M', '').replace('m', '')
    elif 'B' in cleaned or 'b' in cleaned:
        multiplier = 1_000_000_000
        cleaned = cleaned.replace('B', '').replace('b', '')
    elif 'K' in cleaned or 'k' in cleaned:
        multiplier = 1_000
        cleaned = cleaned.replace('K', '').replace('k', '')
    
    # Extract the first number found
    import re
    numbers = re.findall(r'[\d.]+', cleaned)
    if numbers:
        try:
            return float(numbers[0]) * multiplier
        except ValueError:
            pass
    
    return None

def detect_available_data(context_lake: Dict) -> Dict[str, Any]:
    """
    SMART: Automatically detect what data is available for visualization
    """
    available_data = {}
    
    # Scan all sections for visual-worthy data
    for section_name, section_data in context_lake.items():
        artifacts = section_data.get('artifacts', {})
        
        for key, value in artifacts.items():
            data_content = value.get('data') if isinstance(value, dict) else value
            
            # Detect different types of data
            if isinstance(data_content, list) and len(data_content) > 0:
                # Tabular data - great for charts
                if all(isinstance(item, dict) for item in data_content):
                    available_data[f"{section_name}_{key}_table"] = {
                        'type': 'table',
                        'data': data_content,
                        'source_section': section_name,
                        'source_key': key
                    }
            elif isinstance(data_content, str):
                # Check if it contains numbers
                number_val = smart_number_extract(data_content)
                if number_val:
                    available_data[f"{section_name}_{key}_metric"] = {
                        'type': 'metric',
                        'value': number_val,
                        'raw_text': data_content,
                        'source_section': section_name,
                        'source_key': key
                    }
    
    return available_data

# ==============================================================================
#  INTELLIGENT CHART GENERATORS
# ==============================================================================

def create_pie_chart_from_table(data: List[Dict], output_path: str, title: str):
    """
    Smart pie chart generator for any table data
    """
    try:
        df = pd.DataFrame(data)
        logger.info(f"Attempting to create pie chart: {title}")
        
        # Smart column detection
        label_col = None
        value_col = None
        
        # Look for common label columns
        for col in df.columns:
            col_lower = col.lower()
            if any(term in col_lower for term in ['name', 'stockholder', 'category', 'type', 'label']):
                label_col = col
                break
        
        # Look for common value columns
        for col in df.columns:
            col_lower = col.lower()
            if any(term in col_lower for term in ['percentage', 'percent', 'share', 'amount', 'value']):
                value_col = col
                break
            
            # Try to convert column to numeric
            try:
                df[col] = pd.to_numeric(df[col].astype(str).str.replace('%', '').str.replace(',', ''), errors='coerce')
                if df[col].notna().any() and df[col].sum() > 0:
                    value_col = col
                    break
            except:
                continue
        
        if not label_col or not value_col:
            logger.warning(f"Could not detect appropriate columns for pie chart: {title}")
            return False
        
        # Clean the data
        df_clean = df[[label_col, value_col]].dropna()
        df_clean = df_clean[df_clean[value_col] > 0]
        
        if df_clean.empty:
            logger.warning(f"No valid data for pie chart: {title}")
            return False
        
        # Create the chart
        fig, ax = plt.subplots(figsize=(12, 8), constrained_layout=True)
        colors = ['#2E86C1', '#E74C3C', '#F39C12', '#27AE60', '#8E44AD', '#17A2B8', '#FFC107']
        
        wedges, texts, autotexts = ax.pie(
            df_clean[value_col], 
            labels=df_clean[label_col],
            autopct='%1.1f%%', 
            startangle=90,
            colors=colors[:len(df_clean)]
        )
        
        ax.set_title(title, fontsize=16, pad=20)
        plt.setp(autotexts, size=8, weight="bold", color="white")
        
        plt.savefig(output_path, bbox_inches='tight', dpi=300)
        plt.close(fig)
        
        logger.info(f"✅ Successfully created pie chart: {output_path}")
        return True
        
    except Exception as e:
        logger.error(f"Failed to create pie chart '{title}': {e}")
        return False

def create_bar_chart_from_metrics(metrics_data: Dict, output_path: str, title: str):
    """
    Smart bar chart generator for metric data
    """
    try:
        logger.info(f"Attempting to create bar chart: {title}")
        
        # Extract labels and values
        labels = []
        values = []
        
        for key, data in metrics_data.items():
            if data['type'] == 'metric':
                # Create meaningful label
                source_key = data['source_key'].replace('_raw', '').replace('_', ' ').title()
                labels.append(source_key)
                values.append(data['value'])
        
        if not values:
            logger.warning(f"No metric data for bar chart: {title}")
            return False
        
        # Create the chart
        fig, ax = plt.subplots(figsize=(10, 6))
        colors = ['#2E86C1', '#E74C3C', '#F39C12', '#27AE60', '#8E44AD']
        
        bars = ax.bar(labels, values, color=colors[:len(values)])
        ax.set_title(title, fontsize=16)
        ax.set_ylabel('Value')
        
        # Add value labels on bars
        for bar in bars:
            height = bar.get_height()
            ax.annotate(f'{height:,.0f}',
                       xy=(bar.get_x() + bar.get_width() / 2, height),
                       xytext=(0, 3),
                       textcoords="offset points",
                       ha='center', va='bottom')
        
        plt.xticks(rotation=45, ha='right')
        plt.tight_layout()
        plt.savefig(output_path, bbox_inches='tight', dpi=300)
        plt.close(fig)
        
        logger.info(f"✅ Successfully created bar chart: {output_path}")
        return True
        
    except Exception as e:
        logger.error(f"Failed to create bar chart '{title}': {e}")
        return False

def create_timeline_chart(timeline_data: List[Dict], output_path: str, title: str):
    """
    Smart timeline chart for roadmap/milestone data
    """
    try:
        logger.info(f"Attempting to create timeline chart: {title}")
        
        df = pd.DataFrame(timeline_data)
        
        # Look for date/time columns
        date_col = None
        event_col = None
        
        for col in df.columns:
            col_lower = col.lower()
            if any(term in col_lower for term in ['date', 'time', 'milestone', 'phase']):
                if not date_col and any(term in col_lower for term in ['date', 'time']):
                    date_col = col
                if not event_col and any(term in col_lower for term in ['event', 'milestone', 'phase', 'name']):
                    event_col = col
        
        if not date_col or not event_col:
            logger.warning(f"Could not detect appropriate columns for timeline: {title}")
            return False
        
        # Create simple timeline visualization
        fig, ax = plt.subplots(figsize=(12, 6))
        
        y_positions = range(len(df))
        ax.barh(y_positions, [1]*len(df), color=['#2E86C1', '#E74C3C', '#F39C12', '#27AE60'][:len(df)])
        
        ax.set_yticks(y_positions)
        ax.set_yticklabels(df[event_col])
        ax.set_xlabel(date_col)
        ax.set_title(title, fontsize=16)
        
        plt.tight_layout()
        plt.savefig(output_path, bbox_inches='tight', dpi=300)
        plt.close(fig)
        
        logger.info(f"✅ Successfully created timeline chart: {output_path}")
        return True
        
    except Exception as e:
        logger.error(f"Failed to create timeline chart '{title}': {e}")
        return False

# ==============================================================================
#  SMART CHART ORCHESTRATOR
# ==============================================================================

def intelligent_chart_generation(context_lake: Dict) -> List[str]:
    """
    SMART: Automatically determine and generate appropriate charts
    """
    available_data = detect_available_data(context_lake)
    generated_charts = []
    
    logger.info(f"🔍 Detected {len(available_data)} potential visualization opportunities")
    
    # Generate charts based on detected data
    for data_key, data_info in available_data.items():
        chart_name = f"{data_key}.png"
        chart_path = os.path.join(OUTPUT_DIR, chart_name)
        
        if data_info['type'] == 'table':
            # Try pie chart first, then bar chart
            title = f"{data_info['source_section'].replace('_', ' ').title()} - {data_info['source_key'].replace('_', ' ').title()}"
            
            success = create_pie_chart_from_table(data_info['data'], chart_path, title)
            if success:
                generated_charts.append(chart_name)
                
        elif data_info['type'] == 'metric':
            # Group metrics by section for bar charts
            section = data_info['source_section']
            section_metrics = {k: v for k, v in available_data.items() if v['source_section'] == section and v['type'] == 'metric'}
            
            if len(section_metrics) > 1:  # Only create chart if multiple metrics
                title = f"{section.replace('_', ' ').title()} - Key Metrics"
                chart_name = f"{section}_metrics.png"
                chart_path = os.path.join(OUTPUT_DIR, chart_name)
                
                success = create_bar_chart_from_metrics(section_metrics, chart_path, title)
                if success and chart_name not in generated_charts:
                    generated_charts.append(chart_name)
    
    return generated_charts

# ==============================================================================
#  MAIN EXECUTION
# ==============================================================================

def main():
    """
    SMART: Main execution with intelligent chart detection
    """
    logger.info("--- Starting INTELLIGENT Visual Generation ---")

    # Ensure output directory exists
    os.makedirs(OUTPUT_DIR, exist_ok=True)

    # Load context lake
    try:
        with open(CONTEXT_LAKE_FILE, 'r', encoding='utf-8') as f:
            context_lake = json.load(f)
        logger.info(f"✅ Successfully loaded '{CONTEXT_LAKE_FILE}'")
    except Exception as e:
        logger.error(f"❌ Could not load '{CONTEXT_LAKE_FILE}': {e}")
        return

    # Generate charts intelligently
    generated_charts = intelligent_chart_generation(context_lake)
    
    # Summary
    if generated_charts:
        logger.info(f"🎨 Successfully generated {len(generated_charts)} charts:")
        for chart in generated_charts:
            logger.info(f"   ✅ {chart}")
    else:
        logger.warning("⚠️  No charts were generated. This might be due to insufficient data or data format issues.")
        logger.info("💡 The system will still proceed - charts are optional for report generation.")

    logger.info("--- INTELLIGENT Visual Generation Complete ---")

if __name__ == "__main__":
    main()