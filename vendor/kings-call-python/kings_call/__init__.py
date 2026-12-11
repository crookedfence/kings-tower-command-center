"""King's Call (Python). Loads the git-ignored .env next to kc.py (tastytrade keys) if it exists."""
import os
try:
    from dotenv import load_dotenv
    load_dotenv(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".env"))   # never overrides real environment variables
except ImportError:
    pass
