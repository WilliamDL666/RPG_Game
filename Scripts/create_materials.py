"""Creates the parameterized materials the C++ visuals use, in /Game/HeroVerse/Materials.

  M_Glow          opaque unlit emissive   (Color, Intensity)
  M_GlowAdditive  additive unlit          (Color, Intensity)
  M_Solid         lit opaque paint        (Color, Metallic, Roughness)

Run headless:
  UnrealEditor-Cmd.exe E:/RPG/HeroVerse.uproject -run=pythonscript -script="E:/RPG/Scripts/create_materials.py"
"""
import unreal

FOLDER = "/Game/HeroVerse/Materials"
mel = unreal.MaterialEditingLibrary
asset_tools = unreal.AssetToolsHelpers.get_asset_tools()


def new_material(name):
    path = FOLDER + "/" + name
    if unreal.EditorAssetLibrary.does_asset_exist(path):
        unreal.EditorAssetLibrary.delete_asset(path)
    material = asset_tools.create_asset(name, FOLDER, unreal.Material, unreal.MaterialFactoryNew())
    # Used on Nanite meshes (crates), instanced meshes and the cartoon heroes; flag it up front so the shaders exist.
    material.set_editor_property("used_with_nanite", True)
    material.set_editor_property("used_with_instanced_static_meshes", True)
    material.set_editor_property("used_with_skeletal_mesh", True)
    return material


def vector_param(material, name, default, x, y):
    node = mel.create_material_expression(material, unreal.MaterialExpressionVectorParameter, x, y)
    node.set_editor_property("parameter_name", name)
    node.set_editor_property("default_value", default)
    return node


def scalar_param(material, name, default, x, y):
    node = mel.create_material_expression(material, unreal.MaterialExpressionScalarParameter, x, y)
    node.set_editor_property("parameter_name", name)
    node.set_editor_property("default_value", default)
    return node


def make_glow(name, blend_mode):
    material = new_material(name)
    material.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
    material.set_editor_property("blend_mode", blend_mode)
    color = vector_param(material, "Color", unreal.LinearColor(1, 1, 1, 1), -500, 0)
    intensity = scalar_param(material, "Intensity", 5.0, -500, 200)
    multiply = mel.create_material_expression(material, unreal.MaterialExpressionMultiply, -250, 100)
    mel.connect_material_expressions(color, "", multiply, "A")
    mel.connect_material_expressions(intensity, "", multiply, "B")
    mel.connect_material_property(multiply, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    mel.recompile_material(material)
    unreal.EditorAssetLibrary.save_loaded_asset(material)


def make_solid():
    material = new_material("M_Solid")
    color = vector_param(material, "Color", unreal.LinearColor(0.5, 0.5, 0.5, 1), -500, 0)
    metallic = scalar_param(material, "Metallic", 0.0, -500, 200)
    roughness = scalar_param(material, "Roughness", 0.5, -500, 350)
    mel.connect_material_property(color, "", unreal.MaterialProperty.MP_BASE_COLOR)
    mel.connect_material_property(metallic, "", unreal.MaterialProperty.MP_METALLIC)
    mel.connect_material_property(roughness, "", unreal.MaterialProperty.MP_ROUGHNESS)
    mel.recompile_material(material)
    unreal.EditorAssetLibrary.save_loaded_asset(material)


def flag_prototype_grid():
    # The template grid material isn't flagged for instanced meshes, which the city buildings are.
    grid = unreal.load_asset("/Game/LevelPrototyping/Materials/M_PrototypeGrid")
    grid.set_editor_property("used_with_instanced_static_meshes", True)
    mel.recompile_material(grid)
    unreal.EditorAssetLibrary.save_loaded_asset(grid)


flag_prototype_grid()
make_glow("M_Glow", unreal.BlendMode.BLEND_OPAQUE)
make_glow("M_GlowAdditive", unreal.BlendMode.BLEND_ADDITIVE)
make_solid()
unreal.log("HeroVerse: materials created in " + FOLDER)
