"""Import rigid V01 mesh, pilot/vehicle clips and PBR atlas. No asset folder deletes."""
from pathlib import Path
import unreal as u

src=Path(__file__).resolve().parents[1]/'SourceArt'/'Vanguard'
dst='/Game/Characters/Vanguard'
E=u.EditorAssetLibrary
M=u.MaterialEditingLibrary
tools=u.AssetToolsHelpers.get_asset_tools()
skeleton=u.load_asset('/Game/Characters/Mannequins/Meshes/SK_Mannequin')
def info(s):u.log('Vanguard: '+str(s))
def props(obj,**d):
    for k,v in d.items():obj.set_editor_property(k,v)
    return obj
def save(a):
    if not E.save_loaded_asset(a,False):raise RuntimeError(a.get_name())
def asset(name):
    return u.load_asset(dst+'/'+name) if E.does_asset_exist(dst+'/'+name) else None
def task(name,ext,ui=None):
    t=props(u.AssetImportTask(),filename=str(src/(name+ext)),automated=True,
        destination_name=name,destination_path=dst,replace_existing=True,save=False)
    if ui:props(t,options=ui)
    tools.import_asset_tasks([t])
    info(list(t.get_editor_property('imported_object_paths')))
    a=asset(name)
    if not a:raise RuntimeError('missing '+name)
    return a

u.SystemLibrary.execute_console_command(None,'Interchange.FeatureFlags.Import.FBX 0')
def fbx(name,animation=False):
    kind=u.FBXImportType.FBXIT_ANIMATION if animation else u.FBXImportType.FBXIT_SKELETAL_MESH
    ui=props(u.FbxImportUI(),automated_import_should_detect_type=False,import_mesh=not animation,
        import_as_skeletal=True,mesh_type_to_import=kind,skeleton=skeleton,
        import_materials=False,import_textures=False,import_animations=animation,create_physics_asset=False)
    if animation:
        props(ui.anim_sequence_import_data,import_bone_tracks=True,use_default_sample_rate=True)
    else:
        props(ui.skeletal_mesh_import_data,import_morph_targets=False,update_skeleton_reference_pose=False)
    return task(name,'.fbx',ui)
def connect(a,out,b,slot):
    assert M.connect_material_expressions(a,out,b,slot),slot
def material(name):
    m=asset(name) or tools.create_asset(name,dst,u.Material,u.MaterialFactoryNew())
    # Fresh graphs only. Removing expressions from loaded graphs in a commandlet can assert.
    props(m,used_with_skeletal_mesh=True)
    return m
def node(m,cls,x,y,**k):return props(M.create_material_expression(m,cls,x,y),**k)
def pin(a,out,key):
    assert M.connect_material_property(a,out,getattr(u.MaterialProperty,'MP_'+key)),key

def atlas():
    m=asset('M_Vanguard')
    if m:
        glow=M.get_material_property_input_node(m,u.MaterialProperty.MP_EMISSIVE_COLOR)
        for expr in M.get_inputs_for_material_expression(m,glow):
            if isinstance(expr,u.MaterialExpressionConstant):props(expr,r=3.5)
        tex=asset('T_Vanguard_E')
        props(tex,mip_gen_settings=u.TextureMipGenSettings.TMGS_NO_MIPMAPS)
        save(tex)
        M.recompile_material(m);save(m)
        return m
    m=material('M_Vanguard')
    sam=u.MaterialSamplerType
    maps={}
    for i,(suffix,sampler) in enumerate([('D',sam.SAMPLERTYPE_COLOR),('ORM',sam.SAMPLERTYPE_MASKS),
                                    ('N',sam.SAMPLERTYPE_NORMAL),('E',sam.SAMPLERTYPE_COLOR)]):
        tex=task('T_Vanguard_'+suffix,'.png')
        if suffix=='N':
            props(tex,compression_settings=u.TextureCompressionSettings.TC_NORMALMAP,srgb=False)
        elif suffix=='ORM':
            props(tex,compression_settings=u.TextureCompressionSettings.TC_MASKS,srgb=False)
        else:
            props(tex,compression_settings=u.TextureCompressionSettings.TC_DEFAULT,srgb=True)
        if suffix=='E':props(tex,mip_gen_settings=u.TextureMipGenSettings.TMGS_NO_MIPMAPS)
        save(tex)
        maps[suffix]=node(m,u.MaterialExpressionTextureSample,-690,i*290-420,texture=tex,sampler_type=sampler)
    pin(maps['D'],'RGB','BASE_COLOR')
    pin(maps['ORM'],'R','AMBIENT_OCCLUSION');pin(maps['ORM'],'G','ROUGHNESS');pin(maps['ORM'],'B','METALLIC')
    pin(maps['N'],'RGB','NORMAL')
    mult=node(m,u.MaterialExpressionMultiply,-270,400)
    connect(maps['E'],'RGB',mult,'A')
    connect(node(m,u.MaterialExpressionConstant,-425,566,r=3.5),'',mult,'B')
    pin(mult,'','EMISSIVE_COLOR')
    M.recompile_material(m);save(m)
    return m
def canopy():
    m=asset('M_Canopy')
    if m:
        props(M.get_material_property_input_node(m,u.MaterialProperty.MP_EMISSIVE_COLOR),constant=u.LinearColor(.004,.025,.036,1))
        props(M.get_material_property_input_node(m,u.MaterialProperty.MP_OPACITY),exponent=4.6,base_reflect_fraction=.035)
        M.recompile_material(m);save(m)
        return m
    m=material('M_Canopy')
    props(m,blend_mode=u.BlendMode.BLEND_TRANSLUCENT,shading_model=u.MaterialShadingModel.MSM_UNLIT)
    pin(node(m,u.MaterialExpressionConstant3Vector,-280,0,constant=u.LinearColor(.004,.025,.036,1)),'','EMISSIVE_COLOR')
    fresnel=node(m,u.MaterialExpressionFresnel,-770,210,exponent=4.6,base_reflect_fraction=.035)
    pin(fresnel,'','OPACITY')
    M.recompile_material(m);save(m)
    return m
if '-clipsOnly' not in u.SystemLibrary.get_command_line():
    mesh=asset('SKM_Vanguard') if '-reuseMesh' in u.SystemLibrary.get_command_line() else fbx('SKM_Vanguard')
    info('bound '+str(mesh.get_bounds().box_extent))
    save(skeleton)
    alloy=atlas()
    glas=canopy()
    slots=list(mesh.get_editor_property('materials'))
    for slot in slots:
        key=str(slot.material_slot_name)
        info('slot '+key)
        props(slot,material_interface=glas if 'Canopy' in key else alloy)
    props(mesh,materials=slots,physics_asset=u.load_asset('/Game/Characters/Mannequins/Rigs/PA_Mannequin'))
    save(mesh)
for filename in sorted(src.glob('*.fbx')):
    name=filename.stem
    if name.startswith('SKM'):continue
    if asset(name) and '-newOnly' in u.SystemLibrary.get_command_line():continue
    seq=fbx(name,True)
    save(seq)
    info('clip '+name+' '+str(seq.get_play_length()))
save(skeleton)
for snd in sorted(src.glob('S_*.wav')):
    if not asset(snd.stem) or '-newOnly' not in u.SystemLibrary.get_command_line():save(task(snd.stem,'.wav'))
# Additive vertex colors let a single batched mesh carry both the hot core and soft tails.
if not asset('M_PowerRibbon'):
    m=material('M_PowerRibbon')
    props(m,blend_mode=u.BlendMode.BLEND_ADDITIVE,shading_model=u.MaterialShadingModel.MSM_UNLIT,two_sided=True)
    vertex=node(m,u.MaterialExpressionVertexColor,-650,0)
    energy=node(m,u.MaterialExpressionMultiply,-310,0)
    connect(vertex,'',energy,'A')
    connect(node(m,u.MaterialExpressionConstant,-510,162,r=5.5),'',energy,'B')
    pin(energy,'','EMISSIVE_COLOR')
    pin(vertex,'A','OPACITY')
    M.recompile_material(m);save(m)
for template in ['DirectionalBurst','RadialBurst','SimpleExplosion']:
    key='NS_'+template
    if not asset(key):
        master=u.load_object(None,'/Niagara/DefaultAssets/Templates/Systems/'+template+'.'+template)
        info(str(master))
        fx=tools.duplicate_asset(key,dst,master)
        if not fx:raise RuntimeError('Missing Niagara template '+template)
        save(fx)
info('import complete')
