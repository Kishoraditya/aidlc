#!/usr/bin/env python3
"""new_task.py: scaffold a Task folder from templates (what new-task.sh calls).

Usage: python3 .aidlc/scripts/new_task.py "Short imperative title" [type] [size] [risk]
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from aidlc_lib import TASKS, scaffold_task  # noqa: E402

if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    a = sys.argv[1:] + [None] * 3
    try:
        tid = scaffold_task(a[0], a[1] or "feat", a[2] or 1, a[3] or "S")
    except (ValueError, OSError) as e:
        sys.exit(f"❌ {e}")
    print(f"✅ Created {TASKS / tid}")
    print("   Next: fill contract.md, context-pack.md, acceptance.json (EARS + verify cmd); run ready.py --check")
