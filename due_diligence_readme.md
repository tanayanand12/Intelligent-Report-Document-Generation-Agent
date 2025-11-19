# Due Diligence AI Service

A professional AI-powered due diligence analysis system that provides intelligent document search and business analysis capabilities through a REST API.

## Features

- **Semantic Document Search**: FAISS-powered vector search across business documents
- **Business Intelligence**: Query classification and context-aware analysis
- **Professional Citations**: Formatted citations with credibility indicators
- **Multi-stage Search**: Semantic search combined with business relevance scoring
- **Confidence Assessment**: Multi-factor confidence scoring for analysis reliability
- **REST API**: FastAPI-based web service with comprehensive endpoints

## Architecture

The system consists of several core components:

- **Query Processor**: Analyzes and classifies user queries for business context
- **Search Engine**: Multi-stage semantic search with business intelligence
- **Response Generator**: Professional analysis with structured citations
- **Due Diligence Service**: Main orchestration service
- **FastAPI Server**: Web API interface

## Prerequisites

- Python 3.8+
- OpenAI API key
- Pre-built FAISS index and document files

## Installation

1. **Clone the repository**
   ```bash
   git clone <repository-url>
   cd due-diligence-ai
   ```

2. **Install dependencies**
   ```bash
   pip install -r requirements.txt
   ```

3. **Set environment variables**
   ```bash
   # Windows
   set OPENAI_API_KEY=your_openai_api_key_here
   
   # Linux/Mac
   export OPENAI_API_KEY=your_openai_api_key_here
   ```

4. **Place database files**
   
   Ensure you have the following files in your project directory:
   - `indexes_local_agent_due-diligence_due-diligence.index`
   - `indexes_local_agent_due-diligence_due-diligence.documents`
   
   Or set custom paths:
   ```bash
   export INDEX_PATH=/path/to/your/index.file
   export DOCUMENTS_PATH=/path/to/your/documents.file
   ```

## Required Dependencies

```txt
fastapi
uvicorn
openai
numpy
faiss-cpu
python-dotenv
pydantic
```

## Usage

### Starting the Server

```bash
python main.py
```

The server will start on `http://localhost:8080`

### API Documentation

Visit `http://localhost:8080/docs` for interactive API documentation.

### Basic Usage Example

```python
import requests

# Ask a question
response = requests.post("http://localhost:8080/api/ask", json={
    "query": "What are the company's main revenue sources?",
    "top_k": 10
})

result = response.json()
print(result["response"]["answer"])
```

## API Endpoints

### POST /api/ask
Main query endpoint for due diligence analysis.

**Request:**
```json
{
    "query": "Your question here",
    "top_k": 10
}
```

**Response:**
```json
{
    "response": {
        "answer": "Analysis response",
        "citations": [...],
        "confidence": 0.85,
        "executive_summary": "Key findings summary",
        "detailed_findings": "Comprehensive analysis",
        "key_insights": [...],
        "confidence_assessment": {...},
        "information_gaps": [...],
        "recommendations": [...],
        "risk_flags": [...]
    },
    "status": "success"
}
```

### GET /api/health
Health check endpoint.

### GET /api/status
Detailed service status and configuration.

### POST /api/reload
Manually reload the service and database (development).

## Query Types

The system automatically classifies queries into business categories:

- **Financial**: Revenue, profit, financial performance queries
- **Legal**: Contracts, compliance, litigation queries  
- **Operational**: Business processes, management queries
- **Risk Assessment**: Risk factors, threats, concerns
- **Market Analysis**: Competition, market position queries
- **Compliance**: Regulatory requirements, standards
- **Strategic**: Strategic planning and decision queries
- **General**: Other business queries

## Response Structure

### Citations
Each response includes professionally formatted citations with:
- Source document name and page reference
- Credibility indicators (High/Moderate/Limited Reliability)
- Relevant text excerpts
- Metadata for verification

### Confidence Assessment
Multi-factor confidence scoring including:
- Overall confidence level (High/Medium/Low/Insufficient)
- Data completeness assessment
- Source reliability evaluation
- Confidence score (0.0 - 1.0)

### Business Insights
Structured insights categorized by:
- Risk Assessment findings
- Financial Analysis indicators  
- Operational considerations
- Compliance factors

## Configuration

### Environment Variables

- `OPENAI_API_KEY`: Required OpenAI API key
- `INDEX_PATH`: Path to FAISS index file (optional)
- `DOCUMENTS_PATH`: Path to documents pickle file (optional)

### File Structure

```
project/
├── main.py                          # FastAPI server
├── due_diligence_service.py         # Main service orchestration
├── models.py                        # Data models and structures
├── query_processor.py               # Query analysis and processing
├── search_engine.py                 # Multi-stage search implementation
├── response_generator.py            # Professional response generation
├── requirements.txt                 # Python dependencies
└── database_files/
    ├── *.index                      # FAISS index file
    └── *.documents                  # Document chunks file
```

## Development

### Adding New Query Types

1. Update the `QueryType` enum in `models.py`
2. Add classification patterns in `query_processor.py`
3. Update business term expansions as needed

### Customizing Search Behavior

Modify `search_engine.py` to adjust:
- Source credibility weights
- Temporal relevance calculations
- Business relevance scoring
- Result diversity selection

### Response Customization

Update `response_generator.py` to modify:
- Response templates
- Confidence thresholds
- Citation formats
- Professional language patterns

## Troubleshooting

### Common Issues

1. **"Service not initialized"**
   - Check OpenAI API key is set correctly
   - Verify database files exist at specified paths
   - Check server startup logs for detailed errors

2. **"Database not loaded"**
   - Ensure index and documents files are present
   - Check file permissions
   - Verify file paths in environment variables

3. **Low confidence responses**
   - Check document relevance to queries
   - Consider expanding document collection
   - Review query phrasing for better matching

### Logging

The system provides comprehensive logging. Check console output for:
- Service initialization status
- Database loading progress
- Query processing information
- Error details and troubleshooting hints

## Performance

The system tracks performance metrics including:
- Total queries processed
- Successful response rate
- Average response time
- Source analysis statistics

Access metrics via the `/api/status` endpoint.

## Security Considerations

- API key should be kept secure and not committed to version control
- Consider implementing authentication for production use
- Monitor API usage to prevent abuse
- Review document access permissions

## Support

For issues or questions:
1. Check the server logs for detailed error information
2. Verify all prerequisites are met
3. Ensure database files are properly formatted
4. Test with the health check endpoint first
