"""Phase 0 checkpoint: confirm your model key works.

Run from the project folder:
    python scripts/hello_llm.py
"""
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parent.parent))

from agent.llm import get_llm

llm = get_llm()
reply = llm.invoke("In one sentence: what is a CFP for a tech conference?")
print(reply.content)
