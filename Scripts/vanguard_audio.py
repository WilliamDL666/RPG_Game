"""Render one-shot servo, landing and power cues for the Vanguard importer."""
import array, math, random, wave
from pathlib import Path
dst=Path(__file__).resolve().parents[1]/'SourceArt'/'Vanguard'
dst.mkdir(parents=True,exist_ok=True)
randomizer=random.Random(8846)
rate=44100
def render(name,duration,cues):
    samples=[0.0]*int(rate*duration)
    for start,length,f0,f1,vol,noise in cues:
        lp=0.
        for i in range(round(rate*length)):
            j=int(start*rate)+i
            if j>=len(samples):break
            t=i/rate; x=t/length
            lp=lp*.81+randomizer.uniform(-1,1)*.19
            phase=2*math.pi*t*(f0+(f1-f0)*.5*x)
            wavelet=math.sin(phase)+.35*math.sin(phase*2.008)+.12*math.sin(phase*4.34)
            samples[j]+=vol*min(1,t/.009)*(1-x)**1.85*(wavelet+noise*lp)
    scale=26500/max(map(abs,samples))
    with wave.open(str(dst/(name+'.wav')),'wb') as w:
        w.setparams((1,2,rate,0,'NONE','NONE'))
        w.writeframes(array.array('h',(int(v*scale) for v in samples)).tobytes())
render('S_Hatch',.72,[(0,.59,156,478,.36,2),(.04,.54,628,441,.1,.5),(.51,.21,125,42,.8,1.6)])
render('S_Fold',1.89,[(0,1.6,49,179,.45,2.2),(.22,1.4,182,900,.15,.7),
   (1.41,.48,95,37,1.1,2)]+[(x,.27,180,51,.6,3.5) for x in (.08,.34,.63,.79,1.12,1.32)])
render('S_Drop',1.3,[(0,1.24,80,20,1,1.2),(.07,.68,239,54,.38,4),(.3,.7,56,28,.5,3)])
render('S_Cast',.54,[(0,.47,260,1040,.24,1.5),(.08,.42,416,98,.22,1.1),(.11,.43,105,38,.62,3.1)])
render('S_Well',2.98,[(i*.08,2.12,62+i*2,139+i,.12,.7) for i in range(5)]+[(2.38,.59,121,37,1,2.5)])
