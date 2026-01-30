"""Configuration management for Hospital Billing Process Mining Dashboard."""
import os
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

class Config:
    """Application configuration for Hospital Billing Analysis."""
    
    # Project settings
    PROJECT_NAME = "Hospital Billing Analysis"
    PROJECT_SUBTITLE = "Formal Methods Academic Project"
    
    # Flask settings
    SECRET_KEY = os.getenv('FLASK_SECRET_KEY', 'dev-secret-key')
    DEBUG = os.getenv('FLASK_DEBUG', 'True').lower() == 'true'
    
    # OpenAI settings
    OPENAI_API_KEY = os.getenv('OPENAI_API_KEY')
    OPENAI_MODEL = 'gpt-4o-mini'
    
    # Google Gemini settings
    GEMINI_API_KEY = os.getenv('GEMINI_API_KEY')
    
    # File upload settings
    UPLOAD_FOLDER = os.path.join(os.path.dirname(__file__), 'uploads')
    OUTPUT_FOLDER = os.path.join(os.path.dirname(__file__), 'static', 'images', 'generated')
    MAX_CONTENT_LENGTH = 500 * 1024 * 1024  # 500MB max file size just in case
    ALLOWED_EXTENSIONS = {'csv', 'xes'}
    
    # Hospital Billing Process Activities
    HOSPITAL_BILLING_ACTIVITIES = [
        'NEW',           # New billing case created
        'FIN',           # Financial processing
        'RELEASE',       # Case released
        'CODE OK',       # Billing code validated
        'CODE NOK',      # Billing code failed
        'CODE ERROR',    # Error in billing code
        'BILLED',        # Case billed
        'STORNO',        # Billing cancelled/reversed
        'REJECT',        # Case rejected
        'REOPEN',        # Case reopened
        'DELETE',        # Case deleted
        'CHANGE DIAGN',  # Diagnosis changed
        'SET STATUS',    # Status changed
        'MANUAL',        # Manual intervention
        'JOIN-PAT',      # Patient records joined
        'EMPTY',         # Empty step
        'CHANGE END',    # End date changed
        'ZDBC_BEHAN',    # Special DB treatment
    ]
    
    # Predefined LTL patterns for Hospital Billing
    HOSPITAL_BILLING_LTL_PATTERNS = {
        'billing_completion': {
            'name': 'Billing Completion',
            'description': 'Every NEW case is eventually BILLED',
            'formula': 'G(NEW -> F(BILLED))',
            'activity_a': 'NEW',
            'activity_b': 'BILLED',
            'pattern': 'response'
        },
        'code_validation': {
            'name': 'Code Validation',
            'description': 'RELEASE is followed by CODE OK',
            'formula': 'G(RELEASE -> F(CODE OK))',
            'activity_a': 'RELEASE',
            'activity_b': 'CODE OK',
            'pattern': 'response'
        },
        'rejection_handling': {
            'name': 'Rejection Handling',
            'description': 'REJECT leads to REOPEN or DELETE',
            'formula': 'G(REJECT -> F(REOPEN | DELETE))',
            'activity_a': 'REJECT',
            'activity_b': 'REOPEN',
            'pattern': 'response'
        },
        'new_first': {
            'name': 'Case Initiation',
            'description': 'FIN only after NEW',
            'formula': '(¬FIN U NEW) ∨ G(¬FIN)',
            'activity_a': 'NEW',
            'activity_b': 'FIN',
            'pattern': 'precedence'
        },
        'no_code_error': {
            'name': 'No Code Errors (Ideal)',
            'description': 'CODE ERROR should never occur',
            'formula': 'G(¬CODE ERROR)',
            'activity_a': 'CODE ERROR',
            'pattern': 'absence'
        }
    }
    
    @staticmethod
    def init_app(app):
        """Initialize application directories."""
        os.makedirs(Config.UPLOAD_FOLDER, exist_ok=True)
        os.makedirs(Config.OUTPUT_FOLDER, exist_ok=True)
