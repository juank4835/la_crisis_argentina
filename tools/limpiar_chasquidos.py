"""Quita chasquidos de boca: golpe de <8 ms con silencio relativo a ambos lados. uso: raw.mp3 alignment.json salida.wav"""
import sys,json,subprocess,wave
import numpy as np
SR=44100; raw,al,out=sys.argv[1:4]
x=np.frombuffer(subprocess.run(['ffmpeg','-v','error','-i',raw,'-f','f32le','-ac','1','-ar',str(SR),'pipe:1'],stdout=subprocess.PIPE,check=True).stdout,dtype=np.float32).copy()
w=json.load(open(al))['words']
def buscar(x):
    hp=np.abs(np.diff(x,n=2,prepend=[0,0])); m=44; k=len(x)//m
    p=hp[:k*m].reshape(k,m).max(1); e=np.sqrt((x[:k*m].reshape(k,m)**2).mean(1)); g=[]
    for i in np.where(p>.015)[0]:
        if i<45 or i>k-45: continue
        a,b=e[i-25:i-6],e[i+7:i+36]
        if np.sqrt((a**2).mean())<.012 and np.sqrt((b**2).mean())<.012 and p[i]>6*max(np.median(p[i-25:i-6]),np.median(p[i+7:i+36]),1e-5):
            t=i*m/SR
            if g and t-g[-1][0]<.012: g[-1]=(g[-1][0],t,max(g[-1][2],p[i]))
            else: g.append((t,t,p[i]))
    return g
def en_pausa(x,t):
    # solo si está después del fin de la voz de una frase y a >60 ms de que arranque la siguiente
    m=441; k=len(x)//m; e=np.sqrt((x[:k*m].reshape(k,m)**2).mean(1))>.02
    for i in range(len(w)):
        fin=w[i]['e']; sig=w[i+1]['s'] if i+1<len(w) else fin+.5
        if sig-fin<.2 or not w[i]['s']<t<sig: continue
        voz=np.where(e[int(w[i]['s']*100):int(sig*100)+12])[0]+int(w[i]['s']*100)
        a=[v for v in voz if abs(v/100-t)>.012]
        ant=[v for v in a if v/100<t]; des=[v for v in a if v/100>t]
        return bool(ant) and (not des or (des[0]/100-t>.06 and des[0]/100>=sig-.12))
    return False
_b=buscar
def buscar(x): return [g for g in _b(x) if en_pausa(x,g[0])]
G=buscar(x); print('chasquidos de boca:',len(G))
for a,b,n in G:
    j=min(range(len(w)),key=lambda j:min(abs(w[j]['s']-a),abs(w[j]['e']-a))); dentro=[q['t'] for q in w if q['s']+.03<a<q['e']-.03]
    print('   %d:%06.3f nivel %.3f «%s»%s'%(a//60,a%60,n,' '.join(q['t'] for q in w[max(0,j-1):j+2]),' (dentro de la palabra %s)'%dentro[0] if dentro else ''))
if out!='-':
    for a,b,n in G:
        i,j=int((a-.004)*SR),int((b+.006)*SR); r=int(.003*SR)
        v=np.full(j-i,.06); c=(1+np.cos(np.linspace(0,np.pi,r)))/2*.94+.06; v[:r]=c; v[-r:]=c[::-1]; x[i:j]*=v
    # respiraciones fuertes dentro de una pausa: se bajan a ~-46 dB (más fuerte que -30 dB ya es voz: no se toca)
    for q,s in zip(w,w[1:]):
        i,j=int((q['e']+.02)*SR),int((s['s']-.03)*SR)
        if j-i<int(.15*SR) or q['t'].rstrip('"”»')[-1:] not in '.?!:': continue   # solo al final de una frase
        n=20*np.log10(max(float(np.sqrt(np.mean(x[i+int(.06*SR):j-int(.04*SR)]**2))),1e-7))
        if -41<n<-30:
            r=int(.025*SR); v=np.full(j-i,10**((-46-n)/20)); c=(1+np.cos(np.linspace(0,np.pi,r)))/2; v[:r]=v[:r]+(1-v[:r])*c; v[-r:]=v[-r:]+(1-v[-r:])*c[::-1]; x[i:j]*=v
            print('   respiración bajada de %.0f a -46 dB en %d:%05.2f «%s … %s»'%(n,q['e']//60,q['e']%60,q['t'],s['t']))
    print('después de limpiar:',len(buscar(x)))
    f=wave.open(out,'wb'); f.setnchannels(1); f.setsampwidth(2); f.setframerate(SR); f.writeframes((np.clip(x,-1,1)*32767).astype('<i2').tobytes()); f.close()
