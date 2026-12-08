"""Process-local provider availability guard, scoped to provider and model."""
from threading import Lock
from time import monotonic
import os

_lock=Lock()
_failures={}

def unavailable(endpoint):
    with _lock:
        count,until=_failures.get(endpoint,(0,0))
        if until and until<=monotonic():
            _failures.pop(endpoint,None)
            return False
        return count>=3

def observed(endpoint,failed):
    with _lock:
        if not failed:
            _failures.pop(endpoint,None)
            return
        count,_=_failures.get(endpoint,(0,0))
        _failures[endpoint]=(count+1,monotonic()+30 if count>=2 else 0)

def output_limit():
    try:
        return max(256,min(4096,int(os.getenv("TRIVENI_LLM_MAX_OUTPUT_TOKENS","1000"))))
    except ValueError:
        return 1000
