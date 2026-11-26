"""Start the installed Blender add-on in an isolated Blender GUI session."""
import bpy

if not bpy.data.filepath:
    bpy.context.scene.name = "Cell 21700 | Inspection"
bpy.context.scene.blendermcp_port = 9876
bpy.ops.blendermcp.start_server()
