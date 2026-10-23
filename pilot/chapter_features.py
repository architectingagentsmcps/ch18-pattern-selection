from .capabilities import Empty, read_lesson, list_practice
from .delegation import Children
from .lab_support import initialize
from .mcp_client import RemoteTools
from .network_math import calculate_ipv4
from .selection import SelectionOut, evaluate
from .schemas import ErrorOut

MCP_TOOLS = [read_lesson, list_practice, calculate_ipv4]


def register(app, database, compare_handler, feature_tools):
    @app.post("/patterns/compare", response_model=SelectionOut, responses={503: {"model": ErrorOut}})
    async def compare(request: Empty):
        """Retain all eight equal-contract cases for each of three measured policies."""
        return await evaluate(database(), RemoteTools(), Children(),
                              supervisor=feature_tools)
