# Copyright © Charlie Howard 2026 All rights reserved

import re
import sys

PATTERN = re.compile(r"^v?(\d+(?:\.\d+)*)(?:b(\d+))?$")


def rank(text):
    match = PATTERN.match(text)
    if not match:
        raise ValueError(f"'{text}' isn't a version like 1.2.3.4 or 1.2.3.4b5")
    numbers = tuple(int(n) for n in match[1].split("."))
    beta = int(match[2]) if match[2] else float("inf")
    return numbers, beta


def main():
    if len(sys.argv) == 4 and sys.argv[1] == "newer":
        sys.exit(0 if rank(sys.argv[2]) > rank(sys.argv[3]) else 1)
    if len(sys.argv) == 3 and sys.argv[1] == "branch":
        rank(sys.argv[2])
        print("beta" if "b" in sys.argv[2].lstrip("v") else "master")
        return
    sys.exit("Usage: version.py newer <a> <b> | version.py branch <version>")


if __name__ == "__main__":
    main()
