import numpy as np, sys
from PIL import Image
out=sys.argv[1]; N=512
x=np.arange(N)/N  # 1 UV = 4 m horizontally, 13 ribs
period=1/16.0
ph=(x%period)/period
# R-panel profile: trapezoid major rib (20% width) + flat pan with two minor ribs
h=np.zeros(N)
rib=(ph<0.18); h[rib]=np.sin(np.pi*ph[rib]/0.18)**0.6
for c in (0.45,0.72):
    m=np.abs(ph-c)<0.03; h[m]=0.15*np.cos((ph[m]-c)/0.03*np.pi/2)
rng=np.random.default_rng(3)
# albedo: light grey, rib shading subtle, vertical streaks, faint vertical gradient (dirt near bottom: v=0 is ground)
streak=np.convolve(rng.normal(0,1,N),np.ones(9)/9,'same')
col=0.93+0.025*h-0.01*np.abs(np.gradient(h))*20+0.008*streak
A=np.tile(col,(N,1))
v=np.linspace(1,0,N)[:,None]  # image top = v 1
A=A*(1-0.04*np.exp(-v*12))+rng.normal(0,0.006,(N,N))
A=np.clip(A,0,1)
Image.fromarray((np.dstack([A*0.985,A*0.99,A])*255).astype(np.uint8)).save(out+'/kcxo_hangar_siding_ALBD.png')
# normal map (DirectX: green down) from height gradient along u
dh=np.gradient(h)*N*0.012
nx=-dh; nz=np.ones(N)
l=np.sqrt(nx**2+nz**2); nx/=l; nz/=l
R=np.tile((nx*0.5+0.5),(N,1)); G=np.full((N,N),0.5); B=np.tile(nz*0.5+0.5,(N,1))
Image.fromarray((np.dstack([R,G,B])*255).astype(np.uint8)).save(out+'/kcxo_hangar_siding_NORM.png')
print('ok')
