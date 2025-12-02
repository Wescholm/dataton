#!/usr/bin/env python3
"""Sample extract task."""

import sys
import time
import random

def main():
    print("Starting data extraction...")

    # Simulate extracting data
    for i in range(1, 11):
        time.sleep(0.5)
        records = random.randint(80, 120)
        print(f"Batch {i}/10: Extracted {records} records")

    total = random.randint(900, 1100)
    print(f"Extraction complete. Total records: {total}")
    return 0

if __name__ == "__main__":
    sys.exit(main())
