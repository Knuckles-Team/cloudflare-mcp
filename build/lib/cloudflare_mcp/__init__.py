"""MCP connector for Cloudflare: the provider's MCP server behind our governance."""

from scion_sdk.connector import Connector

from .access import register_access
from .facades import register_facades
from .governance import register_governance
from .mail_auth import register_mail_auth
from .upstreams import UPSTREAMS

connector = Connector(
    instructions=(
        "Operate Cloudflare through its provider tools, served as cloudflare_<tool>. "
        "Read before you change. Every write asks for approval first."
    ),
    upstreams=UPSTREAMS,
    extra_registrations=(
        register_facades,
        register_mail_auth,
        register_access,
        register_governance,
    ),
)
