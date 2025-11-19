from fastapi import FastAPI, HTTPException, Depends, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from PyPDF2 import PdfReader, PdfWriter
from pydantic import BaseModel
from typing import Optional, List
import uvicorn
import os
import logging
import io
import jwt
from datetime import datetime, timedelta

from fastapi.responses import StreamingResponse
from google.cloud import storage
from google.oauth2 import service_account
import json

# Set up logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Import services
try:
    from due_diligence_service import DueDiligenceService
    from database_service import DatabaseService
    logger.info("Successfully imported services")
except ImportError as e:
    logger.error(f"Failed to import services: {e}")
    raise

# JWT Configuration
SECRET_KEY = os.getenv("JWT_SECRET_KEY", "your-secret-key-change-this-in-production")
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 1440  # 24 hours

# Initialize FastAPI app
app = FastAPI(
    title="Due Diligence AI API",
    description="A FastAPI application with due diligence AI capabilities and user management",
    version="2.0.0"
)

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Security
security = HTTPBearer()

# Global service instances
dd_service = None
db_service = None
gcs_client = None
gcs_bucket = None

# ========== REQUEST/RESPONSE MODELS ==========

class LoginRequest(BaseModel):
    username: str
    password: str

class CreateUserRequest(BaseModel):
    username: str
    password: str
    role: Optional[str] = "user"

class UpdateCredentialsRequest(BaseModel):
    username: str
    new_password: Optional[str] = None
    new_username: Optional[str] = None

class QueryRequest(BaseModel):
    query: str
    top_k: Optional[int] = 10

class CitationMetadata(BaseModel):
    page_number: int
    toc_items: list
    pdf_name: str
    page_summary: str
    topic: str

class Citation(BaseModel):
    id: str
    text: str
    metadata: CitationMetadata

class ResponseData(BaseModel):
    answer: str
    citations: list[Citation]
    confidence: float

class QueryResponse(BaseModel):
    response: ResponseData
    status: str

# ========== JWT HELPER FUNCTIONS ==========

def create_access_token(data: dict, expires_delta: Optional[timedelta] = None):
    """Create JWT access token"""
    to_encode = data.copy()
    if expires_delta:
        expire = datetime.utcnow() + expires_delta
    else:
        expire = datetime.utcnow() + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    to_encode.update({"exp": expire})
    encoded_jwt = jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)
    return encoded_jwt

def verify_token(credentials: HTTPAuthorizationCredentials = Depends(security)) -> dict:
    """Verify JWT token and return user data"""
    try:
        token = credentials.credentials
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        username: str = payload.get("sub")
        role: str = payload.get("role")
        
        if username is None:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid authentication credentials"
            )
        
        return {"username": username, "role": role}
        
    except jwt.ExpiredSignatureError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token has expired"
        )
    except jwt.JWTError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Could not validate credentials"
        )

def verify_admin(current_user: dict = Depends(verify_token)) -> dict:
    """Verify user has admin role"""
    if current_user["role"] != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin privileges required"
        )
    return current_user

# ========== INITIALIZATION FUNCTIONS ==========

def initialize_gcs_client():
    """Initialize GCS client for document fetching"""
    global gcs_client, gcs_bucket
    
    try:
        service_account_json = os.getenv("GCP_SERVICE_ACCOUNT_KEY")
        if not service_account_json:
            logger.error("GCP_SERVICE_ACCOUNT_KEY not found in environment")
            return False
        
        bucket_name = os.getenv("GCS_BUCKET_NAME")
        if not bucket_name:
            logger.error("GCS_BUCKET_NAME not found in environment")
            return False
        
        logger.info("Initializing GCS client...")
        credentials_dict = json.loads(service_account_json)
        credentials = service_account.Credentials.from_service_account_info(credentials_dict)
        gcs_client = storage.Client(credentials=credentials)
        gcs_bucket = gcs_client.bucket(bucket_name)
        
        logger.info(f"GCS client initialized successfully for bucket: {bucket_name}")
        return True
        
    except Exception as e:
        logger.error(f"Error initializing GCS client: {e}")
        return False

def initialize_database():
    """Initialize database service"""
    global db_service
    
    try:
        db_service = DatabaseService()
        logger.info("Database service initialized")
        return True
    except Exception as e:
        logger.error(f"Error initializing database service: {e}")
        return False

def initialize_service():
    """Initialize the due diligence service"""
    global dd_service
    
    try:
        api_key = os.getenv("OPENAI_API_KEY")
        if not api_key:
            logger.error("OPENAI_API_KEY not set!")
            return False
        
        dd_service = DueDiligenceService(openai_api_key=api_key)
        logger.info("Due diligence service initialized")
        
        bucket_name = os.getenv("GCS_BUCKET_NAME")
        index_file = "indexes/local_agent/due-diligence/due-diligence.index"
        documents_file = "indexes/local_agent/due-diligence/due-diligence.documents"
        
        if bucket_name:
            logger.info(f"Loading from GCS bucket: {bucket_name}")
            success = dd_service.load_database_from_gcs(bucket_name, index_file, documents_file)
            return success
        else:
            logger.error("GCS_BUCKET_NAME not configured")
            return False
            
    except Exception as e:
        logger.error(f"Error initializing service: {e}")
        return False

@app.on_event("startup")
async def startup_event():
    """Initialize services on startup"""
    logger.info("Starting up Due Diligence AI API...")
    
    db_success = initialize_database()
    gcs_success = initialize_gcs_client()
    service_success = initialize_service()
    
    if service_success and gcs_success and db_success:
        logger.info("Startup completed successfully - all services operational")
    else:
        logger.warning("Startup completed with warnings - check configuration")

# ========== PUBLIC ENDPOINTS ==========

@app.get("/")
async def root():
    """Root endpoint"""
    return {
        "message": "Due Diligence AI API v2.0",
        "docs": "/docs",
        "features": ["User Management", "Query Logging", "JWT Authentication"]
    }

@app.post("/api/login")
async def login(request: LoginRequest):
    """Login endpoint - returns JWT token"""
    if not db_service:
        raise HTTPException(status_code=503, detail="Database service not available")
    
    auth_result = db_service.authenticate_user(request.username, request.password)
    
    if not auth_result['success']:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=auth_result['message']
        )
    
    # Create JWT token
    access_token = create_access_token(
        data={"sub": auth_result['user']['username'], "role": auth_result['user']['role']}
    )
    
    return {
        "success": True,
        "message": "Login successful",
        "access_token": access_token,
        "token_type": "bearer",
        "user": auth_result['user']
    }

@app.get("/api/health")
async def health_check():
    """Health check endpoint"""
    return {
        "status": "healthy",
        "services": {
            "due_diligence": dd_service is not None,
            "database": db_service is not None,
            "gcs": gcs_client is not None
        }
    }

# ========== USER MANAGEMENT ENDPOINTS (Admin Only) ==========

@app.post("/api/admin/users/create")
async def create_user(request: CreateUserRequest, admin: dict = Depends(verify_admin)):
    """Create a new user (admin only)"""
    if not db_service:
        raise HTTPException(status_code=503, detail="Database service not available")
    
    result = db_service.create_user(request.username, request.password, request.role)
    
    if not result['success']:
        raise HTTPException(status_code=400, detail=result['message'])
    
    return result

@app.delete("/api/admin/users/{username}")
async def delete_user(username: str, admin: dict = Depends(verify_admin)):
    """Delete a user (admin only)"""
    if not db_service:
        raise HTTPException(status_code=503, detail="Database service not available")
    
    result = db_service.delete_user(username)
    
    if not result['success']:
        raise HTTPException(status_code=400, detail=result['message'])
    
    return result

@app.put("/api/admin/users/credentials")
async def update_credentials(request: UpdateCredentialsRequest, admin: dict = Depends(verify_admin)):
    """Update user credentials (admin only)"""
    if not db_service:
        raise HTTPException(status_code=503, detail="Database service not available")
    
    result = db_service.update_user_credentials(
        request.username,
        request.new_password,
        request.new_username
    )
    
    if not result['success']:
        raise HTTPException(status_code=400, detail=result['message'])
    
    return result

@app.get("/api/admin/users")
async def list_users(admin: dict = Depends(verify_admin)):
    """List all users (admin only)"""
    if not db_service:
        raise HTTPException(status_code=503, detail="Database service not available")
    
    users = db_service.list_users()
    return {"users": users, "count": len(users)}

@app.get("/api/admin/users/{username}")
async def get_user(username: str, admin: dict = Depends(verify_admin)):
    """Get user details (admin only)"""
    if not db_service:
        raise HTTPException(status_code=503, detail="Database service not available")
    
    user = db_service.get_user(username)
    
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    
    return user

# ========== QUERY ENDPOINTS (Authenticated) ==========

@app.post("/api/ask", response_model=QueryResponse)
async def ask_endpoint(request: QueryRequest, current_user: dict = Depends(verify_token)):
    """
    Main ask endpoint - processes queries and logs them
    """
    try:
        if not dd_service:
            raise HTTPException(status_code=503, detail="Due diligence service not initialized")
        
        if not request.query.strip():
            raise HTTPException(status_code=400, detail="Query cannot be empty")
        
        logger.info(f"User {current_user['username']} query: {request.query[:100]}...")
        
        # Process the query
        result = dd_service.ask_question(request.query, request.top_k)
        
        # Log the query to database
        if db_service:
            db_service.log_query(
                username=current_user['username'],
                query=request.query,
                response=result,
                top_k=request.top_k
            )
        
        # Handle error responses
        if result["status"] == "error":
            return QueryResponse(
                response=ResponseData(
                    answer=result["response"]["answer"],
                    citations=[],
                    confidence=0.0
                ),
                status="error"
            )
        
        # Convert citations
        citations = []
        try:
            for citation_dict in result["response"]["citations"]:
                metadata = citation_dict.get("metadata", {})
                citation = Citation(
                    id=citation_dict.get("id", ""),
                    text=citation_dict.get("text", ""),
                    metadata=CitationMetadata(
                        page_number=metadata.get("page_number", 0),
                        toc_items=metadata.get("toc_items", []),
                        pdf_name=metadata.get("pdf_name", "Unknown Document"),
                        page_summary=metadata.get("page_summary", ""),
                        topic=metadata.get("topic", "Unknown Topic")
                    )
                )
                citations.append(citation)
        except Exception as e:
            logger.error(f"Error converting citations: {e}")
            citations = []
        
        return QueryResponse(
            response=ResponseData(
                answer=result["response"]["answer"],
                citations=citations,
                confidence=result["response"]["confidence"]
            ),
            status="success"
        )
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Unexpected error: {e}")
        raise HTTPException(status_code=500, detail=str(e))

# ========== QUERY HISTORY ENDPOINTS ==========

@app.get("/api/queries/history")
async def get_my_queries(limit: int = 50, current_user: dict = Depends(verify_token)):
    """Get current user's query history"""
    if not db_service:
        raise HTTPException(status_code=503, detail="Database service not available")
    
    queries = db_service.get_user_queries(current_user['username'], limit)
    return {"queries": queries, "count": len(queries)}

@app.get("/api/admin/queries/all")
async def get_all_queries(limit: int = 100, admin: dict = Depends(verify_admin)):
    """Get all queries (admin only)"""
    if not db_service:
        raise HTTPException(status_code=503, detail="Database service not available")
    
    queries = db_service.get_all_queries(limit)
    return {"queries": queries, "count": len(queries)}

@app.get("/api/admin/queries/user/{username}")
async def get_user_queries(username: str, limit: int = 50, admin: dict = Depends(verify_admin)):
    """Get queries for a specific user (admin only)"""
    if not db_service:
        raise HTTPException(status_code=503, detail="Database service not available")
    
    queries = db_service.get_user_queries(username, limit)
    return {"queries": queries, "count": len(queries), "username": username}

# ========== DOCUMENT ENDPOINTS (Authenticated) ==========

@app.get("/api/document/page/{document_name}/{page_number}")
async def get_document_page(
    document_name: str,
    page_number: int,
    current_user: dict = Depends(verify_token)
):
    """Fetch a specific page from a PDF document"""
    try:
        if not gcs_client or not gcs_bucket:
            raise HTTPException(status_code=503, detail="GCS client not initialized")
        
        gcs_path = f"localDatasets/due-diligence/{document_name}"
        blob = gcs_bucket.blob(gcs_path)
        
        if not blob.exists():
            raise HTTPException(status_code=404, detail="Document not found")
        
        pdf_bytes = blob.download_as_bytes()
        pdf_stream = io.BytesIO(pdf_bytes)
        reader = PdfReader(pdf_stream)
        
        if page_number < 1 or page_number > len(reader.pages):
            raise HTTPException(status_code=404, detail=f"Page {page_number} not found")
        
        writer = PdfWriter()
        writer.add_page(reader.pages[page_number - 1])
        
        output = io.BytesIO()
        writer.write(output)
        output.seek(0)
        
        return StreamingResponse(
            output,
            media_type="application/pdf",
            headers={"Content-Disposition": f"inline; filename=page_{page_number}.pdf"}
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error fetching document page: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/document/file/{file_name}")
async def get_file(file_name: str, current_user: dict = Depends(verify_token)):
    """Download complete file from GCS"""
    try:
        if not gcs_client or not gcs_bucket:
            raise HTTPException(status_code=503, detail="GCS client not initialized")
        
        gcs_path = f"localDatasets/due-diligence/{file_name}"
        blob = gcs_bucket.blob(gcs_path)
        
        if not blob.exists():
            raise HTTPException(status_code=404, detail="File not found")
        
        file_bytes = blob.download_as_bytes()
        file_stream = io.BytesIO(file_bytes)
        
        # Determine content type
        content_type = "application/octet-stream"
        if file_name.lower().endswith('.pdf'):
            content_type = "application/pdf"
        elif file_name.lower().endswith(('.xlsx', '.xls')):
            content_type = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        elif file_name.lower().endswith(('.docx', '.doc')):
            content_type = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
        elif file_name.lower().endswith(('.pptx', '.ppt')):
            content_type = "application/vnd.openxmlformats-officedocument.presentationml.presentation"
        elif file_name.lower().endswith('.csv'):
            content_type = "text/csv"
        
        return StreamingResponse(
            file_stream,
            media_type=content_type,
            headers={"Content-Disposition": f"attachment; filename={file_name}"}
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error downloading file: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/document/info/{document_name}")
async def get_document_info(document_name: str, current_user: dict = Depends(verify_token)):
    """Get information about a document"""
    try:
        if not gcs_client or not gcs_bucket:
            raise HTTPException(status_code=503, detail="GCS client not initialized")
        
        gcs_path = f"localDatasets/due-diligence/{document_name}"
        blob = gcs_bucket.blob(gcs_path)
        
        if not blob.exists():
            raise HTTPException(status_code=404, detail="Document not found")
        
        pdf_bytes = blob.download_as_bytes()
        pdf_stream = io.BytesIO(pdf_bytes)
        reader = PdfReader(pdf_stream)
        
        return {
            "document_name": document_name,
            "total_pages": len(reader.pages),
            "gcs_path": gcs_path,
            "status": "success"
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting document info: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/status")
async def get_service_status(current_user: dict = Depends(verify_token)):
    """Get detailed service status"""
    if not dd_service:
        return {"error": "Service not initialized", "is_loaded": False}
    
    status = dd_service.get_status()
    status["gcs_connected"] = gcs_client is not None
    status["database_connected"] = db_service is not None
    return status

@app.post("/api/reload")
async def reload_service(admin: dict = Depends(verify_admin)):
    """Manually reload the service and database (admin only)"""
    try:
        success = initialize_service()
        if success:
            return {"message": "Service reloaded successfully", "status": "success"}
        else:
            return {"message": "Service reload completed with warnings", "status": "warning"}
    except Exception as e:
        return {"message": f"Service reload failed: {str(e)}", "status": "error"}

if __name__ == "__main__":
    uvicorn.run(
        "main:app",
        host="localhost",
        port=1112,
        reload=True,
        log_level="info"
    )