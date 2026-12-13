"""glTF export shared by the LOD builds (same settings as the queen)."""
import bpy, os, subprocess

HERE = os.path.dirname(os.path.abspath(__file__))


def export_glb(rig, mesh, raw, out, optimize='optimize_glb.sh', extra=()):
    bpy.ops.object.select_all(action='DESELECT')
    rig.select_set(True); mesh.select_set(True)
    sock = bpy.data.objects.get('load_socket')
    if sock:
        sock.select_set(True)
    bpy.context.view_layer.objects.active = rig
    bpy.ops.export_scene.gltf(
        filepath=raw, export_format='GLB', use_selection=True,
        export_yup=True, export_apply=False, export_texcoords=True, export_normals=True,
        export_tangents=True, export_materials='EXPORT', export_image_format='AUTO',
        export_skins=True, export_def_bones=True, export_animations=True,
        export_animation_mode='ACTIONS', export_force_sampling=False, export_frame_step=1,
        export_optimize_animation_size=False, export_anim_single_armature=True,
        export_reset_pose_bones=True, export_morph=False, export_vertex_color='NONE',
        export_all_influences=False, export_extras=False)
    subprocess.run(['bash', os.path.join(HERE, optimize), raw, out] + list(extra), check=True)
