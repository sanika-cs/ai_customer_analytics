import os

# Bridge legacy import path `ai_customer_analytics.doctype` to the nested package.

_base_dir = os.path.dirname(__file__)
_app_dir = os.path.dirname(_base_dir)
_actual_dir = os.path.join(_app_dir, "ai_customer_analytics", "doctype")

__path__ = [_base_dir]
if os.path.isdir(_actual_dir) and _actual_dir not in __path__:
	__path__.append(_actual_dir)
