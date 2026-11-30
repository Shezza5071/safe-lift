import os
import sys
import tempfile
from pathlib import Path

# Configure before the app is imported: demo mode, throwaway data directory.
os.environ["MAX_DEMO_MODE"] = "1"
os.environ["MAX_DATA_DIR"] = tempfile.mkdtemp(prefix="max-test-")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
