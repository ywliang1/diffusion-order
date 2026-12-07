"""Compatibility import for historical parser tests; not the fresh-study scorer.

New experiments must implement and freeze their own scoring policy in final_stage.
"""
from .archive.stage4.lenient import lenient

__all__ = ['lenient']
