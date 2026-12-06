#!/usr/bin/env python3
"""
Run the PyQualScan AI Dashboard
"""
import sys
from pathlib import Path

# Add src to path
sys.path.append(str(Path(__file__).parent / 'src'))

if __name__ == "__main__":
    from pyqualescan.visualization.dashboard import main
    main()