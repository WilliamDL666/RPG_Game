"""UE 5.6 Python commandlet. Build the authored shaders for the power effects."""
import unreal as u
assets=u.EditorAssetLibrary
graph=u.MaterialEditingLibrary
tools=u.AssetToolsHelpers.get_asset_tools()
root='/Game/Characters/Vanguard/Effects'
def setprops(obj,**data):
    for k,v in data.items(): obj.set_editor_property(k,v)
    return obj
def create(name,mode):
    global mat
    if assets.does_asset_exist(root+'/'+name):
        u.log('PowerFX: retaining existing material '+name)
        return False
    mat=tools.create_asset(name,root,u.Material,u.MaterialFactoryNew())
    setprops(mat,blend_mode=getattr(u.BlendMode,'BLEND_'+mode),two_sided=mode!='OPAQUE',
        shading_model=u.MaterialShadingModel.MSM_UNLIT)
    return True
def node(kind,x,y,**data):
    return setprops(graph.create_material_expression(mat,getattr(u,'MaterialExpression'+kind),x,y),**data)
def connect(a,b,pin,output=''):
    assert graph.connect_material_expressions(a,output,b,pin),pin
def out(a,key,output=''):
    assert graph.connect_material_property(a,output,getattr(u.MaterialProperty,'MP_'+key)),key
def const(value,x,y):
    if isinstance(value,tuple):return node('Constant3Vector',x,y,constant=u.LinearColor(*value,1))
    return node('Constant',x,y,r=value)
def multiply(a,b,x,y,channel=''):
    n=node('Multiply',x,y)
    connect(a,n,'A',channel)
    connect(b,n,'B')
    return n
def save():
    graph.recompile_material(mat)
    assert assets.save_loaded_asset(mat,False)
    u.log('PowerFX: built '+mat.get_name())
def field(code,name):
    uv=node('TextureCoordinate',-1060,310)
    mask=node('Custom',-780,260,description=name,code=code,inputs=[setprops(u.CustomInput(),input_name='Coord')],
              output_type=u.CustomMaterialOutputType.CMOT_FLOAT1)
    connect(uv,mask,'Coord')
    return mask
if create('M_Filament','ADDITIVE'):
    # One strip carries a very thin core, a rolled shoulder and a much wider soft halo.
    profile=field("""float x=abs(Coord.y*2-1);
    float h=exp2(-7*x*x);
    float thread=exp2(-108*x*x);
    float glint=0.93+0.07*cos(27*Coord.x);
    return (0.74*thread*glint + 0.26*h)*(1-smoothstep(0.75,1,x));""",'Cross section')
    v=node('VertexColor',-680,-100)
    out(multiply(v,const(3.75,-590,70),-230,-110),'EMISSIVE_COLOR')
    out(multiply(v,profile,-235,230,'A'),'OPACITY')
    save()
if create('M_Dust','TRANSLUCENT'):
    # The field is evaluated in the plane of each tumbling sprite. Only small puffs use it.
    fog=field("""float2 p=Coord.xy*2-1;
    float d=dot(p,p);
    float2 q=p*3.9+float2(.6,-1.2);
    float f=0.0;
    float amp=.56;
    [unroll] for(int i=0;i<3;++i){
        float2 grid=floor(q);
        float2 u=frac(q);
        u=u*u*(3-2*u);
        float4 n=dot(grid,float2(87.31,51.73))+float4(0,87.31,51.73,139.04);
        float4 r=frac(sin(n)*4367.123);
        f+=lerp(lerp(r.x,r.y,u.x),lerp(r.z,r.w,u.x),u.y)*amp;
        q=float2(dot(q,float2(1.85,-.93)),dot(q,float2(.93,1.85)))+4.6;
        amp*=.53;
    }
    return saturate((1-d)*1.55+f*.85-.87)*(1-smoothstep(.35,.96,d));""",'Three octave dust')
    v=node('VertexColor',-680,-120)
    out(v,'EMISSIVE_COLOR')
    out(multiply(v,fog,-210,195,'A'),'OPACITY')
    save()
if create('M_Singularity','OPAQUE'):
    f=node('Fresnel',-775,-80,exponent=3.6,base_reflect_fraction=.0008)
    out(multiply(f,const((2.6,.27,6.5),-660,120),-275,0),'EMISSIVE_COLOR')
    save()
if create('M_PhaseEcho','TRANSLUCENT'):
    setprops(mat,used_with_skeletal_mesh=True,two_sided=False)
    f=node('Fresnel',-780,-75,exponent=2.4,base_reflect_fraction=.13)
    level=node('ScalarParameter',-600,240,parameter_name='Opacity',default_value=.65)
    out(multiply(f,const((.82,.24,2.8),-600,35),-310,-110),'EMISSIVE_COLOR')
    out(multiply(f,level,-300,260),'OPACITY')
    save()
# Travelling, frayed ribbon profile. A second UV domain (x=2..3)
# reuses the same draw call for soft contact flares.
if create('M_PowerFlow','ADDITIVE'):
    uv=node('TextureCoordinate',-1220,200)
    clock=node('Time',-1220,388)
    code="""float2 st=Coord.xy;
    if(st.x>1.5){
        float2 p=(st-float2(2.5,0.5))*2;
        float r=dot(p,p);
        return saturate(exp2(-8*r)*.32+exp2(-55*r)*.62+exp2(-240*r)*.56)*(1-smoothstep(.55,1.,r));
    }
    float d=2*st.y-1;
    float2 p=float2(st.x*4.4-Phase*4.5,d*2.3);
    float f=0;
    float a=.54;
    [unroll] for(int i=0;i<3;i++){
        float2 b=floor(p),h=frac(p);
        h=h*h*(3-2*h);
        float4 n=dot(b,float2(41.79,126.13))+float4(0,41.79,126.13,167.92);
        float4 v=frac(sin(n)*15637.13);
        f+=a*lerp(lerp(v.x,v.y,h.x),lerp(v.z,v.w,h.x),h.y);
        p=p*float2(1.86,2.28)+float2(3.25-Phase*1.47,1.8);
        a*=.53;
    }
    float offset=(f-.5)*.42;
    float w=d+offset;
    float ridge=exp2(-57*w*w);
    float energy=exp2(-5*w*w)*smoothstep(.16,.86,f);
    float thread=exp2(-152*abs(w-.34+.1*sin(st.x*20+Phase*4))*abs(w-.34+.1*sin(st.x*20+Phase*4)));
    float envelope=smoothstep(0,.06,st.x)*(1-smoothstep(.57,1.,st.x));
    return saturate(ridge*.36+energy*.98+thread*.29)*(1-smoothstep(.62,1.,abs(d)))*envelope;"""
    mask=node('Custom',-873,230,description='Drifting filaments and contact bloom',code=code,
        inputs=[setprops(u.CustomInput(),input_name=x) for x in ['Coord','Phase']],
        output_type=u.CustomMaterialOutputType.CMOT_FLOAT1)
    connect(uv,mask,'Coord')
    connect(clock,mask,'Phase')
    v=node('VertexColor',-680,-120)
    out(multiply(v,const(4.2,-590,70),-230,-110),'EMISSIVE_COLOR')
    out(multiply(v,mask,-220,230,'A'),'OPACITY')
    save()
# Use partial exposure compensation for the emissive layers. The sky in
# HeroCity and the shaded blocks in CityPrototype differ by several stops.
# Preserve the authored shader graphs when rerunning the commandlet.
for name,alpha in [('M_Filament',.73),('M_PhaseEcho',.9),('M_Dust',.79),('M_PowerFlow',.86)]:
    mat=assets.load_asset(root+'/'+name)
    mp=u.MaterialProperty.MP_EMISSIVE_COLOR
    current=graph.get_material_property_input_node(mat,mp)
    if isinstance(current,u.MaterialExpressionEyeAdaptationInverse):continue
    assert current,name
    inverse=node('EyeAdaptationInverse',36,-120)
    pins=graph.get_material_expression_input_names(inverse)
    assert len(pins)==2,(name,pins)
    connect(current,inverse,pins[0])
    connect(const(alpha,-135,68),inverse,pins[1])
    out(inverse,'EMISSIVE_COLOR')
    save()
u.log('PowerFX: finished')
