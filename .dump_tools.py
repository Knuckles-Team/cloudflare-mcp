import asyncio, json, sys

try:
    from scion_sdk.connector._serve import build_server
except ImportError:
    from scion_sdk._connector_serve import build_server
mcp = build_server(sys.argv[1], command_args=[])[1]


async def go():
    out = {}
    for t in await mcp.list_tools():
        out[t.name] = list((t.parameters or {}).get("properties", {}))
    print("TOOLS_JSON=" + json.dumps(out))


asyncio.run(go())
