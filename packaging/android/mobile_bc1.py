"""Android用BC1エンコーダー。PCのPillow DDS圧縮処理には影響しない。"""
import numpy as np


def encode_bc1(image):
    if image.size != (256, 256) or image.mode != "RGB":
        raise ValueError("BC1 requires RGB 256x256")
    # Android用Pillow 11.0にはDDS圧縮保存がない。4x4ブロックで端点と近似色を求める。
    pixels = np.asarray(image, dtype=np.int32)[::-1]
    blocks = pixels.reshape(64, 4, 64, 4, 3).transpose(0, 2, 1, 3, 4).reshape(-1, 16, 3)
    out = np.empty((len(blocks), 8), dtype=np.uint8)
    shifts = (2*np.arange(16, dtype=np.uint32))
    for offset in range(0, len(blocks), 256):
        b = blocks[offset:offset+256]
        d = b[:, :, None, :] - b[:, None, :, :]
        pair = np.argmax(np.sum(d*d, axis=3).reshape(-1, 256), axis=1)
        idx = np.arange(len(b))
        def rgb565(p):
            q = (p*np.array([31,63,31])+127)//255
            return (q[:,0]<<11)|(q[:,1]<<5)|q[:,2]
        a, z = rgb565(b[idx,pair//16]), rgb565(b[idx,pair%16])
        hi, lo = np.maximum(a,z), np.minimum(a,z)
        # 常に4色モード。単色でも透明インデックスを生成しない。
        equal = hi == lo
        hi = np.where(equal & (hi < 65535), hi+1, hi)
        lo = np.where(hi == lo, lo-1, lo)
        def unpack(v):
            r,g,k = v>>11,(v>>5)&63,v&31
            return np.stack(((r<<3)|(r>>2),(g<<2)|(g>>4),(k<<3)|(k>>2)),axis=1)
        x,y = unpack(hi),unpack(lo)
        palette = np.stack((x,y,(2*x+y)//3,(x+2*y)//3),axis=1)
        delta = b[:,:,None,:]-palette[:,None,:,:]
        code = ((np.argmin(np.sum(delta*delta,axis=3),axis=2).astype(np.uint32)<<shifts).sum(axis=1)).astype('<u4')
        row = out[offset:offset+len(b)]
        row[:,0:2] = hi.astype('<u2').view(np.uint8).reshape(-1,2)
        row[:,2:4] = lo.astype('<u2').view(np.uint8).reshape(-1,2)
        row[:,4:8] = code.view(np.uint8).reshape(-1,4)
    return out.tobytes()
