"""Open a real MCP stdio session to the project-local server and query Blender."""
import argparse
import asyncio
import json
import os
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

ROOT = Path(__file__).resolve().parents[1]

async def inspect(project_pid=None):
    env = dict(os.environ, BLENDER_HOST="127.0.0.1", BLENDER_PORT="9876",
               DISABLE_TELEMETRY="true", APPDATA=str(ROOT/".venv"/"mcp-data"))
    server = StdioServerParameters(command=str(ROOT/".venv/Scripts/mcp-for-blender.exe"), env=env)
    with (ROOT/"board/mcp-server.log").open("w",encoding="utf-8") as log:
        async with stdio_client(server, errlog=log) as pipes:
            async with ClientSession(*pipes) as client:
                handshake = await client.initialize()
                available = await client.list_tools()
                if project_pid is not None:
                    filename=str((ROOT/'deliver/21700.blend').resolve())
                    if not Path(filename).is_file():
                        raise FileNotFoundError(filename)
                    code=("import os, bpy\n"
                          f"assert os.getpid() == {int(project_pid)}, 'Different Blender instance'\n"
                          f"bpy.app.timers.register(lambda: (bpy.ops.wm.open_mainfile(filepath={filename!r}), None)[1], first_interval=0.5)\n"
                          "print('PROJECT_LOAD_SCHEDULED')")
                    opened=await client.call_tool("execute_blender_code",{"code":code})
                    if opened.isError or not any('PROJECT_LOAD_SCHEDULED' in getattr(x,'text','') for x in opened.content):
                        raise RuntimeError(str(opened.content))
                    await asyncio.sleep(6)
                reply = await client.call_tool("get_scene_info", {"limit":4,"fields":["settings"]})
                scene = "\n".join(c.text for c in reply.content if c.type=="text")
                project_ok="21700.blend" in scene and "26 mesh" in scene
                if reply.isError or not (project_ok or "Cell 21700" in scene or "Cube" in scene):
                    raise RuntimeError(scene)
                if project_pid is not None and '21700.blend' not in scene:
                    raise RuntimeError(scene)
                evidence = dict(server=handshake.serverInfo.model_dump(), tools=len(available.tools), scene=scene)
                (ROOT/"board/mcp.json").write_text(json.dumps(evidence,indent=2),encoding="utf-8")
                print(scene)

if __name__ == "__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument('--open-project-in-pid',type=int,help='Load the delivery scene into the project-owned Blender instance')
    asyncio.run(inspect(parser.parse_args().open_project_in_pid))
