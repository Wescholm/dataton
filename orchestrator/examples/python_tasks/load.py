#!/usr/bin/env python3
"""Sample load task."""

import sys
import time
import os

def main():
    destination = os.environ.get("DESTINATION", "default_db")
    print(f"Loading data to: {destination}")

    # Simulate loading data
    batches = 5
    for i in range(1, batches + 1):
        time.sleep(0.8)
        print(f"Loading batch {i}/{batches}...")

    print("Data loaded successfully!")
    print(f"Total batches: {batches}")
    return 0

if __name__ == "__main__":
    sys.exit(main())
