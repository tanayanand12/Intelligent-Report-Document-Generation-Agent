from google.cloud import firestore
from google.oauth2 import service_account
import json
import os
import logging
from datetime import datetime
from typing import Optional, List, Dict
import bcrypt

logger = logging.getLogger(__name__)

def make_serializable(obj):
    """Recursively convert any non-JSON-serializable objects (like Enums) to strings"""
    if isinstance(obj, dict):
        return {k: make_serializable(v) for k, v in obj.items()}
    elif isinstance(obj, list):
        return [make_serializable(v) for v in obj]
    elif hasattr(obj, "name") and hasattr(obj, "value"):
        # Likely an Enum — store its string value
        return obj.value
    elif isinstance(obj, (str, int, float, bool)) or obj is None:
        return obj
    else:
        return str(obj)

class DatabaseService:
    """Service for managing users and query logs in Firestore"""
    
    def __init__(self):
        self.db = None
        self.initialize_firestore()
    
    def initialize_firestore(self):
        """Initialize Firestore client"""
        try:
            service_account_json = os.getenv("GCP_SERVICE_ACCOUNT_KEY")
            if not service_account_json:
                raise ValueError("GCP_SERVICE_ACCOUNT_KEY not found")
            
            credentials_dict = json.loads(service_account_json)
            credentials = service_account.Credentials.from_service_account_info(credentials_dict)
            self.db = firestore.Client(credentials=credentials)
            
            logger.info("Firestore initialized successfully")
            
            # Create admin user if not exists
            self._ensure_admin_exists()
            
        except Exception as e:
            logger.error(f"Error initializing Firestore: {e}")
            raise
    
    def _ensure_admin_exists(self):
        """Create default admin user if it doesn't exist"""
        try:
            admin_ref = self.db.collection('diligenceUsers').document('admin@intraintel.ai')
            admin_doc = admin_ref.get()
            
            if not admin_doc.exists:
                hashed_password = bcrypt.hashpw('secret123'.encode('utf-8'), bcrypt.gensalt())
                admin_ref.set({
                    'username': 'admin@intraintel.ai',
                    'password': hashed_password.decode('utf-8'),
                    'role': 'admin',
                    'created_at': firestore.SERVER_TIMESTAMP,
                    'is_active': True
                })
                logger.info("Default admin user created")
        except Exception as e:
            logger.error(f"Error creating admin user: {e}")
    
    # ========== USER MANAGEMENT ==========
    
    def create_user(self, username: str, password: str, role: str = 'user') -> Dict:
        """Create a new user"""
        try:
            # Check if user already exists
            user_ref = self.db.collection('diligenceUsers').document(username)
            if user_ref.get().exists:
                return {'success': False, 'message': 'User already exists'}
            
            # Hash password
            hashed_password = bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt())
            
            # Create user
            user_ref.set({
                'username': username,
                'password': hashed_password.decode('utf-8'),
                'role': role,
                'created_at': firestore.SERVER_TIMESTAMP,
                'is_active': True
            })
            
            logger.info(f"User created: {username}")
            return {'success': True, 'message': 'User created successfully'}
            
        except Exception as e:
            logger.error(f"Error creating user: {e}")
            return {'success': False, 'message': str(e)}
    
    def delete_user(self, username: str) -> Dict:
        """Delete a user"""
        try:
            # Prevent deleting admin
            if username == 'admin@intraintel.ai':
                return {'success': False, 'message': 'Cannot delete admin user'}
            
            user_ref = self.db.collection('diligenceUsers').document(username)
            if not user_ref.get().exists:
                return {'success': False, 'message': 'User not found'}
            
            user_ref.delete()
            logger.info(f"User deleted: {username}")
            return {'success': True, 'message': 'User deleted successfully'}
            
        except Exception as e:
            logger.error(f"Error deleting user: {e}")
            return {'success': False, 'message': str(e)}
    
    def update_user_credentials(self, username: str, new_password: Optional[str] = None, 
                               new_username: Optional[str] = None) -> Dict:
        """Update user credentials"""
        try:
            user_ref = self.db.collection('diligenceUsers').document(username)
            user_doc = user_ref.get()
            
            if not user_doc.exists:
                return {'success': False, 'message': 'User not found'}
            
            user_data = user_doc.to_dict()
            
            # If changing username
            if new_username and new_username != username:
                # Check if new username exists
                new_user_ref = self.db.collection('diligenceUsers').document(new_username)
                if new_user_ref.get().exists:
                    return {'success': False, 'message': 'New username already exists'}
                
                # Create new user with same data
                user_data['username'] = new_username
                if new_password:
                    hashed_password = bcrypt.hashpw(new_password.encode('utf-8'), bcrypt.gensalt())
                    user_data['password'] = hashed_password.decode('utf-8')
                
                user_data['updated_at'] = firestore.SERVER_TIMESTAMP
                new_user_ref.set(user_data)
                
                # Delete old user (unless it's admin)
                if username != 'admin@intraintel.ai':
                    user_ref.delete()
                
                logger.info(f"User renamed from {username} to {new_username}")
                return {'success': True, 'message': 'Username updated successfully'}
            
            # If only changing password
            if new_password:
                hashed_password = bcrypt.hashpw(new_password.encode('utf-8'), bcrypt.gensalt())
                user_ref.update({
                    'password': hashed_password.decode('utf-8'),
                    'updated_at': firestore.SERVER_TIMESTAMP
                })
                logger.info(f"Password updated for user: {username}")
                return {'success': True, 'message': 'Password updated successfully'}
            
            return {'success': False, 'message': 'No changes specified'}
            
        except Exception as e:
            logger.error(f"Error updating user credentials: {e}")
            return {'success': False, 'message': str(e)}
    
    def authenticate_user(self, username: str, password: str) -> Dict:
        """Authenticate a user"""
        try:
            user_ref = self.db.collection('diligenceUsers').document(username)
            user_doc = user_ref.get()
            
            if not user_doc.exists:
                return {'success': False, 'message': 'Invalid credentials'}
            
            user_data = user_doc.to_dict()
            
            # Check if user is active
            if not user_data.get('is_active', True):
                return {'success': False, 'message': 'User account is disabled'}
            
            # Verify password
            if bcrypt.checkpw(password.encode('utf-8'), user_data['password'].encode('utf-8')):
                return {
                    'success': True,
                    'message': 'Authentication successful',
                    'user': {
                        'username': user_data['username'],
                        'role': user_data['role']
                    }
                }
            else:
                return {'success': False, 'message': 'Invalid credentials'}
                
        except Exception as e:
            logger.error(f"Error authenticating user: {e}")
            return {'success': False, 'message': 'Authentication error'}
    
    def list_users(self) -> List[Dict]:
        """List all users (admin only)"""
        try:
            users_ref = self.db.collection('diligenceUsers')
            users = []
            
            for doc in users_ref.stream():
                user_data = doc.to_dict()
                # Don't include password in response
                users.append({
                    'username': user_data['username'],
                    'role': user_data['role'],
                    'created_at': user_data.get('created_at'),
                    'is_active': user_data.get('is_active', True)
                })
            
            return users
            
        except Exception as e:
            logger.error(f"Error listing users: {e}")
            return []
    
    def get_user(self, username: str) -> Optional[Dict]:
        """Get user details"""
        try:
            user_ref = self.db.collection('diligenceUsers').document(username)
            user_doc = user_ref.get()
            
            if not user_doc.exists:
                return None
            
            user_data = user_doc.to_dict()
            # Don't include password
            return {
                'username': user_data['username'],
                'role': user_data['role'],
                'created_at': user_data.get('created_at'),
                'is_active': user_data.get('is_active', True)
            }
            
        except Exception as e:
            logger.error(f"Error getting user: {e}")
            return None
    
    # ========== QUERY LOGGING ==========
        
    def log_query(self, username: str, query: str, response: Dict, top_k: int = 10) -> Dict:
        """Log a user query and response"""
        try:
            clean_res = response.get("response", response)
            
            answer = clean_res.get("answer", "No answer found")
            citations = clean_res.get("citations", [])
            confidence = clean_res.get("confidence", None)

            answer = make_serializable(answer)
            citations = make_serializable(citations)
            confidence = make_serializable(confidence)

            doc_data = {
                'username': username,
                'query': query,
                'answer': answer,
                'citations': citations,
                'confidence': confidence,
                'top_k': top_k,
                'timestamp': firestore.SERVER_TIMESTAMP, 
                'status': response.get('status', 'unknown') if isinstance(response, dict) else 'unknown'
            }

            # Save to Firestore
            self.db.collection('query_logs').document().set(doc_data)

            logger.info(f"Query logged successfully for user: {username}")
            return {'success': True}

        except Exception as e:
            logger.error(f"Error logging query: {e}")
            return {'success': False, 'message': str(e)}
    
    def get_user_queries(self, username: str, limit: int = 50) -> List[Dict]:
        """Get query history for a user, normalize response to safe JSON."""
        try:
            queries_ref = self.db.collection('query_logs')\
                .where('username', '==', username)\
                .order_by('timestamp', direction=firestore.Query.DESCENDING)\
                .limit(limit)
            
            queries = []
            for doc in queries_ref.stream():
                query_data = doc.to_dict()
                resp = query_data.get('response')

                # Normalize response
                answer_only = {"answer": ""}
                if isinstance(resp, dict):
                    if 'answer' in resp:
                        answer_only["answer"] = str(resp.get('answer', ""))
                    elif 'response' in resp and isinstance(resp['response'], dict):
                        answer_only["answer"] = str(resp['response'].get('answer', ""))
                elif isinstance(resp, str):
                    # fallback if someone stored Python-style string
                    answer_only["answer"] = resp
                
                queries.append({
                    'query_id': doc.id,
                    'query': query_data.get('query', ""),
                    'timestamp': query_data.get('timestamp'),
                    'status': query_data.get('status'),
                    'answer': query_data.get("answer"),
                    'citations': query_data.get("citations", []),
                    'confidence': query_data.get("confidence"),
                })
            
            return queries
        except Exception as e:
            logger.error(f"Error getting user queries: {e}")
            return []


    def get_all_queries(self, limit: int = 100) -> List[Dict]:
        """Get all queries (admin only)"""
        try:
            queries_ref = self.db.collection('query_logs')\
                .order_by('timestamp', direction=firestore.Query.DESCENDING)\
                .limit(limit)
            
            queries = []
            for doc in queries_ref.stream():
                query_data = doc.to_dict()
                resp = query_data.get('response')
                # If response is {'answer': '...'} or {'response': {'answer': '...'}}
                if isinstance(resp, dict) and 'answer' in resp:
                    answer_only = {'answer': resp['answer']}
                elif isinstance(resp, dict) and 'response' in resp and 'answer' in resp['response']:
                    answer_only = {'answer': resp['response']['answer']}
                else:
                    answer_only = resp
                queries.append({
                    'query_id': doc.id,
                    'username': query_data['username'],
                    'query': query_data['query'],
                    'timestamp': query_data.get('timestamp'),
                    'status': query_data.get('status'),
                    'answer': query_data.get("answer"),
                    'citations': query_data.get("citations", []),
                    'confidence': query_data.get("confidence"),
                })
            
            return queries
        except Exception as e:
            logger.error(f"Error getting all queries: {e}")
            return []