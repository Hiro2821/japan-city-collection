"""Reproducible v18 display-space finishing filter (Pillow + NumPy)."""
from PIL import Image
import numpy as np

def read(path):
    return np.asarray(Image.open(path).convert('RGB'),dtype=np.float32)/255.
def filtered(x):
    # Range weights keep window/tower edges; two-pixel radius confines blur.
    padded=np.pad(x,((2,2),(2,2),(0,0)),mode='reflect')
    weighted=np.zeros_like(x); weight=np.zeros((*x.shape[:2],1),np.float32)
    for dy in range(-2,3):
        for dx in range(-2,3):
            shifted=padded[2+dy:2+dy+x.shape[0],2+dx:2+dx+x.shape[1]]
            rgb=np.mean((shifted-x)**2,axis=2,keepdims=True)
            w=np.exp(-rgb/(2*.075**2)-(dx*dx+dy*dy)/(2*1.15**2))
            weighted+=w*shifted;weight+=w
    return .18*x+.82*(weighted/weight)
