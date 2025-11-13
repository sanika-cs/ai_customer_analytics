import os
import pkgutil

__version__ = "0.0.1"

# Allow importing app modules via either `ai_customer_analytics.*` or
# `ai_customer_analytics.ai_customer_analytics.*` paths (legacy compatibility).
_nested_path = os.path.join(os.path.dirname(__file__), "ai_customer_analytics")
if os.path.isdir(_nested_path):
	__path__ = pkgutil.extend_path(__path__, __name__)
	if _nested_path not in __path__:
		__path__.append(_nested_path)
