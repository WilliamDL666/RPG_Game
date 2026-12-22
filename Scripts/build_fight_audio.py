"""Run via UE's PythonScript commandlet. Original, mono, short transient cues."""
import array, math, random, wave
from pathlib import Path
import unreal as ue

out = Path(ue.Paths.convert_relative_path_to_full(ue.Paths.project_dir())) / 'SourceArt' / 'Combat'
out.mkdir(parents=True, exist_ok=True)
dst = '/Game/Characters/Vanguard'
sr = 44100
def render(name, duration, tones, noise, gain=1.0):
    rng=random.Random(name)
    samples=[0.0]*int(sr*duration)
    for start,length,hi,lo,vol in tones:
        phase=0.
        for k in range(round(sr*length)):
            x=k/(sr*length)
            phase+=math.tau*(lo+(hi-lo)*(1-x)**4)/sr
            i=int(sr*start)+k
            if i>=len(samples):break
            samples[i]+=vol*min(k/80,1)*(1-x)**2*(math.sin(phase)+.15*math.sin(phase*2.027))
    for start,length,attack,low,high,vol in noise:
        a,b=[math.exp(-math.tau*f/sr) for f in (low,high)]
        p=q=0.
        for k in range(round(sr*length)):
            t=k/sr
            n=rng.uniform(-1,1)
            p=a*p+(1-a)*n
            q=b*q+(1-b)*n
            i=int(sr*start)+k
            if i>=len(samples):break
            env=(t/attack)**1.8 if t<attack else max(0,1-(t-attack)/(length-attack))**3
            samples[i]+=vol*env*(q-p)
    samples=[math.tanh(x*1.25) for x in samples]
    scale=gain*29800/max(map(abs,samples))
    path=out/(name+'.wav')
    with wave.open(str(path),'wb') as w:
        w.setparams((1,2,sr,0,'NONE','NONE'))
        w.writeframes(array.array('h',(int(v*scale) for v in samples)).tobytes())
    if ue.EditorAssetLibrary.does_asset_exist(dst+'/'+name):
        asset=ue.load_asset(dst+'/'+name)
        assert isinstance(asset,ue.SoundWave) and abs(asset.get_editor_property('duration')-duration)<.01
        ue.log('Fight validated '+name+' '+str(duration))
        return
    task=ue.AssetImportTask()
    for k,v in [('automated',True),('save',True),('filename',str(path)),('destination_path',dst),('destination_name',name)]:
        task.set_editor_property(k,v)
    ue.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    assert ue.EditorAssetLibrary.does_asset_exist(dst+'/'+name)
    ue.log('Fight sound '+name)
render('S_Swipe',.27,[],[(0,.248,.077,90,970,2.2),(.033,.18,.045,1120,5500,.38)],.62)
render('S_Strike',.29,[(0,.157,208,59,.9),(.007,.127,471,108,.24)],[(0,.071,.001,950,9600,1.13),(.004,.18,.006,170,1620,2.4),(.033,.16,.009,2110,7630,.21)])
render('S_Break',.55,[(0,.28,165,43,1.09),(.024,.29,111,54,.51),(.012,.11,422,135,.29)],[(0,.08,.001,870,9200,1.38),(.012,.34,.012,80,1450,2.3),(.067,.24,.018,1440,6100,.41)])
render('S_Fling',.51,[(0,.34,472,61,.32),(.019,.46,893,144,.16),(.04,.32,123,43,.42)],[(0,.42,.053,140,2350,1.49),(.05,.42,.01,710,5800,.29)])
render('S_Rupture',.87,[(0,.5,164,35,1.0),(.015,.37,307,72,.55),(.05,.54,178,48,.42)],[(0,.145,.004,700,8900,1.35),(.003,.72,.008,80,1460,2.5)]+[(.063+i*.057,.13,.002,920,5600,.71/(1+i*.4)) for i in range(7)])
